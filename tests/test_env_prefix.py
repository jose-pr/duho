"""``_env_prefix_``: an environment variable for every field of a class."""

import json
import logging
from typing import Annotated

import pytest

import duho
from duho import Cli, Cmd, ConfigArgs, LoggingArgs, Meta, OutputArgs
from duho.testing import invoke

PREFIXED = (
    "APP_PORT",
    "APP_NAME",
    "APP_OTHER",
    "APP_TAGS",
    "APP_FLAG",
    "APP_VERBOSE",
    "APP_FORMAT",
    "OWN_VAR",
    "COMPUTED_PORT",
    "PVE_HOST",
    "PVE_TARGET",
)


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    for var in PREFIXED:
        monkeypatch.delenv(var, raising=False)


class Plain(Cmd):
    _env_prefix_ = "APP_"
    port: int = 1
    "The port"
    ("--port",)
    name: str = "base"
    ("--name",)
    other: Annotated[str, Meta(env="OWN_VAR")] = "o"
    ("--other",)
    tags: list[str] = []
    ("--tags",)

    def __call__(self):
        return 0


class Plain2(Plain):
    """Inherits the prefix and the fields."""


class Computed(Cmd):
    _env_prefix_ = staticmethod(lambda cls: cls.__name__.upper() + "_")
    port: int = 1
    ("--port",)


class Unset(Cmd):
    port: int = 1
    ("--port",)


def _builder(cls, name):
    return {b.name: b for b in cls._getargs_()}[name]


def test_string_prefix_gives_every_field_a_name():
    assert [b.env for b in Plain._getargs_()] == [
        "APP_PORT",
        "APP_NAME",
        "OWN_VAR",
        "APP_TAGS",
    ]


def test_explicit_meta_env_wins(monkeypatch):
    monkeypatch.setenv("APP_OTHER", "prefixed")
    monkeypatch.setenv("OWN_VAR", "explicit")
    assert duho.parse(Plain, []).other == "explicit"


def test_value_from_the_variable(monkeypatch):
    monkeypatch.setenv("APP_PORT", "9")
    monkeypatch.setenv("APP_TAGS", "a")
    parsed = duho.parse(Plain, [])
    assert parsed.port == 9 and parsed.tags == ["a"]
    assert duho.value_sources(parsed)["port"] == "env"


def test_cli_beats_the_variable(monkeypatch):
    monkeypatch.setenv("APP_PORT", "9")
    assert duho.parse(Plain, ["--port", "3"]).port == 3


def test_bad_value_is_a_usage_error(monkeypatch):
    monkeypatch.setenv("APP_PORT", "x")
    res = invoke(Plain, [])
    assert res.status == 2 and "APP_PORT" in res.stderr


def test_variable_beats_config_and_class_default(monkeypatch, tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"port": 5, "name": "cfg"}), encoding="utf-8")
    monkeypatch.setenv("APP_PORT", "9")
    parsed = duho.parse(Plain, [], config=cfg)
    assert (parsed.port, parsed.name) == (9, "cfg")
    assert duho.parse(Plain, []).name == "base"


def test_callable_gets_the_command_class(monkeypatch):
    assert _builder(Computed, "port").env == "COMPUTED_PORT"
    monkeypatch.setenv("COMPUTED_PORT", "7")
    assert duho.parse(Computed, []).port == 7


def test_subclass_inherits_the_prefix(monkeypatch):
    monkeypatch.setenv("APP_PORT", "4")
    assert duho.parse(Plain2, []).port == 4

    class Child(Plain):
        extra: int = 0
        ("--extra",)

    assert _builder(Child, "extra").env == "APP_EXTRA"

    class Override(Plain):
        _env_prefix_ = "OTHER_"

    assert _builder(Override, "port").env == "OTHER_PORT"
    assert _builder(Plain, "port").env == "APP_PORT"


def test_class_without_the_attribute_is_unchanged():
    assert _builder(Unset, "port").env is None


def test_none_from_a_callable_means_no_prefix():
    class NoPrefix(Cmd):
        _env_prefix_ = staticmethod(lambda cls: None)
        port: int = 1
        ("--port",)

    assert _builder(NoPrefix, "port").env is None


def test_a_prefix_that_is_not_text_is_a_type_error():
    class Bad(Cmd):
        _env_prefix_ = 3
        port: int = 1
        ("--port",)

    with pytest.raises(TypeError, match="_env_prefix_"):
        Bad._getargs_()


class Presets(LoggingArgs, ConfigArgs, OutputArgs, Cli):
    _parsername_ = "presets-app"
    _env_prefix_ = "APP_"
    _subcommands_ = [Plain]
    flag: bool = False
    ("--flag",)


def test_preset_fields_get_no_env_name():
    envs = {b.name: b.env for b in Presets._getargs_()}
    assert envs["flag"] == "APP_FLAG"
    for name in ("verbose", "quiet", "loglevels", "config", "format", "json"):
        assert envs[name] is None, name


def test_preset_fields_ignore_a_variable_named_like_them(monkeypatch):
    monkeypatch.setenv("APP_VERBOSE", "3")
    monkeypatch.setenv("APP_FORMAT", "json")
    monkeypatch.setenv("APP_FLAG", "1")
    parsed = duho.parse(Presets, ["plain"])
    assert (parsed.verbose, parsed.format, parsed.flag) == (0, "text", True)


class Shown(Plain):
    _help_formatter_ = duho.DefaultsFormatter


def test_help_shows_where_a_value_came_from(monkeypatch, capsys):
    monkeypatch.setenv("APP_PORT", "9")
    with pytest.raises(SystemExit):
        duho.main(Shown, ["--help"])
    out = capsys.readouterr().out
    assert "(from env APP_PORT)" in out and "9)" not in out


def test_misspelled_attribute_is_warned(caplog):
    class Typo(Cmd):
        _env_prefx_ = "A_"
        port: int = 1
        ("--port",)

    with caplog.at_level(logging.WARNING, logger="duho.args"):
        Typo._parser_()
    assert "_env_prefix_" in caplog.text


def test_known_attribute_is_not_warned(caplog):
    with caplog.at_level(logging.WARNING, logger="duho.args"):
        Plain._parser_()
    assert "_env_prefix_" not in caplog.text


class Connection(duho.Args):
    _env_prefix_ = "PVE_"
    _env_prefix_own_fields_ = True
    host: str = "h"
    "The host"
    ("--host",)
    token: Annotated[str, Meta(env="OWN_VAR")] = "t"
    ("--token",)


class Backup(Connection, Cmd):
    target: str = "local"
    "The target"
    ("--target",)

    def __call__(self):
        return 0


class Report(Connection, Cmd):
    _env_prefix_ = "REPORT_"
    out: str = "-"
    ("--out",)


class Other(duho.Args):
    _env_prefix_ = "APP_"
    name: str = "n"
    ("--name",)


def _envs(cls):
    return {b.name: b.env for b in cls._getargs_()}


def test_a_limited_prefix_names_only_the_declaring_classes_fields():
    assert _envs(Backup) == {"host": "PVE_HOST", "token": "OWN_VAR", "target": None}
    assert _envs(Connection) == {"host": "PVE_HOST", "token": "OWN_VAR"}


def test_a_redeclared_field_keeps_the_name():
    class Redeclared(Backup):
        host: str = "other"
        ("--host",)
        token: str = "plain"
        ("--token",)

    assert _envs(Redeclared)["host"] == "PVE_HOST"
    # The redeclaration drops the explicit name, as without a limit.
    assert _envs(Redeclared)["token"] == "PVE_TOKEN"


@pytest.mark.parametrize("first", ["limited", "general"])
def test_two_mixins_with_one_limited(first):
    bases = (Connection, Other) if first == "limited" else (Other, Connection)

    class Both(*bases, Cmd):
        extra: int = 0
        ("--extra",)

    assert _envs(Both) == {
        "host": "PVE_HOST",
        "token": "OWN_VAR",
        "name": "APP_NAME",
        "extra": "APP_EXTRA",
    }


def test_two_limited_mixins():
    class Second(duho.Args):
        _env_prefix_ = "APP_"
        _env_prefix_own_fields_ = True
        name: str = "n"
        ("--name",)

    class Both(Connection, Second, Cmd):
        extra: int = 0
        ("--extra",)

    assert _envs(Both)["host"] == "PVE_HOST"
    assert _envs(Both)["name"] == "APP_NAME"
    assert _envs(Both)["extra"] is None


def test_a_subclass_with_its_own_prefix_still_wins():
    assert _envs(Report) == {
        "host": "REPORT_HOST",
        "token": "OWN_VAR",
        "out": "REPORT_OUT",
    }

    class Off(Connection, Cmd):
        _env_prefix_ = None

    assert _envs(Off) == {"host": None, "token": "OWN_VAR"}


def test_a_limited_prefix_leaves_an_inherited_one_in_place():
    class Base(Cmd):
        _env_prefix_ = "APP_"
        port: int = 1
        ("--port",)

    class Narrow(Base):
        _env_prefix_ = "PVE_"
        _env_prefix_own_fields_ = True
        host: str = "h"
        ("--host",)

    assert _envs(Narrow) == {"port": "APP_PORT", "host": "PVE_HOST"}


def test_a_limited_function_gets_the_command_class_and_its_type_is_checked():
    class Computed_(duho.Args):
        _env_prefix_ = staticmethod(lambda cls: cls.__name__.upper() + "_")
        _env_prefix_own_fields_ = True
        port: int = 1
        ("--port",)

    class Leaf(Computed_, Cmd):
        pass

    assert _envs(Leaf) == {"port": "LEAF_PORT"}

    class Bad(duho.Args):
        _env_prefix_ = 3
        _env_prefix_own_fields_ = True
        port: int = 1
        ("--port",)

    with pytest.raises(TypeError, match="_env_prefix_"):
        Bad._getargs_()


def test_a_false_flag_changes_nothing():
    class Wide(Connection, Cmd):
        _env_prefix_ = "PVE_"
        _env_prefix_own_fields_ = False
        target: str = "local"
        ("--target",)

    assert _envs(Wide)["target"] == "PVE_TARGET"


def test_values_help_and_agent_help_show_only_the_limited_names(monkeypatch, capsys):
    monkeypatch.setenv("PVE_HOST", "box")
    monkeypatch.setenv("PVE_TARGET", "no")
    parsed = duho.parse(Backup, [])
    assert (parsed.host, parsed.target) == ("box", "local")

    class Shown_(Backup):
        _help_formatter_ = duho.DefaultsFormatter

    with pytest.raises(SystemExit):
        duho.main(Shown_, ["--help"])
    out = capsys.readouterr().out
    assert "(from env PVE_HOST)" in out and "PVE_TARGET" not in out

    duho.print_agent_help(Backup)
    fields = capsys.readouterr().out
    assert "PVE_HOST" in fields and "PVE_TARGET" not in fields


def test_the_flag_is_a_known_attribute(caplog):
    with caplog.at_level(logging.WARNING, logger="duho.args"):
        Backup._parser_()
    assert "_env_prefix_own_fields_" not in caplog.text
