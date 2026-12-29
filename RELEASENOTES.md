# Release Notes

Detailed notes per release: the narrative, the performance story, and the
validation evidence behind each version. `CHANGELOG.md` stays terse and
user-facing; this file is the durable record.

---

## [Unreleased]

---

## [0.7.10] — 2026-12-29

A program can say why its config file was refused, and in its own log format.

- `ConfigError.kind` says whether a config file was refused on reading it, on its format or
  on validation. `duho.config_missing(parsed)` is the default `_config_` path that was
  looked for and not found.
- A config file or `_config_loader_` error is reported after logging is set up, so a
  `_report_error_` hook that logs writes in the program's format.
- `_env_prefix_own_fields_ = True` limits `_env_prefix_` to the fields declared in the same
  class body, for a mixin that must not name every field of its subclasses.
- `_completion_command_` prints its script when the config file is malformed. With it or
  `_mcp_command_`, a `ConfigArgs` root that sets `_config_field_ = None` works.
- A `BrokenPipeError` with no errno from the final flush of stdout ends with status 1 and
  no traceback.

### Upgrade notes

- The command is constructed before a config error is reported: a constructor with side
  effects now runs in that case too.

### Performance

No performance claim is made.

### Validation

- Test suite, no failures: Windows Python 3.9 (3594 passed, 49 skipped) and Linux (WSL) Python 3.14 (3617
  passed, 27 skipped).

---

## [0.7.9] — 2026-10-29

Tools that are not commands, served by the same MCP server.

- `duho.mcp.ToolProvider` is new: `serve(..., tools=)`, `serve_running_app(tools=)` and
  a root's `_mcp_tools_` take a factory for one. Its tools are listed after the command
  tools and called for names the command tree does not resolve; the factory gets a
  `notify(method, params=None)` for notifications such as
  `notifications/tools/list_changed`.

### Upgrade notes

- Nothing changes for an app that declares no provider: `initialize` still declares
  `"tools": {}`, and every answer is as in 0.7.8.

### Performance

No performance claim is made. `import duho` loads no new module; `duho.mcp` imports one
more private module.

### Validation

- Test suite, no failures: Windows Python 3.9 (3469 passed, 49 skipped) and 3.14 (3469
  passed, 40 skipped); Linux (WSL) Python 3.14 (3521 passed, 27 skipped).
- CI: all 17 jobs green at the change (run
  [40912740328](https://github.com/jose-pr/duho/actions/runs/40912740328)), and the same
  workflow ran at the release commit before tagging.
- The leak check exits 1 with exactly its three known hits.
- The suites of six projects that use duho give the same results against this tree and
  against their installed duho (one of them ends in 17 errors from its own environment
  either way). Four could not run here: one has no environment, and three have
  environments whose interpreter is no longer installed.

---

## [0.7.8] — 2026-10-21

Closed-stdout, config-error and traceback-switch edges of a program's boundary.

- `duho.config_source`, `duho.OutputArgs` and `_env_prefix_` are new.
- `_traceback_env_`, `duho.status_for`, `duho.fanout.current_label` and
  `duho.testing.Result.stdout_bytes` are new.
- Windows' closed pipe (`OSError(EINVAL)`) and a pipe that fails only at the final flush
  end like a `BrokenPipeError`: status 1, silent.
- A config loader's `CommandError` or `_errors_` match, and duho's own config file error,
  go through the root's `_report_error_`.

### Upgrade notes

- A root that maps `OSError` in `_errors_` no longer sees an `EPIPE`/`EINVAL` from a failed
  standard output write, and a program that catches `OSError` around `run` to detect a
  closed stdout can drop it.
- A root with a `_report_error_` now has it called for a malformed config file, with
  status 2 and a `ConfigError`, where it printed `<prog>: error: <message>` itself before.
- A `_config_loader_` that raises a `CommandError`, or an exception the root maps in
  `_errors_`, no longer propagates out of `main`/`app`: it is reported and its status
  returned.
- `duho.testing.invoke` standard output is no longer a `StringIO`: `sys.stdout.buffer`
  exists, and `getvalue()` does not.
- A silenced standard output's null stream is closed at exit, so warnings-on runs no
  longer report it as unclosed.

### Performance

No performance claim is made. `import duho` loads no new module.

### Validation

- Test suite, no failures: Windows Python 3.9 (3486 passed, 49 skipped); Linux (WSL)
  Python 3.14 (3509 passed, 27 skipped). The skip counts are those of 0.7.7. Windows
  Python 3.14 was not run on this machine; CI ran it.
- CI: all 17 jobs green at the change (run
  [39612534460](https://github.com/jose-pr/duho/actions/runs/39612534460)), and the same
  workflow ran at the release commit before tagging.
- The leak check exits 1 with exactly its three known hits.
- The suites of nineteen projects that use duho were run against this tree and against
  their installed duho (or duho 0.7.7's source). Every one gives the same results both
  ways; where a project's own environment fails tests, the same tests fail with either.

---

## [0.7.7] — 2026-10-20

A target's label stays its name in a failure, and a custom level's method is on every
logger.

- A `label` given to `run_targets` or `fan_out_command` is also the target's name in its
  failure lines (raised, non-int return, non-int exit code); a `label` that raises is named
  by its position, `'#<position>'`.
- A level's method (`logger.trace`) exists on `logging.Logger`, the current logger class
  and `logging.LoggerAdapter`, and the adapter's applies its `process()`.

### Upgrade notes

- A test that asserts a labelled target's raw repr in a failure line sees the label.
- An explicit `add_logging_level` call now also refuses, without `force=True`, a method
  of that name on `logging.Logger` or `logging.LoggerAdapter` that duho did not install.
  The `TRACE` duho installs at import keeps any such method and fills the other places.

### Performance

No performance claim is made. `import duho` loads no new module.

### Validation

- Test suite, no failures: Windows Python 3.9 (3329 passed, 49 skipped); Linux (WSL)
  Python 3.14 (3352 passed, 27 skipped). The skip counts are those of 0.7.6. Windows
  Python 3.14 was not run on this machine; CI ran it.
- CI: all 17 jobs green at the change (run
  [39296446472](https://github.com/jose-pr/duho/actions/runs/39296446472)), the adapter's
  caller attribution included on every Python from 3.9 to 3.14, and the same workflow
  ran at the release commit before tagging.
- The leak check exits 1 with exactly its three known hits.
- The suites of six projects that use duho were run against this tree. Each gives the same
  counts as against its installed duho; in one, 30 tests fail both ways, from work in
  progress in that project's tree.

---

## [0.7.6] — 2026-10-16

The hook owns the report, and a closed pipe is never one.

- A `BrokenPipeError` ends with status 1, silently, under `main`, `app` and `run`, with or
  without `DUHO_TRACEBACK`, ahead of `_errors_` and `_report_error_`.
- Under `DUHO_TRACEBACK` a root with a `_report_error_` gets no traceback from duho: the
  hook is called as without the variable and owns the report.
- A tool call calls the `_report_error_` hook for a `CommandError` or an `_errors_` match;
  what it writes to standard error or the log is the result's error text.

### Upgrade notes

- A hook that wants a traceback under `DUHO_TRACEBACK` prints it, for example when
  `duho.logging.traceback_enabled()` is true. A test that expects duho's traceback on
  standard error ahead of the hook's report sees only the report.
- A test that expects a `BrokenPipeError` traceback under `DUHO_TRACEBACK`, or a hook's
  report of a broken pipe through an `OSError` entry in `_errors_`, sees status 1 and
  nothing on standard error.
- A tool call's error text on a root with a hook is what the hook writes, where it was
  the bare message.
- `run` calls `main` and `app` directly: a test that patches `duho.main` does not reach
  it, so patch a command instead.

### Performance

No performance claim is made. `import duho` loads no new module.

### Validation

- Test suite, no failures: Windows Python 3.9 (3309 passed, 49 skipped); Linux (WSL)
  Python 3.14 (3332 passed, 27 skipped). The skip counts are those of 0.7.5. Windows
  Python 3.14 was not run on this machine; CI ran it.
- CI: all 17 jobs green at the change (run
  [38796067040](https://github.com/jose-pr/duho/actions/runs/38796067040)), and the same
  workflow ran at the release commit before tagging.
- The leak check exits 1 with exactly its three known hits.
- The suites of seven projects that use duho were run against this tree. Five pass with
  the same counts as against their installed duho. One had two errors, from the null
  stream a closed stdout was pointed at being left unclosed when a test put its own
  stdout back; that is fixed in this release, and its suite then passes. In one, three
  tests fail: each expects duho's traceback under `DUHO_TRACEBACK`, which is the first
  two upgrade notes above, measured.

---

## [0.7.5] — 2026-10-14

Two read-only names in `duho.runpath`, so a program's tests need no private one.

- `registration()` returns what `register` has set, and `step_wants_context` is the
  runner's own answer to whether a step's entrypoint takes the context.

A program can adopt `run(..., exit=False)` and `_report_error_` without giving up its
error boundary.

- `run(..., exit="parse")` lets `--help`, `--version` and a usage error raise
  `SystemExit` as `duho.main` does, for a program whose public `main` is documented to,
  and returns every other status; `exit=False` returns 0, 0 and 2 for them. `exit` may
  also be a function of the status and the caught exception that returns one of those.
- Under `DUHO_TRACEBACK` a root with a `_report_error_` gets the traceback on standard
  error and then its hook, and keeps its status, instead of a re-raise.
- A hook that takes four positional arguments also receives the dispatched command.
- A `CommandError` raised while a command is constructed during the parse is reported
  like one raised while it runs, with the same status; a tool call's error result for a
  `CommandError` carries the `exit code: N (meaning)` line the root's `_exit_codes_`
  declares.

### Upgrade notes

- A root with a `_report_error_` no longer re-raises under `DUHO_TRACEBACK`; a test that
  expects the exception to propagate with a hook set now sees the traceback on standard
  error, the hook's report and the status.
- A `_report_error_` declared with `*args` now receives the command as a fourth
  argument.
- A `CommandError` or an `_errors_` exception raised by a command's constructor ends the
  parse with its status and one line (or the hook) instead of a traceback.
- A tool call's error result gains an `exit code: N (meaning)` line only where the
  root's `_exit_codes_` declares the code; other results are byte-identical.
- `duho.running_mode()` is `"mcp"` in a command's constructor during a tool call.

### Performance

No performance claim is made. `import duho` loads no new module; `traceback` is
imported only when a traceback is printed for a hook.

### Validation

- Test suite, no failures: Windows Python 3.9 (3288 passed, 49 skipped) and
  3.14 (3304 passed, 34 skipped); Linux (WSL) Python 3.14 (3311 passed, 27
  skipped). The skip counts are those of 0.7.4.
- CI: all 17 jobs green at the change (run
  [38555745528](https://github.com/jose-pr/duho/actions/runs/38555745528)), and
  the same workflow ran at the release commit before tagging.
- `black --check` and `mkdocs build --strict` pass. The leak check exits 1 with
  exactly its three known hits.
- The suites of twelve projects that use duho were run against this tree. Eleven pass
  with the same counts as against duho 0.7.4. In one, one test fails: it asserts that
  under `DUHO_TRACEBACK` an error propagates from a root with a `_report_error_`, which
  is the first upgrade note above, measured.

---

## [0.7.4] — 2026-10-14

A tool whose entry point, error style or config file is its own can use more of duho.

- `duho.run(..., exit=False)` returns the status, so a program's own `main(argv) -> int`
  can call `run` and keep its console script and its tests. A `SystemExit` raised by
  argparse or by a command becomes its status; the default is unchanged.
- `_report_error_` on a root class replaces the default error line for an error `main`,
  `app` or `run` catch, so a program can report through its logger or in its own format
  and keep duho's status. An MCP tool call does not use it.
- A config file error is one line without usage, as a program whose every failure is one
  line expects; a value that fails to convert keeps argparse's usage form. The strict
  line is bounded and escaped. `ConfigArgs` with `_config_field_ = None` in the class
  body is documented as the option without duho's reading of the file.
- `discover_commands(sort=False)`, `duho.runtime.build_command_parser` and
  `duho.runpath.preserve_registration` replace three uses of private names.
- `--help` and `--version` now work when the config file is malformed, is not a table
  or is in a format no backend reads. The documentation already said so; the error
  was in fact raised before the command line was read. Every config file error is now
  held until a command would run.

### Upgrade notes

- A config file error no longer prints the usage lines before it. A test that
  expects `usage:` ahead of such an error, or more than one line on standard error,
  needs the new form: one line, `PROG: error: MESSAGE`, status 2. A value that fails
  to convert for one field is unchanged.
- A config file error is reported when a command would run, not before the command
  line is read. A tree served over MCP with a malformed file starts, and each tool
  call returns the error; it used to fail at start.
- The field `_config_field_` names (`config` with `ConfigArgs`) is no longer applied
  from the file and counts as an unknown key, so `"strict"` refuses it.
- The strict unknown-key line cuts a key at 120 characters and lists at most 20.
- `user_path` on Windows ignores a relative `APPDATA`.

### Performance

No performance claim is made. The CI regression gate passed on Python 3.9,
3.13 and 3.14 against the same baseline as 0.7.3. `import duho` loads no new module.

### Validation

- Test suite, no failures: Windows Python 3.9 (3190 passed, 49 skipped) and
  3.14 (3206 passed, 34 skipped); Linux (WSL) Python 3.14 (3213 passed, 27
  skipped). The skip counts are those of 0.7.3.
- CI: all 17 jobs green at the change (run
  [38449773864](https://github.com/jose-pr/duho/actions/runs/38449773864)), and
  the same workflow ran at the release commit before tagging.
- `black --check` and `mkdocs build --strict` pass. The leak check exits 1 with
  exactly its three known hits (one README line and two lines of
  `examples/dotagents.py`, whose subject is that directory).
- The suites of eleven projects that use duho were run against this tree. Ten pass
  with the same counts as against duho 0.7.3. In one, fourteen tests fail: each
  asserts the usage lines ahead of a config file error, which is the first
  upgrade note above, measured. That project asked for the one-line form; its
  tests take the new form together with this version as their floor.

---

## [0.7.3] — 2026-10-12

A tool can now be told about the keys in its config file that nothing reads.

- `_config_validate_` on a root class takes `"ignore"` (the default, unchanged),
  `"warn"`, `"strict"` or a function. Unknown keys are reported as dotted paths, a
  table inside a command's table as `command.key`, with the file's path and no values.
  `"strict"` is a usage error that leaves `--help` and `--version` working; a function
  validates the whole file: it is called once the command line is parsed, with the
  parsed instance, the loaded mapping and the unknown paths (a function of two
  arguments is called without the paths). Nothing runs when no
  config file was read, and `parse_globals` never runs it. A key counts as known exactly when duho would apply it, under
  `main`, `parse` and `app`, for class commands and module commands alike.

A tool with a default config file can now be run without it, and can tell where a
path came from.

- An empty path means no file. `config=""`, `--config ""` (and `--config=`), a
  variable of the `--config` field set to the empty string and a `_config_env_` variable
  set to the empty string all read nothing: not the file `_config_` names, not through a
  loader, and `_config_validate_` does not run. This changes one thing: an empty
  `_config_env_` variable used to be skipped, so `_config_` was read.
- A `_config_loader_` that takes two positional arguments is called as
  `loader(path, source)`, where `source` is `"argument"` (`config=`), `"field"`
  (`_config_field_`), `"env"` (`_config_env_`) or `"default"` (`_config_`, also for a
  tree served over MCP). A loader of one argument is called as before.
- `duho.config.user_path(app, *names)` is `<config dir>/<app>/<names...>` in the
  user's configuration directory (`APPDATA` on Windows, `XDG_CONFIG_HOME` elsewhere,
  with the usual fallbacks), looked up when the file is read and not when the class is
  defined.
- `duho.app_name(obj)` returns the name an application goes by, and `duho.running_mode()`
  says how a command was started: `"cli"`, or `"mcp"` for a tool call.

An MCP tool can now write bytes that are not text.

- In a tool call `sys.stdout` is a stream with a `buffer`. Output that is valid UTF-8 is
  held and returned as the tool's text, exactly as before. From the first bytes that are
  not valid UTF-8, everything held and everything later is written to the server's
  output target as the command writes it, and the result says how many bytes went to
  which descriptor (and which file, when it is known) at what offset. `sys.stdout.fileno()`
  is the target's descriptor when there is one, so a child process given `sys.stdout`
  writes to the same place.
- The target is chosen when the server starts: file descriptor 3 if it was started with
  that open (`myapp 3>out.bin`), or what the launch variable plus `_OUTPUT`
  (`TOOL_MCP_OUTPUT`) holds, a descriptor number or the name of a file or of a pipe that the server opens for
  appending. A descriptor counts only if it is open and was inherited, never one the
  program opened itself. A bad value stops the server with status 2 naming the variable.
  With no target, a call that writes output that is not text fails and says how to give
  the server one.
- A command can choose with `_mcp_output_` (a module-level name for a module command):
  `"auto"` is the above; `"stream"` sends all of its output, text too, to the target as it
  is written and fails the call before it runs when the server has no target; `"result"`
  returns everything in the result, bytes that are not text as one embedded resource
  (`duho://output/<tool name>`, base64), and never touches the target. Any other value is
  a `ValueError` naming the command.
Small fixes: `class App(ConfigArgs, LoggingArgs, Cli)` type-checks; an INI read error
states its line in the message; and the documentation now says what a `ConfigError`
message may hold (a key, a section, a YAML alias or tag, cut to 120 characters, never
a value) and that a tree served over MCP reads the file `_config_` names.

### Upgrade notes

- In an MCP tool call `sys.stdout` now has a `buffer`. A program that told a tool call
  by its absence no longer sees one: use `duho.running_mode() == "mcp"`. A check built
  on the old signal does not fail loudly, it stops applying, so make this change
  before taking this version.
- A `_config_env_` variable set to the empty string now means "no file". It used to
  be skipped, and the file `_config_` names was read.
- A command that wrote bytes through `sys.stdout.buffer` in a tool call raised
  `AttributeError`. It now succeeds when the bytes are valid UTF-8 (they are the
  tool's text) and otherwise needs an output target or `_mcp_output_ = "result"`.

### Performance

No performance claim is made. The CI regression gate passed on Python 3.9,
3.13 and 3.14 against the same baseline as 0.7.2. `import duho` loads no new module.

### Validation

- Test suite, no failures: Windows Python 3.9 (3076 passed, 49 skipped) and
  3.14 (3092 passed, 34 skipped); Linux (WSL) Python 3.14 (3099 passed, 27
  skipped). Five more tests skip on Windows than at 0.7.2 (an inherited descriptor
  and a FIFO need POSIX) and one more on Linux (a Windows named pipe); the 3.14
  Windows count also moved because the type-checking test now runs there.
- CI: all 17 jobs green at the change (run
  [38203732267](https://github.com/jose-pr/duho/actions/runs/38203732267)), and
  the same workflow ran at the release commit before tagging. The Windows legs
  run the named pipe test, the Ubuntu and macOS legs the descriptor and FIFO
  tests, and every leg from 3.10 up checks the embedded resource against the MCP
  SDK's client.
- `black --check` and `mkdocs build --strict` pass. The leak check exits 1 with
  exactly its three known hits (one README line and two lines of
  `examples/dotagents.py`, whose subject is that directory).
- The suites of ten projects that use duho were run against this tree. Seven pass
  with the same counts as against their installed duho. Two pin `duho<0.7` and
  stop at collection on `from duho import NS`, which 0.7.0 removed. One, not yet
  released, tells a tool call by `sys.stdout` having no `buffer`: its test of a
  refused tool call hangs against this tree, which is the first upgrade note
  above, measured.

---

## [0.7.2] — 2026-10-09

A config file may now be JSON, TOML, YAML or INI, chosen by its suffix, and a tool can
ask for the file with one mixin.

- `duho.config` holds the readers and writers as `ConfigBackend` classes with a
  registry; defining a subclass that sets `name` adds a format. `load`, `loads`, `dump`
  and `dumps` use it directly. It is deliberately basic: no includes, merging,
  interpolation or templating.
- `ConfigArgs` adds `--config`/`-c FILE` and layers the named file under the command
  line; `class App(ConfigArgs, LoggingArgs, Cli)`.
- `_config_backends_` limits or renames the formats a tool reads.

### Upgrade notes

- A `.yaml`, `.yml`, `.ini` or `.cfg` config path was read as TOML and is now read as
  its own format. A tool that kept TOML in a file with one of those names sets
  `_config_backends_` with a `TOMLBackend` instance given that suffix.
- A class with only `_config_env_` or `_config_field_` set now shows `--no-NAME` for its
  `bool` fields in `--help`, as a class with `_config_` already did.

### Performance

No performance claim is made. The CI regression gate passed on Python 3.9,
3.13 and 3.14 against the same baseline as 0.7.1. `import duho` loads neither
`duho.config` nor any parser library, which a test asserts.

### Validation

- Test suite, no failures: Windows Python 3.9 (2918 passed, 44 skipped) and
  3.14 (2932 passed, 30 skipped); Linux (WSL) Python 3.14 (2936 passed, 26
  skipped). The skip counts are those of 0.7.1.
- CI: all 17 jobs green at the change (run
  [37820916869](https://github.com/jose-pr/duho/actions/runs/37820916869)), and
  the same workflow ran at the release commit before tagging. Every leg
  installs PyYAML and tomli-w, and the floors job installs each at its lowest
  declared version.
- `black --check` and `mkdocs build --strict` pass. The leak check exits 1 with
  exactly its three known hits (one README line and two lines of
  `examples/dotagents.py`, whose subject is that directory).
- The suites of nine projects that use duho were run against this tree. Seven
  pass with the same counts as against their installed duho. The other two pin
  `duho<0.7` and stop at collection on `from duho import NS`, which 0.7.0
  removed; nothing in this release reaches them.

---

## [0.7.1] — 2026-10-07

One change, to the hook an application overrides to adjust its parser.

- `_initparser_(parser, **kwargs)` takes its build keywords by name, and
  `duho.InitParserKwargs`, a `TypedDict`, says what they are. An override is
  written once, `def _initparser_(cls, parser, **kwargs: Unpack[InitParserKwargs])`,
  forwards `**kwargs` to `super()`, and needs no change when duho passes a new
  keyword: that is a new key of the `TypedDict`, not a new parameter. A type
  checker follows the keywords through `super()`. The base method, where the
  keywords end up, raises `TypeError` for one the `TypedDict` does not list.

### Upgrade notes

- The build keywords were ordinary parameters and could be forwarded by
  position: `super()._initparser_(parser, is_subcommand, parent_dests)`. That
  now raises `TypeError`; forward them by name, or simply forward `**kwargs`.
  An override that forwards `*args, **kwargs` keeps working, because duho
  always passed them by name. This tightens a documented signature; the owner
  ruled it a patch.

### Performance

No performance claim is made. The CI regression gate passed on Python 3.9,
3.13 and 3.14 against the same baseline as 0.6.5.

### Validation

- Test suite, no failures: Windows Python 3.9 (2794 passed, 44 skipped) and
  3.14 (2808 passed, 30 skipped); Linux (WSL) Python 3.14 (2812 passed, 26
  skipped).
- CI: all 17 jobs green at the change (run
  [37622395290](https://github.com/jose-pr/duho/actions/runs/37622395290)), and
  the same workflow ran at the release commit before tagging. The typing test
  in it checks the override above with mypy on each CI interpreter.
- `black --check` and `mkdocs build --strict` pass. The leak check exits 1 with
  exactly its three known hits (one README line and two lines of
  `examples/dotagents.py`, whose subject is that directory).
- The suites of the projects that use duho were not re-run for this release.
  One of them overrides the hook, and it forwards `*args, **kwargs`.

### Publication state

Prepared and pushed to `main`; tagged `v0.7.1` with the owner's consent for
this release (2026-10-07).

---

## [0.7.0] — 2026-10-07

A minor release, because it breaks the documented API, in two ways and no
others.

- **`NS` is removed.** Field metadata is written as `Meta(...)`, or as a plain
  `dict` for a key `Meta` does not have. `NS` was an alias of
  `argparse.Namespace`: untyped, and a misspelled key was dropped. There were
  three ways to say the same thing; there are now two, one strict and one
  permissive.
- **`Meta(...)` takes keyword arguments only.** `Meta("-n", "--name")` used to
  set `help` and `env` without a word; it is now a `TypeError` that says where
  flags go.

`Choice`, `Const`, `Count`, `Append` and `Extend` return a `Meta`.

### Upgrade notes

The edit is mechanical, and a project that imports `NS` fails at import, not
quietly:

- `from duho import NS` raises `ImportError`. Replace `NS(` with `Meta(` and
  import `Meta`.
- An `argparse.Namespace` given directly as a field's metadata keeps working:
  it is read like a `dict`, the permissive form.
- A `TypeError` from `Meta` naming an unknown field means that key was being
  ignored before: delete it, or write that field's metadata as a `dict` if the
  key belongs to a custom argument.
- A positional `Meta(...)` call names its arguments; a flag goes in
  `flags=("-n", "--name")`.
- Only a `Meta`, or a subclass of it, is strict. A `dict` or any other object
  with attributes is permissive: the keys duho knows are used, and a key
  nothing claims is ignored with a warning.

### Performance

No performance claim is made. The CI regression gate passed on Python 3.9,
3.13 and 3.14 at the tree below against the same baseline as 0.6.5.

### Validation

- Test suite, no failures: Windows Python 3.9 (2786 passed, 44 skipped) and
  3.14 (2800 passed, 30 skipped); Linux (WSL) Python 3.14 (2804 passed, 26
  skipped).
- CI: all 17 jobs green (run
  [37616464145](https://github.com/jose-pr/duho/actions/runs/37616464145)).
- `black --check` and `mkdocs build --strict` pass. The leak check exits 1 with
  exactly its three known hits (one README line and two lines of
  `examples/dotagents.py`, whose subject is that directory).
- Nine projects that use duho had their own suites run against the tree one
  commit earlier (before the permissive form was widened to any object with
  attributes). Six are unchanged. Three import `NS` and fail at import, as
  intended, until they make the edit above.

### Publication state

Prepared and pushed to `main`; tagged `v0.7.0` with the owner's consent for
this release (2026-10-07). The CI test workflow ran at the release commit
before tagging.

---

## [0.6.5] — 2026-10-07

A large patch: the fixes and additions that came out of a whole-repository
review, with nothing removed from the documented API. `CHANGELOG.md` has the
full list; this is what is worth knowing before upgrading.

**Fixed.** Options written after a subcommand now always bind to the
subcommand; a root option's default redeclared by one command no longer leaks
to its siblings under `duho.app`; a malformed config file is a usage error and
not a traceback; the MCP server no longer reads a tool value as an argument
file, runs a tool below an optional positional, and rejects non-finite numbers
and malformed requests with the right error; helper modules
of a command directory are shared, not copied per command file; zsh and fish
completion scripts survive unusual flag names and help text.

**Added, all opt-in.** A command can raise `duho.CommandError` or return a
`duho.Result`, and `duho.run(App)` is a program entry that prints a command's
answer and exits with its status. Discovery takes several sources, an error
policy and providers. New field options (`enum_by`, `literal_value`), class
attributes (`_default_subcommand_`, `_allow_passthrough_`, `_config_env_`,
`_config_field_`, `_completion_command_`, `_base_loglevel_`, `_errors_`),
`duho.testing.invoke`, and MCP protocol revision 2025-11-25.

**Also.** Every public callable is fully annotated and its annotations resolve
at run time on Python 3.9; the six largest modules are packages of private
submodules with every import path kept; comments and private docstrings were
cut to what the code requires.

### Upgrade notes

- **One application name.** The usage line, the completion script, the
  `<NAME>_MCP` variable, MCP tool names and the default logger all use one
  name: `app(name=)`, else the root's own `_parsername_`, else its top-level
  package, else its kebab-case class name. A root in package `pkg` with no
  `_parsername_` is now `pkg`, and a command's `-v` raises the application's
  logger, not one named after the command. A test that asserts on a logger
  named after a command needs the application's name instead.
- **Config errors.** A malformed JSON or TOML config is a usage error (exit 2)
  under `main`, `parse` and `app`. An exception raised by an application's own
  `_config_loader_` still reaches the caller unchanged.
- **Helper modules of a command directory** are loaded once under a private
  name and are not in `sys.modules` under their bare name.
- **MCP.** A client that names no protocol revision, or an unknown one, is
  answered `2025-11-25`. In a connection on that revision a bad argument is a
  tool result with `isError: true`, not a `-32602` error.
- **Extras.** `duho[colorama]` requires `colorama>=0.4.6,<0.5`; `duho[config]`
  requires `tomli>=2.0,<3` below Python 3.11.
- The other deliberate behaviour changes are under "Changed" in
  `CHANGELOG.md`, each with what you will see.

### Performance

No performance claim is made for this release beyond the gate result below.

- The CI regression gate compares against `benchmarks/baseline.json`, which
  was regenerated during this cycle from one CI run
  ([37529677398](https://github.com/jose-pr/duho/actions/runs/37529677398)):
  the 3.9 entry had been off against its own calibration (an unchanged tree
  read 1.1x to 1.5x). The baseline now also holds `first_build.complex` and
  `e2e_delta`, so a first parser build and an end-to-end start are gated, not
  only `import duho`.
- The gate at the tree this release was cut from (run
  [37563938647](https://github.com/jose-pr/duho/actions/runs/37563938647),
  `ubuntu-latest`), every metric within its threshold (1.5x warm, 1.3x
  startup). Ratios are normalised by the calibration row of their group, so a
  faster or slower runner cancels out:

| Metric (ms) | 3.9: baseline, this run, ratio | 3.13: baseline, this run, ratio | 3.14: baseline, this run, ratio |
| --- | --- | --- | --- |
| calibration, in-process | 0.2373, 0.1657, 0.70x | 0.2333, 0.1856, 0.80x | 0.2115, 0.2083, 0.98x |
| calibration, subprocess | 10.6500, 8.8900, 0.83x | 13.2600, 12.3100, 0.93x | 13.5500, 13.4800, 0.99x |
| `build.complex` | 0.2709, 0.1836, **0.97x** | 0.2864, 0.2139, **0.94x** | 0.2427, 0.2391, **1.00x** |
| `build.enum` | 0.1555, 0.1087, **1.00x** | 0.1541, 0.1147, **0.94x** | 0.1636, 0.1629, **1.01x** |
| `build.list` | 0.1557, 0.1056, **0.97x** | 0.1534, 0.1156, **0.95x** | 0.1643, 0.1656, **1.02x** |
| `build.literal` | 0.1584, 0.1137, **1.03x** | 0.1548, 0.1154, **0.94x** | 0.1656, 0.1647, **1.01x** |
| `build.set` | 0.1561, 0.1085, **1.00x** | 0.1547, 0.1158, **0.94x** | 0.1663, 0.1647, **1.01x** |
| `build.simple` | 0.1767, 0.1195, **0.97x** | 0.1782, 0.1331, **0.94x** | 0.1785, 0.1802, **1.03x** |
| `build.tuple` | 0.1563, 0.1095, **1.00x** | 0.1537, 0.1147, **0.94x** | 0.1636, 0.1638, **1.02x** |
| `build.union` | 0.1555, 0.1110, **1.02x** | 0.1528, 0.1144, **0.94x** | 0.1639, 0.1629, **1.01x** |
| `first_build.complex` | 2.2184, 1.4481, **0.93x** | 1.2700, 1.0258, **1.02x** | 1.2275, 1.1713, **0.97x** |
| `parse.complex` | 0.0687, 0.0394, **0.82x** | 0.0634, 0.0540, **1.07x** | 0.0646, 0.0640, **1.01x** |
| `parse.simple` | 0.0389, 0.0193, **0.71x** | 0.0376, 0.0302, **1.01x** | 0.0384, 0.0384, **1.02x** |
| `tree.build.1` | 0.3682, 0.2487, **0.97x** | 0.3830, 0.2887, **0.95x** | 0.4066, 0.4013, **1.00x** |
| `tree.build.10` | 2.2547, 1.5519, **0.99x** | 2.3426, 1.7750, **0.95x** | 2.2851, 2.2765, **1.01x** |
| `tree.build.50` | 10.7761, 7.6372, **1.01x** | 11.0966, 8.4100, **0.95x** | 10.6552, 10.6471, **1.01x** |
| `tree.parse.1` | 0.0756, 0.0425, **0.81x** | 0.0747, 0.0646, **1.09x** | 0.0753, 0.0753, **1.02x** |
| `tree.parse.10` | 0.0757, 0.0434, **0.82x** | 0.0741, 0.0646, **1.10x** | 0.0753, 0.0747, **1.01x** |
| `tree.parse.50` | 0.0765, 0.0435, **0.81x** | 0.0751, 0.0654, **1.09x** | 0.0756, 0.0750, **1.01x** |
| `e2e_delta` | 41.69, 28.61, **0.82x** | 51.88, 48.72, **1.01x** | 63.11, 62.63, **1.00x** |
| `import_duho_delta` | 36.48, 27.41, **0.90x** | 46.87, 43.30, **1.00x** | 53.89, 54.02, **1.01x** |

- Caveats: one run per Python version on shared runners; the baseline and
  this run are different machines, which is what the calibration rows correct
  for; medians of the benchmark's own repeats. Local numbers on the
  development machine vary several-fold and are not quoted.
- Two changes touch measured paths. On Python 3.13 and later a class in a
  large file is read on its own instead of parsing the whole file, for the
  first few classes of a file only. A class's type hints are resolved from its
  public annotations only. Neither is claimed as a speed-up here: the gate
  rows above are the evidence that neither is a regression.

### Validation

- Test suite, no failures: Windows Python 3.9 (2784 passed, 44 skipped) and
  3.14 (2798 passed, 30 skipped); Linux (WSL) Python 3.14 (2802 passed, 26
  skipped). Warnings are errors in the test run.
- CI: all 17 jobs green at the tree this release was cut from (run
  37563938647 above): the test matrix on Python 3.9 to 3.14 across Linux,
  Windows and macOS, the dependency-floor job, coverage, formatting, the docs
  build and the three benchmark gates. The same workflow ran at the release
  commit before tagging.
- `black --check` and `mkdocs build --strict` pass.
- The leak check exits 1 with exactly its three known hits and no other: one
  README line that describes the `examples/dotagents.py` example, and two
  lines of that example, whose subject is that directory.
- Nine projects that use duho had their own suites run against this tree:
  eight are unchanged. One has a test that asserts a logger named after a
  command (see the first upgrade note).
- The release workflow itself changed in this cycle (it checks the tag against
  the built version, runs `twine check`, and dispatches the docs build) and
  runs for the first time with this tag.

### Publication state

Prepared and pushed to `main`; tagged `v0.6.5` with the owner's consent for
this release (2026-10-07).

---

## [0.6.4] — 2026-10-06

One bug, reported by a downstream project, fixed in both places it showed.

- An option value that is exactly `--` (`--flag=--`, `-f--`) now reaches the
  field on every supported Python. argparse dropped it on Python 3.9 through
  3.12.6 and on 3.13.0, so the field silently received an empty list. duho
  now keeps the value itself on every parser it builds, so a field's
  `type=` converter and `choices` see the real string.
- An MCP tool call may pass `"--"` as an option value. The server used to
  refuse it outright as a guard against the loss above. It is still refused
  as a positional value and for a field with only a short flag, where `--`
  really is the end-of-options marker.

The affected Python versions were read from CPython's own `Lib/argparse.py`
at each release tag, not inferred from the two versions tested locally.

### Validation

- Test suite green on Windows Python 3.9 and 3.14 and Linux (WSL) Python
  3.14. `black`, `mkdocs build --strict` and the leak check are clean. The CI
  test workflow, which covers Python 3.9 to 3.14, ran at the release commit
  before tagging.
- The new tests fail on Python 3.9 with the fix removed.
- Correction (2026-10-07): the leak check was not clean at this release. It
  reported the same four known hits (the docs badge label in `README.md`, one
  README line, and two lines of `examples/dotagents.py`) and exited 1.

No performance claim is made.

---

## [0.6.3] — 2026-10-03

Three small fixes, plus CI benchmark baselines and an MCP conformance test.

- A NUL in a `choices` value no longer breaks fish or PowerShell
  completion for the whole command; that candidate is dropped.
- A bad env/config value for a lookup-typed field (`type=MAP.__getitem__`)
  now says what is accepted (`one of: green, red`) instead of
  `expected __getitem__`.
- An MCP server no longer reports duho's own version as the app's.
- A command class built at runtime with `type(...)` no longer logs a
  warning per class; the warning stays for apps whose source is really missing.
- A dev-only test checks duho's MCP stdio server against the official
  `mcp` SDK client on Python 3.10+. Runtime dependencies are unchanged.

### Performance

**Target met.** `benchmarks/baseline.json` now carries CI-sourced
`3.9`, `3.13`, and `3.14` entries, all measured on the same `ubuntu-latest`
Benchmark job the regression gate itself runs on (GitHub Actions run
[37057601055](https://github.com/jose-pr/duho/actions/runs/37057601055), tag
`ci-bench-20261003025756`, 2026-10-02). The `3.13` benchmark job itself was
added to the matrix in the same run (previously only `3.9`/`3.14` were
benchmarked). A follow-up CI run
([37060019624](https://github.com/jose-pr/duho/actions/runs/37060019624),
2026-10-02) confirmed `check_baseline.py` passes against the new baseline on
all three versions — after several earlier follow-up runs tripped the 1.5x
warm-metric threshold on one version or another from ordinary `ubuntu-latest`
shared-runner timing variance (same code, no regression; a run's warm medians
were seen ranging roughly 0.8x-1.6x of another run's, both against the
unchanged baseline).

**The gate noise above is now fixed** (2026-10-03): `check_baseline.py` normalises each gated group against a
calibration reference from its own measurement domain before applying the
1.5x/1.3x thresholds — warm metrics (in-process) against a fixed,
duho-independent `argparse` build+parse; startup deltas (subprocess spawns)
against `python -c pass`'s own median. A uniformly slower or faster shared
runner moves a group's calibration ratio by the same factor it moves every
metric in that group, so the division cancels it; a regression confined to
duho's own code still trips the gate.

A single shared calibration ratio was tried first and rejected: it is NOT
the design above, and the difference is why there are two references, not
one. Measured directly on a real CI run
([37098728406](https://github.com/jose-pr/duho/actions/runs/37098728406)),
the in-process workload sped up 39% while the subprocess spawn only sped up
~13-17% on the SAME run — dividing the startup delta's own harmless 0.87x
raw ratio by the unrelated in-process ratio produced a false "1.39x
REGRESSION" on the `3.9` job. Domain-matching each group to its own
reference fixed it.

`baseline.json`'s `3.9`/`3.13`/`3.14` entries were regenerated with both
calibration references from one CI run
([37098319162](https://github.com/jose-pr/duho/actions/runs/37098319162),
tag `ci-bench40-20261003115759`) — `calibration_ms` and warm/startup medians
from that run's benchmark artifacts, `calibration_subprocess_ms` from the
same run's Regression gate step log. Three follow-up confirming runs of
unchanged code against the fixed, domain-matched gate all passed on every
benchmark job (`3.9`/`3.13`/`3.14`):
[37099383438](https://github.com/jose-pr/duho/actions/runs/37099383438),
[37099521291](https://github.com/jose-pr/duho/actions/runs/37099521291), and
[37099645764](https://github.com/jose-pr/duho/actions/runs/37099645764). All
throwaway `ci-*` tags used along the way were deleted after confirming.

---

## [0.6.2] — 2026-10-01

Three fixes and two small additions, all found while using 0.6 on Windows and
in downstream projects.

- **UTF-8 output by default.** On Windows, piped or captured output used the
  ANSI code page (`cp1252`). `--version` and an app's own `print()` crashed
  on non-ASCII text, and help and logs reached PowerShell garbled. `duho.main`
  and `duho.app` now switch non-UTF-8, non-terminal stdout/stderr to UTF-8
  first. They respect `PYTHONIOENCODING` and Python's UTF-8 mode, and an app
  can opt out with `_utf8_stdio_ = False` or `utf8_stdio=False`. duho's own
  writes (`--version`, its stderr messages) no longer crash even when an app
  opts out. For correct display of captured non-ASCII text in PowerShell, set
  `[Console]::OutputEncoding = [Text.UTF8Encoding]::new()`.
- **Kebab-case default names, as intended.** A command class with no
  `_parsername_` is now named `build-pyz` rather than `BuildPyz`, and a
  field's default flag is `--test-me` rather than `--testMe`. This is visible
  in usage, subcommand names and default logger names. Before release it was
  checked against twelve downstream projects: none of their own commands or
  flags changed, and one project's command override was restored by it.
- **`("--",)` flag shorthand** for a field's default long flag, and the
  public `duho.kebabcase` helper.

### Validation

- Test suite green on Windows Python 3.9 and 3.14 and Linux (WSL) Python
  3.14. `black`, `mkdocs build --strict` and the leak check are clean. The CI
  test workflow ran at the release commit before tagging.
- Encoding probes: piped output on Windows, and captured output in Windows
  PowerShell 5.1 and pwsh 7, no longer crash.
- Correction (2026-10-07): the leak check was not clean at this release. It
  reported the same four known hits (the docs badge label in `README.md`, one
  README line, and two lines of `examples/dotagents.py`) and exited 1.

---

## [0.6.1] — 2026-09-29

A single bug fix, reported by a downstream project the day after 0.6.0:
`--loglevel app:LEVEL` now reaches the dispatched command's own logger
(`app.<command>`), as 0.6.0 documented. It adds regression tests. The CI
test workflow ran at the release commit before tagging. No performance
claim is made.

---

## [0.6.0] — 2026-09-28

A large review pass across the whole library, plus launching an MCP server
from the CLI itself (a `<NAME>_MCP=stdio` environment variable, or an opt-in
subcommand). This is a minor release because the documented API broke; the
**[minor]** bullets in `CHANGELOG.md` list each break. Before release, twelve
downstream projects were run against it: none needed a code change beyond
their version pin, and the three regressions that run found were fixed.

### Validation evidence

- Test suite: Windows Python 3.9 and 3.14, and Linux (WSL) Python 3.14, all
  green; the CI test workflow is run at the release commit before tagging.
- `black --check`, `mkdocs build --strict` and the leak check are clean.
- Correction (2026-10-07): the leak check was not clean at this release. It
  reported the same four known hits (the docs badge label in `README.md`, one
  README line, and two lines of `examples/dotagents.py`) and exited 1.
- Downstream: twelve consumer projects' own test suites passed against the
  release tree, with results identical to 0.5.4 for every project except
  the regressions above, which are fixed.

### Performance

No new benchmark evidence for this release. The CI baseline regeneration
targeted below was **not** done for 0.6.0, so no performance claim is made.

### Performance evidence gap (0.3.0 – 0.5.4)

The releases between 0.3.0 and 0.5.4 (RunPath, MCP, agent help, formatters,
the lazy-import and AST-walk performance work, PowerShell completion, and
the current benchmark-harness rewrite) shipped without a
`RELEASENOTES.md` entry recording their perf evidence. Their `CHANGELOG.md`
entries quote local/development-machine numbers (e.g. the 0.4.0 lazy-import
and AST-walk "~75 ms to ~51 ms" import figures) that were never captured as a committed
CI benchmark run for that release. Those numbers are not reproducible from
`benchmarks/baseline.json` today and should not be cited as CI-verified —
treat them as informal, at-the-time observations only.

The benchmark harness itself changed materially in this pass (see
`CHANGELOG.md`): `bench_startup.py`'s end-to-end metrics now measure from a
real temporary file, the cold-build path no longer double-counts duho's own
source parse, and `benchmarks/baseline.json` was regenerated to match the
current CI matrix (`3.9`, `3.13`). None of the pre-existing 0.3.x–0.5.x
numbers are comparable to a run against the current harness.

**Performance target for the next release:** regenerate
`benchmarks/baseline.json`'s `3.9` and `3.13` entries from an actual CI
benchmark-job run (not a local machine) before the next release, so
`check_baseline.py` gates on evidence instead of a stale local number for
`3.13` and skips `3.9` entirely, as it does today. Keep parser construction
in the sub-millisecond range as features grow, and no regression on parsing.
Compare against the 0.1.1 CI baseline below only informally — a like-for-like
CI comparison requires the regenerated baseline above.

---

## [0.2.0] — 2026-07-16

A small API release adding subcommand aliases and a cleaner dispatch idiom.

### What changed

- **Dispatch hook renamed `__run__` → `__call__` (breaking).** An `Args`
  instance is now directly callable — `instance()` runs the command — and
  `duho.main()` dispatches to `instance.__call__()`. The migration is a
  one-line rename per command class. This aligns the run hook with a real
  Python protocol rather than a bespoke dunder; the `getattr(instance,
  "__call__", None)` check still makes a subcommands-only class with no
  `__call__` raise `NotImplementedError`, so the "did you implement it?"
  guard is unchanged.
- **Subcommand aliases via `_parseraliases_`.** A list of alternate names on a
  subcommand class registers argparse aliases (e.g. `create`/`c`), all
  dispatching to the same `__call__`. Absence of the attr is the prior
  behavior (no aliases). Applied only when the class is registered as a
  subparser (the top-level `ArgumentParser` has no `aliases`).
- **`__version__` fallback for `--version`.** When `_version_` is unset, a
  class-level `__version__` string now populates `--version`, so an app already
  carrying the conventional dunder gets the flag for free. `_version_` still
  wins when both are set and remains the only form accepting `duho.AUTO`.

### Migration

Rename `def __run__(self)` to `def __call__(self)` on every command class. No
other change is required; aliases and the `__version__` fallback are additive.

### Performance

No perf-relevant changes — dispatch and version resolution are one-time,
non-hot-path operations. The 0.1.1 CI baseline for parser construction stands.

### Validation

- Full suite green on Python 3.9 (123 passed, 2 skipped — the PEP-604 cases)
  and 3.14 (124 passed, 1 skipped), including new tests for alias dispatch, the
  canonical-name path, the no-alias default, the `__version__` fallback, and
  `_version_`-wins-over-`__version__`.
- Local `python -m build` is isolated and hangs on the dev machine; the no-
  isolation `hatchling.build` path plus `twine check` was used for the local
  sanity build, and CI's release workflow performs the authoritative isolated
  build before publish.
- **Publication state:** prepared and committed on `master`; the `v0.2.0` tag
  is pushed only with per-release user consent (which triggers the PyPI
  publish).

---

## [0.1.1] — 2026-07-14

A documentation and accuracy release. No functional changes to the library —
the API and behavior are identical to 0.1.0.

### What changed

- **Documentation site** published at <https://jose-pr.github.io/duho/>, built
  from `docs/` with MkDocs Material and a generated API reference. Six guides
  cover declaring arguments, types and conversion, running your app,
  configuration layers, logging, and shell completion.
- **Corrected performance figures.** 0.1.0's notes quoted a speedup measured on
  a development laptop. Re-measured on a fixed CI runner, the honest number for
  parser construction is **40–70× faster**, not the ~350× a noisy machine
  suggested. The methodology is now an A/B in one process on one runner
  (`benchmarks/compare_cache.py`) rather than a comparison against a historical
  local run.
- **README fixes** — the `LICENSE` link is absolute so it resolves on PyPI, and
  a documentation badge points at the new site.

### Performance (CI baseline)

Median ms per `duho.parser()` call, ubuntu-latest, uncached path vs 0.1.x:

| | uncached | 0.1.x | |
| --- | --- | --- | --- |
| 2-field parser (3.13) | 10.51 ms | **0.154 ms** | 68× |
| 7-field parser (3.13) | 10.98 ms | **0.252 ms** | 44× |
| 2-field parser (3.9) | 10.64 ms | **0.178 ms** | 60× |
| 7-field parser (3.9) | 10.90 ms | **0.265 ms** | 41× |

Argument parsing is unchanged: 0.013 ms (3.13) / 0.018 ms (3.9) for a simple
parser.

### Validation evidence

- CI matrix green: Python 3.9–3.13 on Linux, plus 3.9 and 3.13 on Windows and
  macOS.
- `mkdocs build --strict` passes (now checked on every CI run, not only at
  release time — a docs break should never surface midway through an
  irreversible release).
- Benchmarks recorded on ubuntu-latest for 3.9 and 3.13.

### Publication state

Published to PyPI via the release workflow's Trusted Publishing (OIDC) — the
first release to exercise the automated path end to end. 0.1.0 was uploaded
manually, since Trusted Publishing cannot be registered for a project that does
not yet exist on the index.

---

## [0.1.0] — 2026-07-14

First public release. See `CHANGELOG.md` for the full feature list.

### The performance story

The original prototype rebuilt every parser from scratch on each call: for each
class in the MRO it re-read the source file with `inspect.getsource()` and re-ran
`ast.parse()`, with no caching anywhere. Parser construction cost tens of
milliseconds and scaled with the size of the *module* the class lived in — not
with the size of the class.

0.1.0 replaces that with a cached, module-level AST index keyed by `__qualname__`,
plus per-class caching of the resolved argument declarations. Building a parser is
a dictionary lookup in the common case.

Measured in CI (ubuntu-latest), median ms per `duho.parser()` call, comparing the
uncached and cached paths **in the same process on the same runner**
(`benchmarks/compare_cache.py`):

| | uncached (prototype path) | 0.1.0 | |
| --- | --- | --- | --- |
| Build a 2-field parser (3.13) | 10.51 ms | **0.154 ms** | 68× |
| Build a 7-field parser (3.13) | 10.98 ms | **0.252 ms** | 44× |
| Build a 2-field parser (3.9) | 10.64 ms | **0.178 ms** | 60× |
| Build a 7-field parser (3.9) | 10.90 ms | **0.265 ms** | 41× |

**Parser construction is roughly 40–70× faster**, and now takes a fraction of a
millisecond. Argument *parsing* was never the bottleneck — argparse does that work
— and is unchanged, at 0.013 ms (3.13) / 0.018 ms (3.9) for a simple parser.

#### About these numbers

- They come from **CI on a fixed runner**, not a developer machine. Reproduce with
  `python benchmarks/run.py` (steady-state) or `python benchmarks/compare_cache.py`
  (the A/B above); both report min/median/max per call across repeated samples.
- The uncached cost is dominated by filesystem reads and `ast.parse()`, so it
  varies a lot with the host. On a loaded Windows laptop the same uncached path
  measures ~90 ms rather than ~11 ms — which is precisely why the figures quoted
  here are the CI ones, and why local timings shouldn't be used to claim a
  regression or a speedup.

### Validation evidence

Verified in CI (run on the release commit's tree, all green):

- **Tests**: the full matrix passes — Python 3.9, 3.10, 3.11, 3.12, and 3.13 on
  Linux, plus 3.9 and 3.13 on Windows and macOS.
- **Benchmarks**: recorded on ubuntu-latest for 3.9 and 3.13 (numbers above).

Verified locally:

- **Tests**: 119 passed, 1 skipped on Python 3.12; 118 passed, 2 skipped on
  Python 3.9. All skips are intentional — the PEP 604 union tests can't run on
  3.9, and the "no TOML backend" test is unreachable on 3.11+ where `tomllib` is
  stdlib.
- **Package build**: wheel and sdist build cleanly; `twine check` passes on both.
  The wheel ships `py.typed`; the sdist includes tests and examples and excludes
  development scratch.

Gated by the release workflow at tag time:

- `mkdocs build --strict` for the documentation site.

### Publication state

Prepared. The `v0.1.0` tag has **not** been pushed — pushing it triggers the
release workflow, which builds, creates the GitHub release, and publishes to PyPI.
Publishing is irreversible, so the tag is pushed only on explicit go-ahead.

PyPI publishing uses Trusted Publishing (OIDC) rather than a stored token, which
requires a one-time registration on PyPI for this project. Because that
registration can't be created for a project that doesn't exist yet, the very first
release is uploaded manually; subsequent releases go through the workflow.
