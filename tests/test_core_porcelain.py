import pytest

from hikari.core.porcelain import change_icon, parse_porcelain


@pytest.mark.parametrize("code,icon", [(" M", "✎"), ("M ", "✎"), ("A ", "＋"), (" D", "✖"), ("??", "✦"),
                                       ("R ", "➜"), ("UU", "⚠"), ("AA", "⚠")])
def test_change_icon(code, icon):
    assert change_icon(code) == icon


def test_scan_shows_icons_not_status_letters(repo):
    (repo.root / "README.md").write_text("x\n", encoding="utf-8")
    (repo.root / "new.txt").write_text("n\n", encoding="utf-8")
    out = repo.scan_text()
    assert "✎ README.md" in out and "✦ new.txt" in out
    assert " M README.md" not in out and "?? new.txt" not in out
    assert "Untracked     1" in out
