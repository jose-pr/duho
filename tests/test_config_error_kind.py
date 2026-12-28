"""``ConfigError.kind``: why duho refused a config file."""

import copy
import pickle

import pytest

import duho
from duho import Cli, Cmd
from duho.exceptions import (
    ConfigDependencyError,
    ConfigError,
    UnsupportedFormatError,
)
from duho.mcp import _TREE_CACHE, call_tool

SEEN: list = []


class Go(Cmd):
    _parsername_ = "go"

    def __call__(self):
        return 0


def _hook(message, code, error):
    SEEN.append(error)


@pytest.fixture(autouse=True)
def _clear():
    SEEN.clear()


def _root(tmp_path, name="c.json", text="{}", **extra):
    path = tmp_path / name
    path.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)
    body = {
        "_parsername_": "prog",
        "_subcommands_": [Go],
        "_config_": str(path),
        "_report_error_": staticmethod(_hook),
        "__module__": __name__,
        "__annotations__": {},
        **extra,
    }
    return type("Root", (Cli,), body)


def _refuse(args, config):
    raise ValueError("refused")


CASES = {
    "syntax": ({"text": "{"}, "format"),
    "not-utf-8": ({"text": b"\xff"}, "format"),
    "not-a-table": ({"text": "[1]"}, "format"),
    "no-backend": ({"name": "c.nope", "_config_backends_": ["json"]}, "read"),
    "strict": ({"text": '{"nope": 1}', "_config_validate_": "strict"}, "validate"),
    "function": ({"_config_validate_": staticmethod(_refuse)}, "validate"),
}


@pytest.mark.parametrize("entry", [duho.main, duho.app])
@pytest.mark.parametrize("case", CASES)
def test_the_kind_of_duhos_own_errors(case, entry, tmp_path):
    options, kind = CASES[case]
    root = _root(tmp_path, **options)
    with pytest.raises(SystemExit) as caught:
        entry(root, argv=["go"])
    assert caught.value.code == 2
    assert type(SEEN[0]) is ConfigError and SEEN[0].kind == kind


def test_a_missing_library_is_a_read_error(tmp_path, monkeypatch):
    from duho.config import JSONBackend

    def loads(self, text):
        raise ConfigDependencyError("no library", extra="yaml")

    monkeypatch.setattr(JSONBackend, "loads", loads)
    with pytest.raises(SystemExit):
        duho.main(_root(tmp_path), ["go"])
    assert SEEN[0].kind == "read"


@pytest.mark.parametrize("path", [None, "/somewhere"])
def test_a_loaders_own_error_has_no_kind(path, tmp_path):
    def loader(file):
        raise ConfigError("mine", path)

    root = _root(
        tmp_path,
        _config_loader_=staticmethod(loader),
        _errors_={ConfigError: 3},
    )
    with pytest.raises(SystemExit) as caught:
        duho.main(root, ["go"])
    assert caught.value.code == 3 and SEEN[0].kind is None


def test_a_tool_call_gets_the_kind(tmp_path):
    root = _root(tmp_path, text="{", _subcommands_=None, __call__=lambda self: 0)
    _TREE_CACHE.pop(root, None)
    try:
        assert call_tool(root, "prog", {}).get("isError") is True
    finally:
        _TREE_CACHE.pop(root, None)
    assert SEEN[0].kind == "format"


@pytest.mark.parametrize(
    "error",
    [
        ConfigError("m", "p", 1, 2),
        ConfigError("m", kind="format"),
        ConfigDependencyError("m", "yaml", "p", kind="read"),
        UnsupportedFormatError("m"),
    ],
)
@pytest.mark.parametrize(
    "clone", [copy.copy, copy.deepcopy, lambda e: pickle.loads(pickle.dumps(e))]
)
def test_the_error_survives_copying_and_pickling(error, clone):
    other = clone(error)
    assert type(other) is type(error) and str(other) == str(error) == "m"
    assert vars(other) == vars(error) and other.kind == error.kind
    assert other.args == ("m",)
