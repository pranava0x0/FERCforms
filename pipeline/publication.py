"""Publication inventory gate for the public site.

Every processed ``report.json`` on disk is not automatically approved for
publication: discovery runs, crawler experiments and old local checkouts leave
untracked records under ``data/processed/`` that a glob would otherwise bake into
``docs/data``. The approved inventory is the set of report files in the Git index
(committed or explicitly staged with ``git add -f``). Staging a reviewed record is
therefore the deliberate approval step; nothing else can publish it.

Public stages (build, patterns, evidence, llms.txt, case preparation, large-load timeline) load reports
through :func:`publishable_reports`. Untracked records stop the stage unless the
caller explicitly asks to exclude them, and an approved record that fails schema
validation, or was rewritten since it was staged, always stops it.
"""
from __future__ import annotations

import argparse
import logging
import subprocess
from pathlib import Path

from pipeline import config
from pipeline.models import AuditReport

logger = logging.getLogger(__name__)

REPORT_NAME = "report.json"


def add_publication_args(parser: argparse.ArgumentParser) -> None:
    """Add the shared ``--exclude-untracked`` flag to a public stage's CLI."""
    parser.add_argument(
        "--exclude-untracked", action="store_true",
        help="publish without processed records missing from the Git index (default: stop)",
    )


class PublicationInventoryError(RuntimeError):
    """Raised when on-disk records do not match the approved publication inventory."""


def tracked_report_paths(processed_dir: Path) -> set[Path]:
    """Return resolved ``report.json`` paths under ``processed_dir`` present in its Git index."""
    repo_root = processed_dir.resolve()
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "ls-files", "-z", "--full-name", "--", str(processed_dir.resolve())],
            check=True,
            capture_output=True,
            timeout=60,
        )
        top = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--show-toplevel"],
            check=True, capture_output=True, text=True, timeout=30,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise PublicationInventoryError(
            f"cannot read the Git index for {processed_dir}; publication needs a Git checkout ({exc})"
        ) from exc
    paths: set[Path] = set()
    for raw in result.stdout.split(b"\0"):
        if not raw:
            continue
        rel = Path(raw.decode("utf-8"))
        if rel.name == REPORT_NAME:
            paths.add((Path(top) / rel).resolve())
    return paths


def modified_report_paths(processed_dir: Path) -> set[Path]:
    """Resolved tracked ``report.json`` paths whose working-tree content differs from the index."""
    try:
        top = subprocess.run(
            ["git", "-C", str(processed_dir.resolve()), "rev-parse", "--show-toplevel"],
            check=True, capture_output=True, text=True, timeout=30,
        ).stdout.strip()
        result = subprocess.run(
            ["git", "-C", top, "ls-files", "-m", "-z", "--full-name", "--", str(processed_dir.resolve())],
            check=True, capture_output=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PublicationInventoryError(f"cannot compare {processed_dir} with the Git index ({exc})") from exc
    return {
        (Path(top) / raw.decode("utf-8")).resolve()
        for raw in result.stdout.split(b"\0")
        if raw and Path(raw.decode("utf-8")).name == REPORT_NAME
    }


def publishable_reports(
    processed_dir: Path = config.PROCESSED_DIR,
    *,
    exclude_untracked: bool = False,
) -> list[AuditReport]:
    """Load only approved (Git-indexed) reports, refusing unapproved on-disk records.

    ``exclude_untracked`` proceeds without the unapproved records (each is logged by
    id); otherwise their presence raises :class:`PublicationInventoryError`.
    """
    tracked = tracked_report_paths(processed_dir)
    on_disk = sorted(processed_dir.glob(f"*/{REPORT_NAME}"))
    # Approval is of reviewed content, not just a path: an approved record rewritten
    # since it was staged (a rerun, a parser change) always stops publication.
    # A tracked record deleted or moved without staging the removal must not silently
    # shrink the published corpus; removal needs the same deliberate approval.
    present = {p.resolve() for p in on_disk}
    root = processed_dir.resolve()
    missing = sorted(p.parent.name for p in tracked if p.parent.parent == root and p not in present)
    if missing:
        raise PublicationInventoryError(
            f"{len(missing)} approved record(s) are missing from disk: {', '.join(missing[:20])}. "
            "Restore them, or stage the removal with `git rm` to approve it."
        )
    changed = modified_report_paths(processed_dir)
    modified = sorted(p.parent.name for p in on_disk if p.resolve() in changed)
    if modified:
        raise PublicationInventoryError(
            f"{len(modified)} approved record(s) changed since approval: {', '.join(modified[:20])}. "
            "Review the diff and `git add -f` to approve, or restore the approved version."
        )
    untracked = [p for p in on_disk if p.resolve() not in tracked]
    if untracked:
        ids = [p.parent.name for p in untracked]
        if not exclude_untracked:
            shown = ", ".join(ids[:20]) + (f" … (+{len(ids) - 20} more)" if len(ids) > 20 else "")
            raise PublicationInventoryError(
                f"{len(ids)} processed record(s) are not in the approved inventory (Git index): {shown}. "
                "Review and `git add -f` approved records, move unapproved ones out of data/processed, "
                "or rerun with --exclude-untracked."
            )
        for rid in ids:
            logger.warning("excluded unapproved record from publication: %s", rid)
    reports: list[AuditReport] = []
    for path in on_disk:
        if path.resolve() not in tracked:
            continue
        try:
            reports.append(AuditReport.model_validate_json(path.read_text(encoding="utf-8")))
        except ValueError as exc:
            raise PublicationInventoryError(f"approved record failed schema validation: {path.parent.name}: {exc}") from exc
    return reports
