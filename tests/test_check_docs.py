"""The documentation audit follows the context map and checks navigation."""

import importlib.util
from pathlib import Path

import pytest

pytestmark = pytest.mark.documentation

spec = importlib.util.spec_from_file_location(
    "audit_docs", Path(__file__).resolve().parents[1] / "scripts/check-docs.py"
)
assert spec and spec.loader
audit_docs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_docs)


def write(root: Path, name: str, content: str = "") -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def fixture(root: Path) -> None:
    write(root, "README.md", "[Guide](docs/guides/start.md)\n")
    write(root, "docs/README.md", "[Guides](guides/README.md)\n")
    write(root, "docs/guides/start.md", "# Start\n")
    write(root, "docs/guides/README.md", "[Start](start.md)\n")
    write(root, "CONTEXT.md")
    write(root, "docs/adr/decision.md")
    write(root, "wappa/connection/README.md")
    write(
        root,
        "CONTEXT-MAP.md",
        "## Contexts\n| Context | Path | CONTEXT.md | ARCHITECTURE.md | Responsibility |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| **Connections** | `wappa/connection/` | root [CONTEXT.md](./CONTEXT.md) | "
        "[ADR](./docs/adr/decision.md) | Wiring |\n",
    )


def test_inherited_owners_and_adr_need_no_local_triad(tmp_path: Path) -> None:
    fixture(tmp_path)
    assert audit_docs.audit(tmp_path) == []


def test_missing_readme_and_declared_owners_are_reported(tmp_path: Path) -> None:
    fixture(tmp_path)
    (tmp_path / "wappa/connection/README.md").unlink()
    (tmp_path / "CONTEXT.md").unlink()
    (tmp_path / "docs/adr/decision.md").unlink()
    errors = "\n".join(audit_docs.audit(tmp_path))
    assert "missing mapped context README" in errors
    assert "missing language owner" in errors
    assert "missing architecture owner" in errors


def test_navigation_links_are_checked_but_fenced_examples_are_ignored(
    tmp_path: Path,
) -> None:
    fixture(tmp_path)
    write(
        tmp_path,
        "docs/guides/start.md",
        "[Moved](old.md)\n```md\n[Example](old.md)\n```\n",
    )
    errors = audit_docs.audit(tmp_path)
    assert errors == ["docs/guides/start.md:1: broken link old.md"]


def test_reference_links_are_checked_and_inline_code_is_ignored(tmp_path: Path) -> None:
    fixture(tmp_path)
    write(
        tmp_path,
        "docs/guides/start.md",
        "[Guide][ref]\n[ref]: missing.md\n`[sample](example.md)`\n",
    )
    assert audit_docs.audit(tmp_path) == [
        "docs/guides/start.md:2: broken link missing.md"
    ]


def test_missing_collection_index_is_reported(tmp_path: Path) -> None:
    fixture(tmp_path)
    write(tmp_path, "docs/maintainers/publishing.md")
    assert "docs/maintainers/README.md: missing collection index" in audit_docs.audit(
        tmp_path
    )


def test_new_document_must_be_linked_from_its_collection_index(tmp_path: Path) -> None:
    fixture(tmp_path)
    write(tmp_path, "docs/guides/new.md", "[Index](README.md)\n")
    assert audit_docs.audit(tmp_path) == [
        "docs/guides/new.md: not linked from docs/guides/README.md"
    ]
    write(tmp_path, "docs/guides/README.md", "[Start](start.md)\n[New](new.md)\n")
    assert audit_docs.audit(tmp_path) == []


def test_new_root_document_and_unknown_collection_are_reported(tmp_path: Path) -> None:
    fixture(tmp_path)
    write(tmp_path, "docs/session-summary.md")
    write(tmp_path, "docs/personal-notes/README.md")
    errors = "\n".join(audit_docs.audit(tmp_path))
    assert "docs/session-summary.md: not linked from docs/README.md" in errors
    assert "docs/personal-notes: unrecognized documentation collection" in errors


def test_adapter_readme_links_are_checked_outside_the_context_map(
    tmp_path: Path,
) -> None:
    fixture(tmp_path)
    write(tmp_path, "wappa/messaging/platform/README.md", "[Old](old.md)\n")
    assert audit_docs.audit(tmp_path) == [
        "wappa/messaging/platform/README.md:1: broken link old.md"
    ]
