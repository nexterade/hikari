# ▸_ HIKARI ./GIT

A safety-first Git and GitHub console for Termux and Linux: one dashboard, 13 menus, and clear reports before and
after anything changes. Written in Python (3.10+) with the standard library only.

![HIKARI ./GIT dashboard](docs/screenshots/dashboard.svg)

*Screenshots are rendered from real CLI output on a demo project (`python tools/screenshots.py`).*

## Contents

[Features](#features) · [Install](#install) · [Quick start](#quick-start) · [13 menus](#13-menus) ·
[GitHub About](#github-about) · [Commands](#commands) · [GUI and APK](#gui-and-apk) · [Safety](#safety) ·
[Troubleshooting](#troubleshooting) · [Development](#development)

## Features

- **Guided Git:** status, scan, pull, push, sync, release, repository setup and recovery from one screen.
- **Detailed reports:** a push plan and push report (commits, files, range, duration), recent commits and per-file line counts.
- **Local mode:** inspect a plain folder before Git exists.
- **Readable terminal:** consistent colors, aligned columns and progress animation while Git or GitHub is working.
- **GitHub extras:** About editor, Releases and tags, Actions runs and workflows.
- **Utilities:** tree printer, Ghost Grep with reports, file hasher, backups, folder sync, rclone and HIKARI ./SSH.

## Install

```bash
# Termux
pkg install python git gh

# from the project folder
pip install .
gh auth login          # only needed for GitHub features
```

## Quick start

```bash
hikari                 # dashboard for the current folder
hikari ~/project       # or for another folder
hikari status          # one-off report
hikari status --json   # machine-readable
```

| Status report | Push plan and report |
|---|---|
| ![Status report](docs/screenshots/status.svg) | ![Push report](docs/screenshots/push.svg) |

## 13 menus

| # | Menu | What it does |
|---|------|--------------|
| 1 | STATUS | Project health, recent commits, changed files, recent actions |
| 2 | SCAN | File inventory and change summary |
| 3 | PULL | Fast-forward to the remote |
| 4 | PUSH | Publish commits, or commit and push explicitly |
| 5 | SYNC | Guided reconciliation, or FORCE SYNC (high risk) |
| 6 | RELEASE | Create releases and manage tags and GitHub Releases |
| 7 | REPOSITORY | Initialize Git, create or connect GitHub, edit About |
| 8 | .GITIGNORE | View, validate or generate ignore rules |
| 9 | MANAGE | Undo/redo and history |
| 10 | GIT GUIDE | Git and GitHub concepts in plain language |
| 11 | TROUBLESHOOT | Read-only diagnosis |
| 12 | ACTIONS | Workflow runs, failed logs, re-run, cancel, artifacts |
| 13 | MISC | Local utilities |

![MISC utilities](docs/screenshots/misc.svg)

## GitHub About

`hikari about` (or **7 REPOSITORY → 3**) proposes the description and topics from the project's manifests, README
title, `Topics:` lines and source languages. You can toggle numbers, or type and paste your own names separated by
spaces, commas or `#`. A before/after report is shown, and nothing changes until you confirm.

## History report

HIKARI records what it does, with a before/after table, in a Markdown file and a JSON file per project. New actions are
merged into the existing files. Open **9 MANAGE → 3** or run `hikari history` to see the paths.

```bash
hikari history --dir /storage/emulated/0/Download/hikari   # keep reports where your file manager can see them
```

`HIKARI_REPORT_DIR` overrides the folder. Reports can contain file names, branch names and commit subjects, so check
them before sharing.

In **2 SCAN**, changed files are numbered by Added, Changed, Deleted and Untracked. Enter a number to see that file's
size, line counts and diff. Secret-like files never show their content.

## Automatic retry

Network calls are retried with a growing delay (2, 4, 8, 16 s; 5 attempts). Actions that must not happen twice are
checked on GitHub first, or repeated only when the request never left the device. Wrong credentials and rejected
pushes are reported at once. `HIKARI_RETRY=10 hikari` raises the limit; `HIKARI_RETRY=1` turns retrying off.

## Commands


| Group | Commands |
|---|---|
| Everyday | `status` `scan` `pull` `push` `sync` `force-sync` `diff` `conflict` |
| Releases | `release` `release-manager` `undo-redo` `action-status` |
| GitHub | `about` `pr` `issue` `actions` |
| Project | `init` `doctor` `watch` `history` `notes` `time` `repos` |
| Tooling | `gui` `plugins` `completion` |

```bash
hikari actions workflows
hikari actions run build.yml --ref main -f channel=beta
hikari release patch
```

| Variable | Effect |
|---|---|
| `HIKARI_HOME` | Data folder (default `~/.hikari`) |
| `HIKARI_OFFLINE=1` | The dashboard does not contact GitHub for release info |
| `HIKARI_NO_PLUGINS=1` | Do not load local plugins |
| `NO_COLOR=1` | Plain output without animation |

## GUI and APK

```bash
hikari gui             # open the printed address in your browser
```

The server listens on `127.0.0.1` only and uses a new token on each run. Custom buttons run shell commands that you
saved, so treat the tokenized address like a password. The Android wrapper is described in
[android/README.md](android/README.md).

## Safety

- Risky questions default to **No**.
- SYNC and PUSH warn about files that look like secrets before committing them.
- FORCE SYNC keeps a backup in `refs/hikari/backup/` and `git stash`.
- GitHub credentials stay with `gh`; HIKARI does not store them.
- Action history is kept outside your repository.

`--yes` skips confirmations, so use it only in scripts you understand. See [docs/SECURITY.md](docs/SECURITY.md).

## Troubleshooting

| Problem | Fix |
|---|---|
| `detected dubious ownership` | Accept the fix HIKARI offers, only for folders that are yours |
| GitHub features fail | Run `gh auth login`, then `hikari doctor` |
| Old version still shown | Run `pip install .` again from the new source |

## Development

```bash
pip install pytest
python -m pytest -q tests
python tools/preflight.py
python tools/screenshots.py    # refresh README images
```

Layout: one module per menu, and `core` never imports the UI. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

License: MIT.
