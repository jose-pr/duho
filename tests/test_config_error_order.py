"""A held config error is reported after logging setup, and not at all for a command
that ignores the config layer."""

import json
from typing import Annotated

import pytest

import duho
from duho import Cli, Cmd, ConfigArgs, LoggingArgs, Meta
from duho.exceptions import ConfigError

EVENTS: list = []
VAR = "ORDER_PORT"


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    EVENTS.clear()
    monkeypatch.delenv("DUHO_TRACEBACK", raising=False)
    monkeypatch.delenv(VAR, raising=False)


def _setup(self):
    EVENTS.append("setup")
    return {}


class Go(Cmd):
    _parsername_ = "go"
    _set_loglevels_ = _setup

    def __call__(self):
        EVENTS.append("run")
        return 0


def _hook(message, code):
    EVENTS.append("report %d" % code)


def _loader(path):
    raise ConfigError("boom")


def _strict_fn(args, config):
    raise ValueError("refused")


def _root(*bases, **extra):
    body = {
        "_parsername_": "prog",
        "_subcommands_": [Go],
        "_completion_command_": True,
        "_errors_": {ConfigError: 3},
        "_report_error_": staticmethod(_hook),
        "_set_loglevels_": _setup,
        "__module__": __name__,
        "__annotations__": {},
        **extra,
    }
    return type("Root", bases or (ConfigArgs, LoggingArgs, Cli), body)


def _go(kind, root, argv, **kwargs):
    try:
        if kind == "main":
            return duho.main(root, argv, **kwargs)
        if kind == "app":
            return duho.app(root, argv=argv, **kwargs)
        if kind == "parse":
            return duho.run(root, argv, exit="parse")
        return duho.run(root, argv, exit=False)
    except SystemExit as exc:
        return exc.code


KINDS = ["main", "app", "run", "parse"]

# Each way a file can be refused: the root's attributes, the file text, the status.
BROKEN = {
    "loader": ({"_config_loader_": staticmethod(_loader)}, "{}", 3),
    "malformed": ({}, "{", 2),
    "strict": ({"_config_validate_": "strict"}, '{"nope": 1}', 2),
    "function": ({"_config_validate_": staticmethod(_strict_fn)}, "{}", 2),
}


def _broken(tmp_path, how):
    extra, text, status = BROKEN[how]
    path = tmp_path / "c.json"
    path.write_text(text, encoding="utf-8")
    return _root(**extra), ["--config", str(path)], status


@pytest.mark.parametrize("how", BROKEN)
@pytest.mark.parametrize("kind", KINDS)
def test_the_report_comes_after_logging_setup(kind, how, tmp_path):
    root, argv, status = _broken(tmp_path, how)
    assert _go(kind, root, argv + ["go"]) == status
    assert EVENTS == ["setup", "report %d" % status]


@pytest.mark.parametrize("kind", ["main", "app"])
def test_without_logging_setup_the_error_is_only_reported(kind, tmp_path):
    root, argv, status = _broken(tmp_path, "loader")
    assert _go(kind, root, argv + ["go"], setup_logging=False) == status
    assert EVENTS == ["report 3"]


@pytest.mark.parametrize("how", BROKEN)
@pytest.mark.parametrize("kind", KINDS)
def test_completion_prints_the_script_whatever_the_file_holds(
    kind, how, tmp_path, capsys
):
    root, argv, _ = _broken(tmp_path, how)
    assert _go(kind, root, argv + ["completion", "bash"]) in (0, None)
    captured = capsys.readouterr()
    assert "complete" in captured.out and captured.err == ""
    assert not [event for event in EVENTS if event.startswith("report")]


class Needs(Cmd):
    _parsername_ = "needs"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        raise RuntimeError("built without its config")


class NoTail(Cmd):
    _parsername_ = "no-tail"
    _allow_passthrough_ = False

    def __call__(self):
        return 0


@pytest.mark.parametrize("tail", [["needs"], ["no-tail", "--", "x"], ["go", "extra"]])
@pytest.mark.parametrize("kind", ["main", "app"])
def test_the_config_error_still_wins_over_a_later_failure(kind, tail, tmp_path):
    path = tmp_path / "c.json"
    path.write_text("{}", encoding="utf-8")
    root = _root(
        _config_loader_=staticmethod(_loader), _subcommands_=[Go, Needs, NoTail]
    )
    assert _go(kind, root, ["--config", str(path), *tail]) == 3
    assert EVENTS[-1] == "report 3"


@pytest.mark.parametrize("kind", ["main", "app"])
def test_the_config_error_still_wins_over_a_bad_variable(kind, tmp_path, monkeypatch):
    # No `--config`, whose prepass would convert the variable before the file is read.
    path = tmp_path / "c.json"
    path.write_text("{}", encoding="utf-8")
    monkeypatch.setenv(VAR, "x")
    root = _root(
        LoggingArgs,
        Cli,
        _config_=str(path),
        _config_loader_=staticmethod(_loader),
        __annotations__={"port": Annotated[int, Meta(env=VAR)]},
        port=1,
    )
    assert _go(kind, root, ["go"]) == 3
    assert EVENTS == ["report 3"]


def test_the_config_error_wins_over_a_missing_required_option_of_app(tmp_path):
    path = tmp_path / "c.json"
    path.write_text("{}", encoding="utf-8")
    root = _root(
        LoggingArgs,
        Cli,
        _config_=str(path),
        _config_loader_=staticmethod(_loader),
        __annotations__={"region": str},
    )
    assert _go("app", root, ["go"]) == 3
    assert EVENTS == ["setup", "report 3"]


def test_only_a_parse_exit_ends_the_process_with_exit_parse(tmp_path):
    root, argv, _ = _broken(tmp_path, "malformed")
    with pytest.raises(SystemExit):
        duho.run(root, argv + ["go"], exit="parse")
    root, argv, _ = _broken(tmp_path, "loader")
    assert duho.run(root, argv + ["go"], exit="parse") == 3


def test_a_parser_built_by_hand_reports_during_the_parse(tmp_path, capsys):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({})[:1], encoding="utf-8")
    root = _root(_config_=str(path), _report_error_=None)
    with pytest.raises(SystemExit) as caught:
        root._parser_().parse_args(["go"])
    assert caught.value.code == 2
    assert capsys.readouterr().err.startswith("prog: error: ")
    assert EVENTS == []
