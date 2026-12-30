# Architecture

```
src/hikari/
  core/        logic without UI: repo.py (GitRepo), local.py, release.py, about.py, report.py (push/status
               facts), progress.py (hook for slow calls), commit_message.py, history.py, versioning.py ...
  ui/          theme.py (palette), paint.py (say/ask), messages.py (status lines, spinner), term.py,
               header.py, dashboard.py, prompts.py
  menus/       base.py (Operation) plus one module or package per menu; __init__.py registers the 13 menus
  gui/         loopback server, API and file manager; web/ is the front end (the Android app wraps it)
  cli/         grammar.py (argparse), handlers.py (one function per subcommand), statusjson.py
  commands/    small subcommands (notes, time, diff, repos, github, doctor ...)
  trust.py     detects "dubious ownership" and offers the safe.directory fix
  tracking.py  success/warning/error that also record the outcome of a dashboard action
  wizard.py    dashboard loop and run_operation
  snapshot.py  read-only summary for the dashboard
```

## Import direction

`core` ← `ui` ← `tracking` ← `menus` ← `wizard`/`cli`. `core` must not import `ui`, `menus`, `tracking`, `cli` or
`wizard` (enforced by `tests/test_structure.py`).

## Output conventions

- Menus print with `say` and read with `ask` from `ui/paint.py`, so colors stay consistent. Raw content such as
  logs, diffs, file previews and JSON uses plain `print`.
- Slow Git and GitHub calls animate automatically through `core/progress.py`. Wrap other slow work in
  `ui.spinner`; nested spinners are silent.

## Adding a menu

1. Create a module in `menus/` with `run(project) -> project` and `OPERATION = Operation(key, label, desc, tracked, run, ...)`.
2. Register it in `menus/__init__.py`. The dashboard, gating and history tracking follow.
3. Add tests in `tests/`.

## Action outcomes

Each dashboard action ends as `SUCCESS`, `FAILED`, `CANCELLED` or `BLOCKED`. Only the label and status detail are
stored in `$HIKARI_HOME/action-status/<hash>.json` (last 30 entries), never inside the target repository.
