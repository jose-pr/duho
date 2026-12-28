"""The env/config/instance layering pipeline.

Precedence CLI > instance-override > env > config > class default. Conversion
is deferred: :func:`_apply_layers` and :func:`_stash_layer_state` only stash
each class's raw config slice, env values and instance overrides on its parser
(recursing through a static ``_subcommands_`` tree); :func:`_stage_layers` and
:func:`_finalize_layers`, wired into ``Args._initparser_``'s patched
``parse_known_args``, convert them, so a value for a subcommand that is never
reached is never resolved. :func:`_apply_default_layers_one` converts at once,
for a parser with no such hook.

This module needs ``cls._getargs_()`` only by duck typing and imports ``.args``
inside functions, because ``duho.args`` re-exports this module's public names.
"""

from __future__ import annotations

import argparse as _argparse
import logging as _logging
import os as _os
import pathlib as _pathlib
import typing as _ty

from . import parsers as _parsers
from ._introspect import NOT_DEFINED
from ._fieldspec import _AppendAction as _AppendAction
from ._fieldspec import _CollectionAction as _CollectionAction
from ._fieldspec import _LayeredChoiceError as _LayeredChoiceError
from ._fieldspec import _NegatedBoolAction as _NegatedBoolAction
from ._fieldspec import UpdateAction as UpdateAction

_LOGGER = _logging.getLogger(__name__)


def _raw_env_values(cls, env=None) -> dict[str, object]:
    """{field_name: raw_string} for every declared ``Meta(env=...)`` var that is
    set, read from `env` (a ``Mapping``) when given, else ``os.environ``.

    Values stay unconverted; `_stage_layers` converts only fields the CLI does
    not supply. An empty string counts as unset, except for a bare ``str``
    field, which keeps it (as ``Env.list`` does, so an empty ``list[Path]`` var
    does not become ``[Path('.')]``).
    """
    source = env if env is not None else _os.environ
    resolved: dict[str, object] = {}
    for builder in cls._getargs_():
        if not builder.env:
            continue
        raw = source.get(builder.env)
        if raw is None:
            continue
        if raw == "" and not (builder.collection is None and builder.type is str):
            continue
        resolved[builder.name] = raw
    return resolved


def _load_config(
    path: str | _pathlib.Path,
    loader: _ty.Callable[..., dict] | None = None,
    backends: _ty.Any = None,
    source: str = "argument",
) -> dict:
    """Read a config file into a plain dict.

    A `loader` (``_config_loader_``) is called with the expanded path, and also
    with `source` (``"argument"``, ``"field"``, ``"env"`` or ``"default"``) when
    it can take two arguments; its result is used verbatim. Otherwise the file goes through ``duho.config``: the
    backend whose suffix the name ends with, among `backends`
    (``_config_backends_``; ``None`` is every registered one, and then a name
    matching no suffix is TOML). A parse error is a ``ConfigError`` naming the
    file, a missing parser library a ``ConfigDependencyError``. Every format
    gives the same nested-dict shape: top keys are root fields, a table named
    for a subcommand holds its fields.
    """
    p = _pathlib.Path(path).expanduser()

    if loader is not None:
        from .runtime._arity import accepts_positional  # lazy: runtime imports this

        try:
            return loader(p, source) if accepts_positional(loader, 2) else loader(p)
        except ValueError as exc:
            # The application's own loader, the application's own error: marked
            # so `_resolve_config_or_error` lets it through unchanged.
            try:
                exc._duho_from_loader_ = True  # type: ignore[attr-defined]
            except AttributeError:
                pass
            raise

    from .config import backend_for  # lazy: `import duho` does not load it

    default = "toml" if backends is None else None
    return backend_for(p, default=default, backends=backends).load(p)


def _settings_field_names(cls) -> set[str]:
    """The names of `cls`'s fields a settings file can set: every declared field
    except the one ``_config_field_`` names, which holds the file's own path."""
    skip = getattr(cls, "_config_field_", None)
    return {b.name for b in cls._getargs_() if b.name != skip}


def _raw_config_values(cls, config_table: dict) -> dict[str, object]:
    """The subset of `config_table` naming this class's declared fields,
    unconverted (a native TOML/JSON value keeps its type). Unknown keys are
    ignored with a debug log, so one file can serve several versions.
    """
    if not config_table:
        return {}
    resolved: dict[str, object] = {}
    field_names = _settings_field_names(cls)
    for key, raw in config_table.items():
        if key not in field_names:
            _LOGGER.debug("duho: ignoring unknown config key %r for %s", key, cls)
            continue
        resolved[key] = raw
    return resolved


def _read_config(
    cls, config: str | _pathlib.Path | None, source: str | None = None
) -> tuple[dict, _pathlib.Path | None, str | None]:
    """:func:`_resolve_config_dict` for `cls`, plus the expanded path of the file
    actually read and where it came from (both ``None`` when there was no file to
    read), except that an absent class ``_config_`` gives its path with the origin
    ``"missing"``. An empty `config`
    string is "no file": nothing is read and no loader runs. `source` says where
    an explicit `config` came from (``"argument"`` when ``None``); a path taken
    from ``_config_`` is ``"default"``."""
    if isinstance(config, str) and config == "":
        return {}, None, None  # an empty path names no file, `_config_` included
    explicit = config is not None
    path = config if explicit else getattr(cls, "_config_", None)
    if path is None:
        return {}, None, None
    p = _pathlib.Path(path).expanduser()
    loader = getattr(cls, "_config_loader_", None)
    backends = getattr(cls, "_config_backends_", None)
    if not explicit and not p.exists():
        _LOGGER.debug("duho: class config %s not found; skipping config layer", p)
        return {}, p, "missing"
    origin = (source or "argument") if explicit else "default"
    raw = _load_config(p, loader, backends, origin)
    if raw is None:
        raw = {}
    if not isinstance(raw, _ty.Mapping):
        raise ValueError(
            f"duho: config file {_os.fspath(p)} must contain a table/object "
            f"at the top level, got {type(raw).__name__}"
        )
    return raw, p, origin


def _resolve_config_dict(
    cls, config: str | _pathlib.Path | None, *, loaded: dict | None = None
) -> dict:
    """Resolve a class's config table.

    `loaded` is handed back verbatim (``duho.app`` loaded it already). An
    explicit `config` is strict: a missing or invalid file raises. A class
    `_config_` that does not exist yet is ``{}`` with a debug log (the normal
    first run), so it never blocks ``--help``, and its loader is not called.
    ``None`` from a loader becomes ``{}``; any other non-Mapping raises a
    ``ValueError`` naming the file.
    """
    if loaded is not None:
        return loaded
    return _read_config(cls, config)[0]


def _config_error_kind(exc: ValueError) -> str:
    """The ``ConfigError.kind`` of an error raised while duho read a config file."""
    from .exceptions import ConfigDependencyError, UnsupportedFormatError

    unread = (ConfigDependencyError, UnsupportedFormatError)
    return "read" if isinstance(exc, unread) else "format"


def _config_file_error(
    parser: _argparse.ArgumentParser, message: str, kind: str
) -> _ty.NoReturn:
    """End with ``PROG: error: MESSAGE`` and status 2, without the usage lines.

    A parser whose ``error`` was replaced (the silent advisory prepass) is
    asked instead, so it stays silent. A root with a ``_report_error_`` is called
    with a ``ConfigError`` and status 2 in place of the line; in a tool call the
    ``ConfigError`` is raised, for the tool call to report.
    """
    if "error" in vars(parser):
        parser.error(message)
    report = getattr(getattr(parser, "_duho_cls_", None), "_report_error_", None)
    if report is not None:
        from . import _compat
        from ._outcome import _call_report
        from .exceptions import ConfigError

        error = ConfigError(message, kind=kind)
        if _compat._RUNNING_MODE.get() == "mcp":
            raise error
        _call_report(report, message, 2, error, None)
        parser.exit(2)
    parser.exit(2, f"{parser.prog}: error: {message}\n")
    raise AssertionError("parser.exit returned")  # pragma: no cover


def _end_held_config_exception(parser, cls, held: Exception) -> _ty.NoReturn:
    """Report the exception :func:`_resolve_config_or_error` held, as a command's.

    It propagates instead when it is not to be reported (``DUHO_TRACEBACK`` with
    no ``_report_error_``) and always in a tool call, which reports it itself.
    """
    from . import _compat
    from ._outcome import _report_caught, _reported_exit

    if "error" in vars(parser):
        parser.error(str(held))
    if _compat._RUNNING_MODE.get() != "mcp":
        status = _report_caught(held, parser.prog, cls)
        if status is not None:
            raise _reported_exit(status) from None
    raise held


def _report_held_config(parser: _argparse.ArgumentParser, cls) -> None:
    """End the parse with the config error held on `parser`, if there is one."""
    held = getattr(parser, "_duho_config_exc_", None)
    if held is not None:
        _end_held_config_exception(parser, cls, held)
    config_error = getattr(parser, "_duho_config_error_", None)
    if config_error:
        _config_file_error(parser, config_error, parser._duho_config_error_kind_)


def _held_config_report(
    parser: _argparse.ArgumentParser, cls, command: object
) -> _ty.Optional[_ty.Callable[[], None]]:
    """The call that reports the config error held on `parser`; ``None`` when there
    is none, or when the selected `command` ignores the config layer."""
    held = getattr(parser, "_duho_config_exc_", None) is not None
    if not held and not getattr(parser, "_duho_config_error_", None):
        return None
    if getattr(command, "_duho_ignores_config_", False):
        return None
    return lambda: _report_held_config(parser, cls)


def _resolve_config_or_error(
    parser: _argparse.ArgumentParser,
    cls,
    config: str | _pathlib.Path | None,
    source: str | None = None,
) -> dict:
    """:func:`_resolve_config_dict`, with an unreadable or malformed config
    held on the parser for :func:`_report_held_config` (one line, exit 2), so
    ``--help`` and ``--version`` work whatever the file holds.

    An exception from the class's own ``_config_loader_`` (or from choosing the
    file) that is a ``CommandError`` or matches the root's ``_errors_`` is held
    too, to be reported like a command's error; any other propagates unchanged.
    """
    parser._duho_config_error_ = None  # type: ignore[attr-defined]
    parser._duho_config_exc_ = None  # type: ignore[attr-defined]
    parser._duho_config_path_ = None  # type: ignore[attr-defined]
    parser._duho_config_source_ = None  # type: ignore[attr-defined]
    parser._duho_config_missing_ = None  # type: ignore[attr-defined]
    try:
        raw, path, origin = _read_config(cls, config, source)
        if origin == "missing":
            parser._duho_config_missing_ = path  # type: ignore[attr-defined]
        else:
            parser._duho_config_path_ = path  # type: ignore[attr-defined]
            parser._duho_config_source_ = origin  # type: ignore[attr-defined]
        return raw
    except Exception as exc:
        from ._outcome import _error_status

        # duho's own reader errors are always the one-line status-2 error, whatever
        # the root maps; a loader's own exceptions are the application's.
        if isinstance(exc, ValueError) and not getattr(
            exc, "_duho_from_loader_", False
        ):
            parser._duho_config_error_ = str(exc)  # type: ignore[attr-defined]
            parser._duho_config_error_kind_ = _config_error_kind(exc)  # type: ignore[attr-defined]
            return {}
        if _error_status(exc, cls) is None:
            raise
        parser._duho_config_exc_ = exc  # type: ignore[attr-defined]
        return {}


_VALIDATE_MODES = ("ignore", "warn", "strict")


def _config_validate_policy(cls) -> object:
    """``cls._config_validate_``: ``None``, one of the mode strings, or a callable.

    Anything else is a ``ValueError`` naming the class, raised before a parse so
    it does not depend on a file existing.
    """
    value = getattr(cls, "_config_validate_", None)
    if value is None or callable(value):
        return value
    if isinstance(value, str) and value in _VALIDATE_MODES:
        return value
    raise ValueError(
        f"{cls.__qualname__}._config_validate_ = {value!r} must be None, "
        f"'ignore', 'warn', 'strict' or a callable"
    )


def _unknown_in_table(
    table: _ty.Mapping,
    fields: _ty.Container[str],
    children: dict[str, _ty.Callable[[dict, str], list[str]]],
    prefix: str,
) -> list[str]:
    """The dotted paths in `table` that nothing applies: neither a field of this
    level nor a dict handed to a command (`children`, name -> checker)."""
    unknown: list[str] = []
    for key, value in table.items():
        if key in fields:
            continue
        child = children.get(key)
        if child is not None and isinstance(value, dict):
            unknown.extend(child(value, f"{prefix}{key}."))
        else:
            unknown.append(f"{prefix}{key}")
    return unknown


def _unknown_config_keys(
    parser: _argparse.ArgumentParser, cls, table: _ty.Mapping, prefix: str = ""
) -> list[str]:
    """The unknown dotted paths of `table` under `cls`'s static ``_subcommands_``
    tree, paired with the parser's choices exactly as `_stash_layer_state` does."""
    children: dict[str, _ty.Callable[[dict, str], list[str]]] = {}
    subcommands = getattr(cls, "_subcommands_", None)
    subparsers_action = _parsers.find_subparsers(parser) if subcommands else None
    if subparsers_action is not None:
        from .args._naming import _command_name  # lazy: see `_stash_layer_state`

        choices = subparsers_action.choices or {}
        for sub in subcommands:
            sub_name = _command_name(sub)
            sub_parser = choices.get(sub_name)
            if sub_parser is not None:
                children[sub_name] = lambda t, p, sp=sub_parser, c=sub: (
                    _unknown_config_keys(sp, c, t, p)
                )
    return _unknown_in_table(table, _settings_field_names(cls), children, prefix)


_UNKNOWN_SHOWN = 20
_UNKNOWN_KEY_LIMIT = 120


def _unknown_keys_text(paths: _ty.Sequence[str]) -> str:
    """``unknown key 'a'`` or ``unknown keys: 'a', 'b'``: at most 20 dotted paths,
    each cut to 120 characters and shown with ``repr`` (so a control character is
    escaped), then ``and N more``."""
    shown = []
    for path in paths[:_UNKNOWN_SHOWN]:
        if len(path) > _UNKNOWN_KEY_LIMIT:
            path = path[: _UNKNOWN_KEY_LIMIT - 3] + "..."
        shown.append(repr(path))
    text = ", ".join(shown)
    if len(paths) > _UNKNOWN_SHOWN:
        text += f" and {len(paths) - _UNKNOWN_SHOWN} more"
    return ("unknown key " if len(paths) == 1 else "unknown keys: ") + text


def _enforce_config_validate(
    parser: _argparse.ArgumentParser,
    cls,
    config: _ty.Mapping,
    unknown: _ty.Callable[[], list[str]],
) -> None:
    """Apply ``cls._config_validate_`` to the file `parser` read, if it read one.

    `unknown` computes the dotted paths lazily. ``warn`` logs; ``strict`` is
    held on the parser for the root's finalize to report, so ``--help`` and
    ``--version`` still work, and never replaces a held error. A callable is
    armed for :func:`_run_config_validator`, which needs the parsed instance.
    """
    parser._duho_config_validator_ = None  # type: ignore[attr-defined]
    path = getattr(parser, "_duho_config_path_", None)
    policy = _config_validate_policy(cls)
    if path is None or policy in (None, "ignore"):
        return
    if getattr(parser, "_duho_config_error_", None):
        return
    where = f"duho: config file {_os.fspath(path)}: "
    paths = tuple(unknown())
    if callable(policy):
        parser._duho_config_validator_ = (  # type: ignore[attr-defined]
            policy,
            config,
            paths,
            where,
        )
        return
    if not paths:
        return
    message = where + _unknown_keys_text(paths)
    if policy == "strict":
        parser._duho_config_error_ = message  # type: ignore[attr-defined]
        parser._duho_config_error_kind_ = "validate"  # type: ignore[attr-defined]
    else:
        _logging.getLogger("duho.config").warning("%s", message)


def _run_config_validator(
    parser: _argparse.ArgumentParser,
    instance: object,
    log_setup: _ty.Optional[_ty.Callable[[object], None]] = None,
) -> None:
    """Call the root's ``_config_validate_`` function, armed on `parser` by
    :func:`_enforce_config_validate`, with the instance this parse built.

    A ``ValueError`` with a message is a one-line error naming the file, reported
    after `log_setup`; raised outside the ``except`` so the original is not
    chained onto ``SystemExit``. Skipped for a command that ignores config.
    """
    pending = getattr(parser, "_duho_config_validator_", None)
    if pending is None or getattr(instance, "_duho_ignores_config_", False):
        return
    policy, config, paths, where = pending
    from .runtime._arity import accepts_positional  # lazy: runtime imports this module

    # `f(args, config)` is the same check without the unknown paths.
    extra = (paths,) if accepts_positional(policy, 3) else ()
    try:
        policy(instance, config, *extra)
        return
    except ValueError as exc:
        text = str(exc)
        if not text:
            raise
    if log_setup is not None:
        log_setup(instance)
    _config_file_error(parser, where + text, "validate")


class _LayeredDefault:
    """Placeholder installed by :func:`_stage_layers` for a field sourced from
    env, config or an instance override, not yet converted.

    It is never a ``str``, so argparse does not re-run it through ``type=``.
    After the parse, a dest that is still this exact object (``is``, since
    argparse replaces rather than mutates it) was untouched by the CLI and
    :func:`_finalize_layers` converts it; otherwise the CLI won and the raw
    value is never looked at.
    """

    __slots__ = ("raw", "kind")

    def __init__(self, raw, kind: str):
        self.raw = raw
        self.kind = kind

    def __repr__(self):
        return repr(self.raw)

    def __str__(self):
        return str(self.raw)


#: Actions whose CLI occurrence replaces the namespace value outright, so an
#: unconverted `_LayeredDefault` is safe (`_AppendAction` and `_CollectionAction`
#: keep elements on a sidecar). An allow-list: unknown actions accumulate.
_REPLACE_SEMANTICS_ACTION_TYPES = (
    _argparse._StoreAction,
    _argparse._StoreConstAction,  # covers store_true/store_false (subclasses)
    _argparse.BooleanOptionalAction,
    _CollectionAction,
    _AppendAction,
    _NegatedBoolAction,
    UpdateAction,
)


def _is_replace_semantics_action(action) -> bool:
    """True when `action`'s CLI occurrence replaces its dest outright.

    False for stdlib count/append/extend/append_const, which accumulate onto
    the namespace value and would fail on a `_LayeredDefault` (``-v`` with a
    config ``verbose = 1`` raises ``TypeError``), and for any action not in the
    allow-list above.
    """
    return isinstance(action, _REPLACE_SEMANTICS_ACTION_TYPES)


def _bound_lookup_choices_desc(factory) -> str | None:
    """Describe what a bound lookup factory (``Meta(type=MAPPING.__getitem__)`` or
    ``.get``) accepts, instead of its internal name.

    A mapping of up to 20 keys lists them sorted by ``repr`` (so unorderable
    keys never raise); a larger one names its type. Never echoes a value or the
    rejected input. ``None`` for any other factory.
    """
    if getattr(factory, "__name__", None) not in ("__getitem__", "get"):
        return None
    owner = getattr(factory, "__self__", None)
    if owner is None:
        return None
    try:
        keys = list(owner.keys())
    except (AttributeError, TypeError):
        return None
    if not keys:
        return None
    if len(keys) <= 20:
        ordered = sorted(keys, key=repr)
        shown = ", ".join(k if isinstance(k, str) else repr(k) for k in ordered)
        return f"one of: {shown}"
    return f"a key of {type(owner).__name__}"


def _field_type_desc(builder) -> str:
    """A short, non-sensitive description of the type a layered value for
    `builder` must convert to -- for an error message that names the
    field/variable but never echoes the malformed raw value or the
    conversion exception's own text: either one can itself carry whatever
    secret the env var or config value held, printed right back onto the
    CLI's stderr or an MCP ``isError`` result.
    """
    if builder.collection is dict:
        return "a KEY=VALUE mapping"
    if builder.collection is not None:
        elem = getattr(builder.type, "__name__", None) or "value"
        return f"a {builder.collection.__name__} of {elem}"
    lookup = _bound_lookup_choices_desc(builder.type)
    if lookup is not None:
        return lookup
    return getattr(builder.type, "__name__", None) or "value"


def _layered_error_detail(builder, exc: Exception) -> str:
    """The redacted detail half of a layered conversion-failure message.

    A :class:`_LayeredChoiceError` (raised by ``ArgumentBuilder.
    _check_layered_choices``) already carries a safe, value-free "invalid
    choice" message -- the SAME wording the CLI itself gives for a bad
    Literal/``Choice(...)`` value -- so it is used AS-IS. Any other
    conversion failure falls back to the generic "expected <type>" text:
    its own message/args could themselves carry whatever secret the env
    var or config value held, so it is never echoed.
    """
    if isinstance(exc, _LayeredChoiceError):
        return str(exc)
    return f"expected {_field_type_desc(builder)}"


def _layered_failure_message(builder, exc: Exception, kind: str, cls) -> str:
    """The one message for a layered (env/config) value that failed to convert.

    Neither the raw value nor a generic conversion exception's own text is
    echoed -- either can carry a secret (see :func:`_layered_error_detail`).
    """
    what = (
        f"environment variable {builder.env!r} for field {builder.name!r}"
        if kind == "env"
        else f"config value for field {builder.name!r} on {cls.__name__}"
    )
    return f"{what}: {_layered_error_detail(builder, exc)}"


def _convert_layered_or_error(parser, builder, raw, kind: str, cls, before_error=None):
    """Convert one layered value, reporting any failure through
    ``parser.error``; `before_error` is called first and may end the parse itself.

    Catches ``Exception``: a field's own ``type=`` factory is caller code and
    can raise anything (``argparse.ArgumentTypeError`` is not a
    ``ValueError``; a mapping lookup raises ``KeyError``). The error is raised
    outside the ``except`` block so the failing exception, which can carry the
    raw value, is never chained onto it.
    """
    try:
        return builder.convert_layered(raw, source=kind)
    except Exception as exc:
        message = _layered_failure_message(builder, exc, kind, cls)
    if before_error is not None:
        before_error()
    parser.error(message)
    raise AssertionError("parser.error returned")  # pragma: no cover


def _restore_prior_layer_state(parser: _argparse.ArgumentParser) -> None:
    """Undo what the previous `_stage_layers` call on this reused parser did to
    its actions' and groups' ``default``/``required``.

    Without it a dest whose env var is unset on a later ``parse_args()`` would
    keep the stale placeholder and ``required=False``, and a required field
    would never re-raise.
    """
    prior_actions: dict[str, tuple[object, object]] | None = getattr(
        parser, "_duho_prior_action_state_", None
    )
    if prior_actions:
        actions_by_dest = {action.dest: action for action in parser._actions}
        for name, (default, required) in prior_actions.items():
            action = actions_by_dest.get(name)
            if action is not None:
                action.default = default
                action.required = required
    prior_groups: dict[object, bool] | None = getattr(
        parser, "_duho_prior_group_state_", None
    )
    if prior_groups:
        for key, group in (getattr(parser, "exclusive_groups", None) or {}).items():
            group_key = key[1] if isinstance(key, tuple) else key
            if group_key in prior_groups:
                group.required = prior_groups[group_key]


def _stage_layers(parser: _argparse.ArgumentParser, cls) -> None:
    """Install not-yet-converted env/config/instance placeholders on `parser`
    for `cls`'s own declared fields.

    Reads the slices `_stash_layer_state` attached; a parser built outside
    `main`/`parse`/`parse_globals`/`app` has none and layers ``os.environ`` and
    the class's own `_config_`. Precedence here is instance > env > config; the
    CLI wins because its value replaces the placeholder on the namespace. A
    field whose action accumulates (`_is_replace_semantics_action`) is converted
    eagerly, so the CLI action adds to a converted value.
    """
    _restore_prior_layer_state(parser)

    config_table = getattr(parser, "_duho_raw_config_table_", None)
    if config_table is None:
        # Not stashed: a parser built outside main/parse/parse_globals/app
        # resolves the class's own `_config_`, as every entry point does.
        config_table = _resolve_config_or_error(parser, cls, None)
    instance_overrides = getattr(parser, "_duho_instance_overrides_", None)
    env = getattr(parser, "_duho_env_", None)

    # name -> (raw, kind); later writes win: instance > env > config.
    raw_by_name: dict[str, tuple[object, str]] = {}
    for name, raw in _raw_config_values(cls, config_table).items():
        raw_by_name[name] = (raw, "config")
    for name, raw in _raw_env_values(cls, env).items():
        raw_by_name[name] = (raw, "env")
    if instance_overrides:
        # Instance values already ARE final Python objects (never
        # re-converted -- see `_finalize_layers`) and outrank env/config.
        for name, raw in instance_overrides.items():
            raw_by_name[name] = (raw, "instance")

    actions_by_dest = {action.dest: action for action in parser._actions}
    builders_by_name = {b.name: b for b in cls._getargs_()}

    sources: dict[str, str] = {}
    placeholders: dict[str, object] = {}
    eager: dict[str, object] = {}
    for name, (raw, kind) in raw_by_name.items():
        action = actions_by_dest.get(name)
        # Skip a dest SUPPRESS-suppressed here: it is a root field inherited by
        # a child parser, and a default would clobber the value the root parsed
        # from an option given before the subcommand.
        if action is not None and action.default is _argparse.SUPPRESS:
            continue
        sources[name] = kind
        if action is not None and _is_replace_semantics_action(action):
            placeholders[name] = _LayeredDefault(raw, kind)
            continue
        if kind == "instance":
            eager[name] = raw
            continue
        eager[name] = _convert_layered_or_error(
            parser, builders_by_name[name], raw, kind, cls
        )

    touched = {**placeholders, **eager}
    prior_actions: dict[str, tuple[object, object]] = {}
    prior_groups: dict[object, bool] = {}
    if touched:
        for name in touched:
            action = actions_by_dest.get(name)
            if action is not None:
                prior_actions[name] = (action.default, action.required)
        parser.set_defaults(**touched)
        for action in parser._actions:
            if action.dest in touched:
                action.required = False
        # argparse tracks a mutex group's requiredness on the group, so a
        # layered value un-requires the whole conflicts= group too.
        layered_conflicts = {
            getattr(builders_by_name[n], "conflicts", None)
            for n in touched
            if getattr(builders_by_name.get(n), "conflicts", None)
        }
        if layered_conflicts:
            for key, group in (getattr(parser, "exclusive_groups", None) or {}).items():
                group_key = key[1] if isinstance(key, tuple) else key
                if group_key in layered_conflicts and group_key not in prior_groups:
                    prior_groups[group_key] = group.required
                    group.required = False

    parser._duho_value_sources_ = sources  # type: ignore[attr-defined]
    parser._duho_merged_defaults_ = dict(eager)  # type: ignore[attr-defined]
    parser._duho_placeholders_ = placeholders  # type: ignore[attr-defined]
    parser._duho_builders_ = builders_by_name  # type: ignore[attr-defined]
    parser._duho_prior_action_state_ = prior_actions  # type: ignore[attr-defined]
    parser._duho_prior_group_state_ = prior_groups  # type: ignore[attr-defined]


def _finalize_layers(
    parser: _argparse.ArgumentParser, cls, parsed, *, defer: bool = False
) -> _ty.Optional[_ty.Callable[[], None]]:
    """Convert whichever placeholders `_stage_layers` installed are still
    untouched on `parsed`, drop one whose ``conflicts=`` sibling was given a
    value on the CLI instead (part 2), and report a bad value the same
    way argparse reports a bad CLI one -- ``parser.error(...)`` (usage text +
    exit 2), never a raw traceback -- for THIS parser only, i.e. only
    once the user's invocation actually reached it.

    A held config-file error is reported first; with `defer`, the call that
    reports it is returned instead, for the caller to make.
    """
    command = vars(parsed).get("#cls", cls)
    report = _held_config_report(parser, cls, command)
    if report is not None and not defer:
        report()
    placeholders: dict[str, object] = getattr(parser, "_duho_placeholders_", None) or {}
    if not placeholders:
        return report
    builders_by_name = getattr(parser, "_duho_builders_", None) or {
        b.name: b for b in cls._getargs_()
    }
    sources: dict[str, str] = parser._duho_value_sources_  # type: ignore[attr-defined]

    untouched: dict[str, _LayeredDefault] = {}
    for name, placeholder in placeholders.items():
        if getattr(parsed, name, None) is placeholder:
            untouched[name] = placeholder

    # An untouched layered member loses to a conflicts= sibling given on the
    # CLI. The sibling need not be layered: check identity against its
    # placeholder, else value against the effective default.
    relevant_conflicts = {
        getattr(builders_by_name[n], "conflicts", None) for n in untouched
    } - {None}
    if relevant_conflicts:
        given_conflicts: set[object] = set()
        for name, builder in builders_by_name.items():
            conflicts = getattr(builder, "conflicts", None)
            if conflicts not in relevant_conflicts or name in untouched:
                continue
            sibling_placeholder = placeholders.get(name)
            is_given = (
                getattr(parsed, name, None) is not sibling_placeholder
                if sibling_placeholder is not None
                else getattr(parsed, name, None) != builder._effective_default_()
            )
            if is_given:
                given_conflicts.add(conflicts)
        for name in list(untouched):
            conflicts = getattr(builders_by_name[name], "conflicts", None)
            if conflicts in given_conflicts:
                del untouched[name]
                setattr(parsed, name, builders_by_name[name]._effective_default_())
                sources.pop(name, None)

    merged: dict[str, object] = {}
    for name, placeholder in untouched.items():
        builder = builders_by_name[name]
        if placeholder.kind == "instance":
            value = placeholder.raw
        else:
            value = _convert_layered_or_error(
                parser, builder, placeholder.raw, placeholder.kind, cls, report
            )
        setattr(parsed, name, value)
        merged[name] = value

    # `.update`, never reassign: a child's `_finalize_layers` already merged
    # into this dict via `_merge_layers_upward` (children finish first).
    parser._duho_merged_defaults_.update(merged)  # type: ignore[attr-defined]
    return report


def _merge_layers_upward(parser: _argparse.ArgumentParser) -> None:
    """Merge this parser's finalized provenance, values and builders into its
    parent's, one level.

    `_duho_parent_parser_` is set at build time. A sibling that was not
    selected never parses, so only the selected chain merges; the root then
    holds the whole chain's maps, which `value_sources` reads.
    """
    parent = getattr(parser, "_duho_parent_parser_", None)
    if parent is None:
        return
    parent_sources = getattr(parent, "_duho_value_sources_", None)
    if parent_sources is None:
        parent_sources = {}
        parent._duho_value_sources_ = parent_sources  # type: ignore[attr-defined]
    parent_sources.update(getattr(parser, "_duho_value_sources_", None) or {})

    parent_merged = getattr(parent, "_duho_merged_defaults_", None)
    if parent_merged is None:
        parent_merged = {}
        parent._duho_merged_defaults_ = parent_merged  # type: ignore[attr-defined]
    parent_merged.update(getattr(parser, "_duho_merged_defaults_", None) or {})

    parent_builders = getattr(parent, "_duho_builders_", None)
    if parent_builders is None:
        parent_builders = {}
        parent._duho_builders_ = parent_builders  # type: ignore[attr-defined]
    parent_builders.update(getattr(parser, "_duho_builders_", None) or {})


def _stash_layer_state(
    parser: _argparse.ArgumentParser,
    cls,
    config_table: dict | None,
    instance_overrides: dict | None = None,
    env=None,
) -> None:
    """Attach `cls`'s config-table slice (for the root call also the instance
    overrides and env mapping) to `parser`, then recurse through the static
    ``_subcommands_`` tree. Pure dict slicing, so it cannot raise.

    Conversion happens later in each node's patched ``parse_known_args``
    (`_stage_layers`/`_finalize_layers`); `duho.app` stashes its dynamic
    commands the same way from `runtime._apply_app_config_layers`.
    """
    parser._duho_raw_config_table_ = config_table or {}  # type: ignore[attr-defined]
    parser._duho_instance_overrides_ = instance_overrides  # type: ignore[attr-defined]
    parser._duho_env_ = env  # type: ignore[attr-defined]

    subcommands = getattr(cls, "_subcommands_", None)
    if not subcommands:
        return
    subparsers_action = _parsers.find_subparsers(parser)
    if subparsers_action is None:
        return
    from .args._naming import _command_name  # lazy: avoids a circular import (duho.args

    # re-exports this module's own public names)
    choices = subparsers_action.choices or {}
    for sub in subcommands:
        sub_name = _command_name(sub)
        sub_parser = choices.get(sub_name)
        if sub_parser is None:
            continue
        sub_table = config_table.get(sub_name) if config_table else None
        sub_table = sub_table if isinstance(sub_table, dict) else {}
        # Instance overrides and an explicit env mapping are root-only; a
        # nested subcommand only ever gets its own config-table slice.
        _stash_layer_state(sub_parser, sub, sub_table)


def _values_differ(a: object, b: object) -> bool:
    try:
        return bool(a != b)
    except Exception:
        return True


def _instance_overrides(instance: object) -> dict[str, object]:
    """The field values of `instance` that count as set by its caller.

    A field counts when it was passed to the constructor or when its value
    differs from what the constructor seeded. An instance with no record (a
    copy, or a class that cannot be weak-referenced) counts a field when its
    value differs from the field's effective default.
    """
    from .args._argsclass import (  # lazy: avoids a circular import
        _duho_explicit_instance_fields,
        _duho_seeded_instance_values,
    )

    explicit = _duho_explicit_instance_fields.get(id(instance))
    seeded = _duho_seeded_instance_values.get(id(instance))
    overrides: dict[str, object] = {}
    values = vars(instance)
    for builder in type(instance)._getargs_():
        name = builder.name
        if name not in values:
            continue
        value = values[name]
        if explicit is not None and name in explicit:
            overrides[name] = value
            continue
        if seeded is not None:
            baseline = seeded.get(name, NOT_DEFINED)
        else:
            baseline = builder._effective_default_()
        if baseline is NOT_DEFINED or _values_differ(value, baseline):
            overrides[name] = value
    return overrides


def _apply_layers(
    parser: _argparse.ArgumentParser,
    cls,
    *,
    env: _ty.Mapping[str, str] | None = None,
    config: str | _pathlib.Path | dict | None = None,
    instance: object = None,
    validate: bool = True,
    config_source: str | None = None,
) -> dict:
    """The one layering entry point, used by `duho.main`, `duho.parse`,
    `duho.parse_globals` and `duho.app`.

    Resolves `config` once (a path or None, or an already-loaded dict; with
    `config_source` saying where the path came from, see :func:`_read_config`), takes
    `instance`'s overrides (`_instance_overrides`) and stashes both, plus
    `env`, across `cls`'s static ``_subcommands_`` tree; conversion is deferred.
    Returns the resolved config dict so `duho.app` need not load it twice.
    `validate=False` skips ``_config_validate_``, for a caller whose command
    tree is not complete yet.
    """
    _config_validate_policy(cls)
    raw_config = (
        config
        if isinstance(config, _ty.Mapping)
        else _resolve_config_or_error(parser, cls, config, config_source)
    )
    overrides = None
    if instance is not None:
        overrides = _instance_overrides(instance)
    _stash_layer_state(parser, cls, raw_config, overrides, env)
    if validate and not isinstance(config, _ty.Mapping):
        _enforce_config_validate(
            parser,
            cls,
            raw_config,
            lambda: _unknown_config_keys(parser, cls, raw_config),
        )
    return raw_config


def _apply_default_layers_one(
    parser: _argparse.ArgumentParser, cls, config_table: dict
) -> None:
    """Apply env/config layers to one parser immediately, not deferred.

    For `duho.app`'s module commands, whose subparser is a bare stdlib one with
    no patched ``parse_known_args`` to defer through. A bad value therefore
    raises before parsing, unlike the class-command path.
    """
    builders_by_name = {b.name: b for b in cls._getargs_()}
    sources: dict[str, str] = {}
    merged: dict[str, object] = {}

    for name, raw in _raw_config_values(cls, config_table).items():
        builder = builders_by_name[name]
        failure = None
        try:
            merged[name] = builder.convert_layered(raw, source="config")
        except Exception as exc:
            failure = _layered_failure_message(builder, exc, "config", cls)
        if failure is not None:
            # Raised outside the `except`, so the failing exception (which can
            # carry the raw value) is never chained; `app()`'s module commands
            # have no deferred seam to report through.
            raise ValueError(failure) from None
        sources[name] = "config"

    for name, raw in _raw_env_values(cls).items():
        builder = builders_by_name[name]
        failure = None
        try:
            merged[name] = builder.convert_layered(raw, source="env")
        except Exception as exc:
            failure = _layered_failure_message(builder, exc, "env", cls)
        if failure is not None:
            raise ValueError(failure) from None
        sources[name] = "env"

    if merged:
        actions_by_dest = {action.dest: action for action in parser._actions}
        for name in list(merged):
            action = actions_by_dest.get(name)
            if action is not None and action.default is _argparse.SUPPRESS:
                del merged[name]
                sources.pop(name, None)

    if merged:
        parser.set_defaults(**merged)
        for action in parser._actions:
            if action.dest in merged:
                action.required = False
        layered_conflicts = {
            getattr(builders_by_name[n], "conflicts", None)
            for n in merged
            if getattr(builders_by_name.get(n), "conflicts", None)
        }
        if layered_conflicts:
            for key, group in (getattr(parser, "exclusive_groups", None) or {}).items():
                group_key = key[1] if isinstance(key, tuple) else key
                if group_key in layered_conflicts:
                    group.required = False

    parser._duho_value_sources_ = sources  # type: ignore[attr-defined]
    parser._duho_merged_defaults_ = merged  # type: ignore[attr-defined]


class ConfigSource(_ty.NamedTuple):
    """The config file read for a parse and where its path came from."""

    path: _pathlib.Path
    #: ``"argument"``, ``"field"``, ``"env"`` or ``"default"``.
    source: str


def config_source(parsed: object) -> _ty.Optional[ConfigSource]:
    """The config file in force for a parsed (sub)command instance, or ``None``.

    ``None`` when no file was read (none named, an empty path, an absent default
    file or no ``_config_``) and for an instance that was not produced by a parse.
    """
    from .args._argsclass import _duho_instance_last_parser_  # lazy: circular

    # Per instance only: the per-class parser is shared and may be a later parse's.
    parser = _duho_instance_last_parser_.get(id(parsed))
    # The file is resolved on the root parser; walk up from the selected leaf.
    while parser is not None:
        path = getattr(parser, "_duho_config_path_", None)
        if path is not None:
            return ConfigSource(path, parser._duho_config_source_)
        parser = getattr(parser, "_duho_parent_parser_", None)
    return None


def config_missing(parsed: object) -> _ty.Optional[_pathlib.Path]:
    """The default ``_config_`` path looked for and not found for a parsed
    (sub)command instance, ``~`` expanded, or ``None``.

    ``None`` when a file was read, when none was looked for (no ``_config_``, an
    empty path) and for an instance that was not produced by a parse.
    """
    from .args._argsclass import _duho_instance_last_parser_  # lazy: circular

    # A file read by this parser or a parent wins over an absent default.
    if config_source(parsed) is not None:
        return None
    parser = _duho_instance_last_parser_.get(id(parsed))
    while parser is not None:
        missing = getattr(parser, "_duho_config_missing_", None)
        if missing is not None:
            return missing
        parser = getattr(parser, "_duho_parent_parser_", None)
    return None


def value_sources(parsed: object) -> dict[str, str]:
    """Report the origin layer ("cli", "env", "config", "instance", or
    "default") of each field on a parsed instance produced by
    `duho.parse`/`duho.main`.

    Looks up the owning parser via the per-INSTANCE
    `_duho_instance_last_parser_` linkage stashed during dispatch (see
    `_initparser_`) first -- falling back to the per-class
    `_duho_last_parser_` one, read through ``type(parsed).__dict__`` rather
    than ``getattr`` -- ``getattr`` follows the MRO, so a never-parsed
    SUBCLASS of an already-parsed base (or of bare ``Args``, parsed every
    time `duho.app` runs without a root) would otherwise inherit its base's
    stale parser and report bogus sources instead of the documented ``{}``.
    The per-instance lookup matters because the per-class one is shared by
    EVERY instance of that class: without it, parsing the same class a
    second time (a different config file, say) would silently change what an
    OLDER, already-returned instance reports here too. Returns `{}` when
    unavailable (e.g. the instance wasn't produced via a parser built by this
    framework, or no parse has happened yet for its class).

    For a SUBCOMMAND instance, root/global fields are included too:
    `_merge_layers_upward` folds each actually-selected parser's own
    provenance/builders up into its parent's as dispatch unwinds, so by the
    time the root's own `_duho_last_parser_` linkage is read here it already
    holds the whole selected chain, not just the deepest class's own fields.

    A field is "cli" if its parsed value differs from the effective default
    that was in effect for that parse -- the merged env/config/instance value
    when the field was touched by one of those layers, else the class
    default. Otherwise it's whatever layer contributed that default
    ("env"/"config"/"instance"), or "default" if no layer touched it (value
    == the untouched class default).
    """
    from .args._argsclass import _duho_instance_last_parser_  # lazy: avoids a circular

    # import (duho.args re-exports this module's own public names).
    parser = _duho_instance_last_parser_.get(id(parsed))
    if parser is None:
        parser = type(parsed).__dict__.get("_duho_last_parser_")
    if parser is None:
        return {}
    sources: dict[str, str] = getattr(parser, "_duho_value_sources_", None) or {}
    merged: dict[str, object] = getattr(parser, "_duho_merged_defaults_", None) or {}
    builders: dict[str, object] = dict(getattr(parser, "_duho_builders_", None) or {})
    builders.update({b.name: b for b in type(parsed)._getargs_()})

    result: dict[str, str] = {}
    for name, builder in builders.items():
        if not hasattr(parsed, name):
            continue
        value = getattr(parsed, name)
        if name in merged:
            effective_default = merged[name]
            layer = sources.get(name, "default")
        else:
            # Use the builder's EFFECTIVE default (e.g. False for an undeclared
            # store_true bool), not the raw declared default (NOT_DEFINED), or a
            # field left at its argparse default is mislabeled "cli".
            effective_default = builder._effective_default_()
            layer = "default"
        result[name] = layer if value == effective_default else "cli"
    return result
