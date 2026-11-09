#!/usr/bin/env python3
"""Audit mapped context owners and links in documentation navigation, read-only."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

LINK = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
LINK_START = re.compile(r"!?\[[^\]\n]*\]\(\s*")
REFERENCE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*(<[^>]+>|\S+)")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
CODE_PATH = re.compile(r"`([^`]+)`")
COLLECTIONS = (
    "guides",
    "migration",
    "platforms",
    "verification",
    "maintainers",
    "tech-requests",
)


def destinations(source: str):
    fence = None
    for number, line in enumerate(source.splitlines(), 1):
        marker = FENCE.match(line)
        if marker:
            value = marker[1]
            if fence is None:
                fence = value
            elif value[0] == fence[0] and len(value) >= len(fence):
                fence = None
            continue
        if fence is not None or line.startswith("    "):
            continue
        # Inline code examples are prose examples, not navigation.
        line = re.sub(r"(`+).*?\1", "", line)
        reference = REFERENCE.match(line)
        matches = [reference[1]] if reference else []
        matches.extend(inline_destinations(line))
        for target in matches:
            yield number, target.strip("<>")


def inline_destinations(line: str):
    for match in LINK_START.finditer(line):
        start = match.end()
        if line[start : start + 1] == "<":
            end = line.find(">", start + 1)
            if end >= 0:
                yield line[start + 1 : end]
            continue
        depth = 0
        end = start
        while end < len(line):
            character = line[end]
            if character == "\\" and end + 1 < len(line):
                end += 2
                continue
            if character == "(":
                depth += 1
            elif character == ")":
                if depth == 0:
                    break
                depth -= 1
            elif character.isspace():
                break
            end += 1
        if end < len(line):
            yield re.sub(r"\\([()])", r"\1", line[start:end])


def audit(root: Path) -> list[str]:
    errors: list[str] = []
    context_map = root / "CONTEXT-MAP.md"
    if not context_map.is_file():
        return ["CONTEXT-MAP.md: missing context map"]
    navigation = {root / "README.md", context_map}
    text = context_map.read_text(encoding="utf-8")
    table = text.split("## Contexts", 1)
    if len(table) < 2:
        return ["CONTEXT-MAP.md: missing Contexts section"]
    rows = table[1].split("\n## ", 1)[0].splitlines()
    count = 0
    for line in rows:
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 5 or not cells[0].startswith("**"):
            continue
        count += 1
        paths = CODE_PATH.findall(cells[1])
        if not paths:
            errors.append(f"CONTEXT-MAP.md: {cells[0]} has no context path")
        for name in paths:
            directory = root if name == "/" else root / name
            readme = directory / "README.md"
            navigation.add(readme)
            if not readme.is_file():
                errors.append(
                    f"{readme.relative_to(root)}: missing mapped context README"
                )
        for label, cell in zip(("language", "architecture"), cells[2:4], strict=True):
            owners = LINK.findall(cell)
            if not owners:
                errors.append(
                    f"CONTEXT-MAP.md: {cells[0]} has no declared {label} owner"
                )
            for owner in owners:
                target = root / unquote(urlsplit(owner).path)
                if not target.is_file():
                    errors.append(f"CONTEXT-MAP.md: missing {label} owner {owner}")
    if not count:
        errors.append("CONTEXT-MAP.md: no context rows found")

    navigation.add(root / "docs/documentation.md")
    navigation.update(root.glob("docs/**/README.md"))
    navigation.update(root.glob("wappa/**/README.md"))
    for name in ("", *COLLECTIONS):
        directory = root / "docs" / name
        if not directory.is_dir():
            continue
        index = directory / "README.md"
        documents = sorted(directory.glob("*.md"))
        navigation.update(documents)
        if not index.is_file():
            errors.append(f"{index.relative_to(root)}: missing collection index")
            continue
        linked = {
            (index.parent / unquote(urlsplit(target).path)).resolve()
            for _, target in destinations(index.read_text(encoding="utf-8"))
            if urlsplit(target).path and not urlsplit(target).scheme
        }
        for doc in documents:
            if doc != index and doc.resolve() not in linked:
                errors.append(
                    f"{doc.relative_to(root)}: not linked from {index.relative_to(root)}"
                )
    # New collections need an explicit place in the documentation ontology.
    docs_root = root / "docs"
    if docs_root.is_dir():
        known = {*COLLECTIONS, "adr", "backlog", "design-sessions"}
        for directory in sorted(docs_root.iterdir()):
            if directory.is_dir() and directory.name not in known:
                errors.append(
                    f"{directory.relative_to(root)}: unrecognized documentation "
                    "collection; choose an existing home or update the ontology and audit"
                )
    for doc in sorted(navigation):
        if not doc.is_file():
            continue
        for number, destination in destinations(doc.read_text(encoding="utf-8")):
            url = urlsplit(destination)
            if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
                continue
            target = (doc.parent / unquote(url.path)).resolve()
            if not target.exists():
                errors.append(
                    f"{doc.relative_to(root)}:{number}: broken link {destination}"
                )
    return sorted(set(errors))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    args = parser.parse_args()
    errors = audit(args.root.resolve())
    if errors:
        print("\n".join(errors))
        return 1
    print("Documentation audit passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
