"""Errors a command raises to end with a message and an exit status."""

from __future__ import annotations

import typing as _ty

__all__ = [
    "CommandError",
    "ConfigDependencyError",
    "ConfigError",
    "UnsupportedFormatError",
    "UsageError",
]


class CommandError(Exception):
    """A command failed; ``duho.main``/``duho.app`` print ``message`` and return ``code``.

    ``str(exc)`` is the message. Under ``DUHO_TRACEBACK`` the exception propagates.
    Over MCP it becomes an error result whose text is the message.
    """

    def __init__(self, message: str = "", code: int = 1) -> None:
        super().__init__(message)
        self.message = message
        self.code = code

    def __str__(self) -> str:
        return self.message


class UsageError(CommandError):
    """The invocation was wrong, found out while running (status 2 by default)."""

    def __init__(self, message: str = "", code: int = 2) -> None:
        super().__init__(message, code)


class ConfigError(ValueError):
    """A configuration document could not be read or written.

    ``str(exc)`` is the message. It never holds a value of the document; it
    may name a key, a section, or a YAML alias or tag, cut to a bounded length.
    ``path``, ``lineno`` and ``colno`` locate the problem when known.

    ``kind`` says why duho refused the config file it was reading for a program:
    ``"read"`` (no backend for its name, or the backend's library is missing),
    ``"format"`` (not a valid document with a table at the top) or ``"validate"``
    (``_config_validate_`` refused it). It is ``None`` for any other error,
    one from a ``_config_loader_`` or from ``duho.config`` called directly included.
    """

    kind: _ty.Optional[str] = None

    def __init__(
        self,
        message: str = "",
        path: _ty.Optional[str] = None,
        lineno: _ty.Optional[int] = None,
        colno: _ty.Optional[int] = None,
        *,
        kind: _ty.Optional[str] = None,
    ) -> None:
        super().__init__(message)
        if kind is not None:
            self.kind = kind
        self.message = message
        self.path = path
        self.lineno = lineno
        self.colno = colno

    def __str__(self) -> str:
        return self.message


class UnsupportedFormatError(ConfigError):
    """No backend matches the format name or the file name."""


class ConfigDependencyError(ConfigError):
    """A backend needs a library that is not installed; ``extra`` names the pip extra."""

    def __init__(
        self,
        message: str = "",
        extra: _ty.Optional[str] = None,
        path: _ty.Optional[str] = None,
        *,
        kind: _ty.Optional[str] = None,
    ) -> None:
        super().__init__(message, path, kind=kind)
        self.extra = extra
