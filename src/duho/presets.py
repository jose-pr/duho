"""Pre-configured argument classes for common patterns."""

from __future__ import annotations

import argparse as _argparse
import logging as _logging
import os as _os
import pathlib as _pathlib
import typing as _ty

from . import logging as _duho_logging
from .args import Args, Meta, UpdateAction
from .args._naming import _command_name as _command_name
from .args._entry import _logger_name_for
from ._introspect import _own_annotations
from ._outcome import _render
from .logging import parse_loglevels


def _loglevels_type(text: str) -> "dict[str, int]":
    return parse_loglevels(text)


def _loglevel_value(text: str) -> int:
    """One level (a name or an integer) as a number, for a config table value."""
    try:
        levels = parse_loglevels(text)
    except _argparse.ArgumentTypeError as exc:
        raise ValueError(str(exc)) from None
    if list(levels) != [""]:
        raise ValueError(f"expected a single level name or number, got {text!r}")
    return levels[""]


# Read by the layering code to convert each value of a `[loglevels]` table.
_loglevels_type.value_factory = _loglevel_value  # type: ignore[attr-defined]


def _stepped_level(base: "_ty.Union[int, str]", verbose: int, quiet: int) -> int:
    """The numeric level ``verbose`` ``-v`` and ``quiet`` ``-q`` steps reach from ``base``.

    ``base`` is a level number or name and must be a registered level.
    """
    number = _loglevel_value(base) if isinstance(base, str) else base
    levels = list(_duho_logging.VERBOSE_LEVELS.keys())
    if number not in levels:
        raise ValueError(f"_base_loglevel_ {base!r} is not a registered log level")
    index = levels.index(number) + verbose - quiet
    return levels[max(0, min(index, len(levels) - 1))]


def _apply_loglevels(
    ns: "Args", default_logger: str, root_cls: "_ty.Optional[type]" = None
) -> "dict[str, int]":
    """Apply parsed ``loglevels``/``verbose``/``quiet`` fields to loggers.

    Module-level so it works on any object carrying ``LoggingArgs``'s data
    fields, such as a plain ``Cmd`` leaf under a ``LoggingArgs`` root, which
    lacks ``_set_loglevels_``/``_logger_``. ``default_logger`` receives the
    -v/-q level (or a bare ``--loglevel LEVEL``). Prefers
    ``ns._verbose_loglevel_()``, so a subclass override is honored, over a step
    from ``root_cls``'s ``_base_loglevel_``.
    """
    loglevels = ns.loglevels.copy()
    # Names passed explicitly via `--loglevel name:LEVEL`, captured before
    # `default_logger` is added: only these get the descendant walk below.
    explicit_names = set(loglevels)
    # A bare `--loglevel LEVEL` ({"": LEVEL}) raises the app's own logger too,
    # unless -v/-q (which win) or an explicit entry already claims the default.
    default = loglevels.get("") if not (ns.verbose or ns.quiet) else None
    if default is None:
        verbose_loglevel = getattr(ns, "_verbose_loglevel_", None)
        if verbose_loglevel is not None:
            default = verbose_loglevel()
        else:
            base = getattr(root_cls, "_base_loglevel_", LoggingArgs._base_loglevel_)
            default = _stepped_level(base, ns.verbose, ns.quiet)
    # An explicit `--loglevel app:LEVEL` covers `app.*`, so skip the -v/-q default
    # for a dispatched logger inside it (`app.scan`): its own level would override
    # the ancestor the user named.
    covered = any(
        default_logger == name or default_logger.startswith(name + ".")
        for name in explicit_names
        if name
    )
    if not covered:
        loglevels.setdefault(default_logger, default)
    for name, level in loglevels.items():
        _logging.getLogger(name).setLevel(level)
        if name and name in explicit_names:
            # `--loglevel app:LEVEL` applies to the `app.*` subtree, so also set
            # existing descendants that have their own level. Only for explicit
            # names: the injected -v/-q default would pin a library's own levels.
            prefix = name + "."
            logger_dict = _logging.Logger.manager.loggerDict
            for existing_name in list(logger_dict):
                if not existing_name.startswith(prefix):
                    continue
                # Read the raw registry entry: `getLogger` would promote a
                # `PlaceHolder` to a real Logger. Skip anything that is not one.
                existing = logger_dict.get(existing_name)
                if not isinstance(existing, _logging.Logger):
                    continue
                # A NOTSET child already inherits from its parent; pinning it would
                # break the library's own later `.setLevel` on an ancestor.
                if existing.level == _logging.NOTSET:
                    continue
                existing.setLevel(level)
    return loglevels


class LoggingArgs(Args):
    """Args subclass with built-in -v/-q and --loglevel support.

    ``LoggingArgs`` is a **data mixin** (verbosity fields + ``_set_loglevels_``
    + the ``_logger_`` property); it defines no ``__call__`` and is
    NOT itself runnable. Since the ``Args``/``Cmd`` split, combine it
    with ``Cmd`` to get a runnable command with logging::

        class MyApp(LoggingArgs, Cmd):
            _version_ = "1.2.3"

            def __call__(self):
                self._logger_.info("running")
                return 0

    **Recommended base order: ``(LoggingArgs, Cmd)``** -- data mixin first,
    executable base last (reads "add logging to a command"). Both orders
    resolve correctly because ``LoggingArgs`` overrides no ``Cmd`` member;
    ``_logger_``/``_set_loglevels_`` come from ``LoggingArgs`` and
    ``__call__`` from ``Cmd`` regardless of order.

    Set a class attr ``_version_`` to opt into a ``--version`` flag; no
    separate preset class is needed. ``--version`` prints
    ``"%(prog)s 1.2.3"`` and exits 0. It is skipped if a ``version``-dest
    action already exists (e.g. supplied by a parent parser).
    """

    # Seed `_duho_constants_` like `Args`/`Cmd`/`Cli`: every field carries its
    # flags in `Meta(...)`, so no source scan is needed (and none is possible
    # in a build that ships no .py source).
    _duho_constants_: dict = {}

    loglevels: _ty.Annotated[
        dict[str, int],
        Meta(
            type=_loglevels_type,
            action=UpdateAction,
            flags=("--loglevel",),
            metavar="[NAME:]LEVEL[,...]",
            help=lambda: (
                "Set a logger's level, e.g. --loglevel mypkg:DEBUG "
                f"(levels: {_duho_logging.VERBOSE_HELP})"
            ),
        ),
    ] = {}

    # Both the short and long spellings, as the shipped header documents.
    verbose: _ty.Annotated[
        int,
        Meta(
            action="count",
            flags=("-v", "--verbose"),
            help="Increase verbosity (repeatable)",
        ),
    ] = 0

    quiet: _ty.Annotated[
        int,
        Meta(
            action="count",
            flags=("-q", "--quiet"),
            help="Decrease verbosity (repeatable)",
        ),
    ] = 0

    #: The level ``-v``/``-q`` step from: a level number or name. A plain
    #: ``Cmd`` leaf under a ``LoggingArgs`` root uses the root's value.
    _base_loglevel_: _ty.Union[int, str] = _logging.INFO

    def _verbose_loglevel_(self) -> int:
        """Convert verbose/quiet count to a NUMERIC log level.

        ``VERBOSE_LEVELS`` is keyed by int, so this returns the level number
        (e.g. ``logging.DEBUG``), not a level name. The count steps from
        ``_base_loglevel_``.
        """
        return _stepped_level(self._base_loglevel_, self.verbose, self.quiet)

    def _set_loglevels_(self) -> "dict[str, int]":
        """Apply parsed log levels to loggers."""
        return _apply_loglevels(self, self._logger_.name)

    @property
    def _logger_(self) -> "_logging.Logger":
        """The logger this command's verbosity flags apply to.

        A ``_logger_name_`` declared on this class or on the root that
        dispatched it, else the application's name (see
        ``duho.args._logger_name_for``). Works for a directly constructed
        command whose parser was never built.
        """
        return _logging.getLogger(_logger_name_for(self))


def _config_path(text: str) -> _ty.Optional[_pathlib.Path]:
    """The ``--config`` value: ``~`` expanded, and a file that exists.

    Empty text is ``None``: no file, and the class's ``_config_`` is not read.
    """
    if text == "":
        return None
    path = _pathlib.Path(_os.path.expanduser(text))
    if not path.is_file():
        raise _argparse.ArgumentTypeError(f"no such file: {text}")
    return path


class ConfigArgs(Args):
    """A data mixin that adds ``--config FILE`` (``-c``) and reads that file.

    The file's values become defaults under the command line, and its format is
    chosen by its suffix (see ``duho.config``). ``ConfigArgs`` sets
    ``_config_field_``, so list it BEFORE ``Cli``, which declares that name as
    ``None``: ``class App(ConfigArgs, LoggingArgs, Cli)``.
    """

    _duho_constants_: dict = {}

    config: _ty.Annotated[
        _ty.Optional[_pathlib.Path],
        Meta(
            type=_config_path,
            flags=("--config", "-c"),
            metavar="FILE",
            help="Configuration file",
        ),
    ] = None

    # Typed as on `Cli`, so the two bases agree for a type checker.
    _config_field_: _ty.Optional[str] = "config"

    def __init_subclass__(cls, **kwargs: _ty.Any) -> None:
        super().__init_subclass__(**kwargs)
        # A ConfigArgs class that sets `_config_field_ = None` turned the flag off,
        # for its subclasses too; None from any other base is the wrong order.
        owner = next(base for base in cls.__mro__ if "_config_field_" in vars(base))
        if cls._config_field_ is None and not issubclass(owner, ConfigArgs):
            raise TypeError(
                f"{cls.__qualname__}: ConfigArgs must come before Cli in the base "
                "classes, or Cli's _config_field_ = None hides the --config field"
            )


class OutputArgs(Args):
    """A data mixin that adds ``--format {text,json}`` and ``--json``, and ``_output_``.

    ``self._output_(value, text=None)`` prints ``value`` as the user asked: indented
    JSON for ``--json`` or ``--format json``, else ``text`` (a ``str``, or a callable
    taking ``value`` and returning one) or, with no ``text``, duho's own rendering of
    ``value``. Nothing is printed implicitly. A class that declares a ``format`` or a
    ``json`` field of its own, or inherits one, cannot use this mixin (``TypeError``).
    """

    _duho_constants_: dict = {}

    format: _ty.Annotated[
        _ty.Literal["text", "json"],
        Meta(flags=("--format",), help="Output format"),
    ] = "text"

    json: _ty.Annotated[
        bool,
        Meta(action="store_true", flags=("--json",), help="Same as --format json"),
    ] = False

    def __init_subclass__(cls, **kwargs: _ty.Any) -> None:
        super().__init_subclass__(**kwargs)
        for klass in cls.__mro__:
            if klass is OutputArgs:
                continue
            clash = sorted(_OUTPUT_FIELDS.intersection(_own_annotations(klass)))
            if clash:
                raise TypeError(
                    f"{cls.__qualname__}: OutputArgs adds the field {clash[0]!r}, "
                    f"which {klass.__qualname__} already declares"
                )

    def _output_(
        self,
        value: object,
        *,
        text: "_ty.Union[str, _ty.Callable[[_ty.Any], str], None]" = None,
    ) -> None:
        """Print ``value`` in the format the command line chose."""
        if self.json or self.format == "json":
            import json

            print(json.dumps(value, indent=2, ensure_ascii=False, default=str))
        elif text is None:
            print(_render(value))
        else:
            print(text(value) if callable(text) else text)


_OUTPUT_FIELDS = frozenset(("format", "json"))


__all__ = ["ConfigArgs", "LoggingArgs", "OutputArgs"]
