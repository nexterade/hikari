"""[8] .GITIGNORE: view, validate, generate or replace ignore rules (never silently)."""
from __future__ import annotations

from pathlib import Path

from ..core.gitignore import recommended_gitignore
from ..tracking import error, success, warning
from ..ui import ask_choice, confirm, section
from .base import Operation


def offer_project_gitignore(root: Path, project_name: str) -> None:
    """Offer a project-aware .gitignore only when the project has none."""
    path = root / ".gitignore"
    if path.exists():
        success("Project .gitignore detected; keeping the existing file.")
        return

    content = recommended_gitignore(root)
    print()
    print('No .gitignore detected.')
    print()
    print(f'Generate "{project_name}" recommended .gitignore?')
    print()
    print("  [1] Yes")
    print("  [2] Show preview")
    print("  [0] Skip")
    choice = input("  ❯ ").strip()

    if choice == "1":
        path.write_text(content, encoding="utf-8")
        success(f'Generated "{project_name}" recommended .gitignore.')
    elif choice == "2":
        section(".gitignore preview")
        print(content, end="")
        if confirm("Create this .gitignore?"):
            path.write_text(content, encoding="utf-8")
            success(f'Generated "{project_name}" recommended .gitignore.')
        else:
            warning(".gitignore generation skipped. No changes were made.")
    else:
        warning(".gitignore generation skipped.")


def gitignore_menu(root: Path, project_name: str) -> None:
    """Manage the target project's .gitignore without overwriting it silently."""
    path = root / ".gitignore"
    if path.exists():
        print("  ✓ Existing .gitignore detected.")
        print()
        print("  [1] View")
        print("  [2] Scan / validate")
        print("  [3] Replace with recommended")
        print("  [0] Back")
        choice = ask_choice()
        if choice == "1":
            section(".gitignore")
            try:
                print(path.read_text(encoding="utf-8"), end="")
            except (OSError, UnicodeError) as exc:
                error(f"Unable to read .gitignore: {exc}")
        elif choice == "2":
            try:
                text = path.read_text(encoding="utf-8")
                lines = [line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
                success(f".gitignore readable — {len(lines)} active rule(s).")
            except (OSError, UnicodeError) as exc:
                error(f"Invalid .gitignore encoding or unreadable file: {exc}")
        elif choice == "3":
            content = recommended_gitignore(root)
            section("Recommended .gitignore preview")
            print(content, end="")
            if confirm("Replace the existing .gitignore? This will overwrite project rules."):
                path.write_text(content, encoding="utf-8")
                success(f'Replaced "{project_name}" .gitignore with the recommended template.')
            else:
                warning("Replacement cancelled. Existing .gitignore was preserved.")
        return

    print("  No .gitignore detected.")
    print()
    print(f'  Generate "{project_name}" recommended .gitignore?')
    print()
    print("  [1] Yes")
    print("  [2] Show preview")
    print("  [0] Skip")
    choice = ask_choice()
    content = recommended_gitignore(root)
    if choice == "1":
        path.write_text(content, encoding="utf-8")
        success(f'Generated "{project_name}" recommended .gitignore.')
    elif choice == "2":
        section(".gitignore preview")
        print(content, end="")
        if confirm("Create this .gitignore?"):
            path.write_text(content, encoding="utf-8")
            success(f'Generated "{project_name}" recommended .gitignore.')
        else:
            warning(".gitignore generation skipped. No changes were made.")
    else:
        warning(".gitignore generation skipped.")


def run(repo):
    section(".gitignore")
    gitignore_menu(repo.root, repo.name)
    return repo


OPERATION = Operation("8", ".GITIGNORE", "Manage ignore rules", ".GITIGNORE", run,
                      silent_summary=".gitignore reviewed; no file change reported")
