"""Build a GitHub About proposal (description and topics) from the project's own files.

Everything comes from the project: manifests, README and docs, and source file types.
There is no fixed topic vocabulary, no fallback sentence, no network and no AI.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .fsutil import iter_project_files
from .toml_lite import load_project

MAX_TOPICS = 20
MAX_TOPIC_LENGTH = 50
MAX_DESCRIPTION = 350

_LANGUAGES = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript", ".ts": "typescript", ".tsx": "typescript",
    ".sh": "shell", ".kt": "kotlin", ".java": "java", ".go": "go", ".rs": "rust", ".lua": "lua",
    ".php": "php", ".rb": "ruby", ".c": "c", ".cpp": "cpp", ".dart": "dart", ".swift": "swift",
}
# Words that describe no project in particular (English plus the Indonesian used in older docs).
_STOPWORDS = frozenset("""
a about after all also an and any are as at be before but by can do does each for from has have how if in
into is it its just more most need needs new no not of off on one only or other out over same see set so such
than that the their them then there these they this to up use used uses using via was when where which while
will with without you your run runs install usage example examples license file files folder folders project
projects version versions feature features tool tools app apps code docs documentation readme changelog
build built make makes default command commands option options support supports first local data default
ada adalah agar akan aman apa atau bagi baru bisa buat bukan dalam dan dapat dari dengan di diam
hanya harus ini itu jadi jalankan jangan juga kalau kamu ke kembali lagi lain lalu lama lihat maupun
mereka oleh pada pakai per saat saja sama sebagai sebelum selalu semua sendiri seperti setiap sudah supaya
tanpa tapi telah tetap tidak untuk yaitu yang satu dua lebih baik agar tampilan alur konsol pindah
""".split())


@dataclass(frozen=True)
class Topic:
    name: str
    reason: str
    selected: bool  # pre-checked in the checklist


def normalize_topic(value: str) -> str:
    """GitHub topic rules: lowercase letters, digits and hyphens, at most 50 characters."""
    slug = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return slug[:MAX_TOPIC_LENGTH].strip("-")


def _read(path: Path) -> str:
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 512_000:
            return ""
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


def _docs(root: Path) -> tuple[str, list[str]]:
    readme = next((text for name in ("README.md", "README.rst", "README.txt") if (text := _read(root / name))), "")
    folder = root / "docs"
    others = [_read(p) for p in sorted(folder.glob("*.md"))[:20]] if folder.is_dir() else []
    return readme, [text for text in others if text]


def _manifests(root: Path) -> tuple[str, list[str], str]:
    """(description, keywords, manifest name) from pyproject.toml, package.json or composer.json."""
    try:
        project = load_project(root / "pyproject.toml")
    except (OSError, UnicodeError, ValueError):
        project = {}
    sources = [("pyproject.toml", project)]
    for name in ("package.json", "composer.json"):
        try:
            data = json.loads(_read(root / name) or "{}")
        except ValueError:
            data = {}
        sources.append((name, data if isinstance(data, dict) else {}))
    description, source, keywords = "", "", []
    for name, data in sources:
        if not description and str(data.get("description") or "").strip():
            description, source = str(data["description"]), name
        words = data.get("keywords")
        if isinstance(words, list):
            keywords += [str(word) for word in words]
    return description, keywords, source


def _plain(markdown: str) -> str:
    """Prose only: no code blocks, images, HTML, URLs or emphasis marks."""
    text = re.sub(r"(?ms)^(```|~~~).*?^\1[^\n]*$", " ", markdown)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)|<[^>]+>", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", " ", text)
    return re.sub(r"[`*]|(?<!\w)_|_(?!\w)", "", text)


def _first_paragraph(markdown: str) -> str:
    for block in re.split(r"\n\s*\n", _plain(markdown)):
        lines = [line.strip().lstrip("> ") for line in block.strip().splitlines()]
        lines = [line for line in lines if line and not line.startswith(("#", "|", "-", "=", "+"))]
        text = re.sub(r"\s+", " ", " ".join(lines)).strip()
        if len(text) >= 20:
            return text
    return ""


def shorten(text: str, limit: int = MAX_DESCRIPTION) -> str:
    """One line within ``limit``, cut at a sentence or word boundary."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    head = text[:limit]
    end = max(head.rfind(". "), head.rfind("! "), head.rfind("? "))
    if end >= limit // 3:
        return head[: end + 1]
    return head[: limit - 3].rsplit(" ", 1)[0].rstrip(" ,;:") + "..."


def _words(text: str) -> list[str]:
    found = re.findall(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", text.lower())
    return [word for word in found if len(word) >= 3 and word not in _STOPWORDS]


def propose_description(root: Path) -> tuple[str, str]:
    """(description, where it came from); both empty when the project documents nothing."""
    root = Path(root)
    text, _keywords, source = _manifests(root)
    if text:
        return shorten(text), source
    readme, others = _docs(root)
    for name, markdown in [("README", readme), *(("docs", doc) for doc in others)]:
        paragraph = _first_paragraph(markdown)
        if paragraph:
            return shorten(paragraph), name
    return "", ""


def _languages(root: Path) -> list[str]:
    counts: Counter = Counter()
    for path in iter_project_files(root):
        language = _LANGUAGES.get(path.suffix.lower())
        if language:
            counts[language] += 1
    total = sum(counts.values())
    return [language for language, count in counts.most_common() if count * 10 >= total]


def propose_topics(root: Path) -> list[Topic]:
    """Ranked topics with the reason for each; strong evidence is pre-selected."""
    root = Path(root)
    description, keywords, _source = _manifests(root)
    readme, others = _docs(root)
    docs = [readme, *others]
    found: dict[str, Topic] = {}

    def add(value: str, reason: str, selected: bool) -> None:
        name = normalize_topic(value)
        if len(name) >= 2 and name not in found and len(found) < MAX_TOPICS + 10:
            found[name] = Topic(name, reason, selected)

    for keyword in keywords:
        add(keyword, "manifest keyword", True)
    for markdown in docs:
        for line in re.findall(r"(?im)^\s*(?:\*\*)?(?:topics|keywords|tags)(?:\*\*)?\s*:\s*(.+)$", markdown):
            for item in re.split(r"[,;|]", _plain(line)):
                add(item, "listed in docs", True)
    for language in _languages(root):
        add(language, "source files", True)
    if (root / ".github" / "workflows").is_dir():
        add("github-actions", "has workflows", True)
    if (root / "Dockerfile").is_file():
        add("docker", "has Dockerfile", True)
    if any((root / rel).is_file() for rel in ("AndroidManifest.xml", "android/AndroidManifest.xml",
                                              "app/src/main/AndroidManifest.xml",
                                              "android/app/src/main/AndroidManifest.xml")):
        add("android", "has Android app", True)

    headings = "\n".join(line for markdown in docs for line in _plain(markdown).splitlines() if line.startswith("#"))
    title = next((line for line in _plain(readme).splitlines() if line.startswith("# ")), "")
    intro = _first_paragraph(readme)
    tagline = " ".join((description or intro, title))
    body = Counter(_words(" ".join(_plain(markdown) for markdown in docs)))
    weights = Counter({word: min(count, 10) for word, count in body.items() if count >= 3})
    for word in _words(headings):
        weights[word] += 2
    in_tagline = list(dict.fromkeys(_words(tagline)))
    for word in sorted(in_tagline, key=lambda w: -weights[w]):
        add(word, "project summary", True)
    for word in _words(intro):
        add(word, "README intro", False)
    for word, weight in weights.most_common():
        if weight >= 4 and word not in in_tagline:
            add(word, f"frequent in docs ({body[word]}x)", False)

    topics, chosen = [], 0
    for topic in found.values():
        keep = topic.selected and chosen < MAX_TOPICS
        chosen += keep
        topics.append(Topic(topic.name, topic.reason, keep))
    return topics[: MAX_TOPICS + 10]
