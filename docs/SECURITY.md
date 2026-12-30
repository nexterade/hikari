# Security

Fixes are made in the latest release.

Report vulnerabilities through a GitHub Security Advisory (the repository's Security tab), not a public issue.

Good to know:

- HIKARI does not store GitHub credentials; everything goes through `gh`.
- Secret-file detection only covers common patterns. Keep using `.gitignore`.
- FORCE SYNC keeps a backup in `refs/hikari/backup/` and `git stash`.
- The `safe.directory` fix makes Git trust that folder's config and hooks. Accept it only for folders you own.
- `hikari gui` listens on `127.0.0.1` only and needs a per-session token. Anyone holding the tokenized address can
  edit files and run commands as your user, so do not share it.
- The `# root` button in the GUI runs `su`. Grant root only when you need it.
- Ghost Grep reports mask lines from secret-like files; the terminal output does not.
