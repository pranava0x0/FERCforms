"""Write corpus counts and the list of audits not held into the static pages.

README.md, docs/about.md and docs/about.html state how much the library holds. Those
numbers were typed by hand and went stale. Text between `<!-- count:NAME -->` and
`<!-- /count -->` is generated from docs/data/meta.json; edit the words around it.

Run after `python -m pipeline.build`:  python -m pipeline.static_counts
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

from pipeline import config

PAGES = [config.ROOT / "README.md", config.DOCS_DIR / "about.md", config.DOCS_DIR / "about.html"]
_MARK = re.compile(r"<!-- count:([a-z_]+) -->.*?<!-- /count -->", re.S)


def _missing_markdown(rows: list[dict[str, Any]]) -> str:
    lines = ["", "", "| Audit | Docket | Issued | FERC's counts | Where counted |", "| --- | --- | --- | --- | --- |"]
    for r in rows:
        source = r["source"]
        page = f", PDF p. {source['pdf_page']}" if source["pdf_page"] else ""
        name = f"[{r['company']}]({r['elibrary_url']})" if r["elibrary_url"] else r["company"]
        lines.append(f"| {name} | {r['docket']} | {r['issued_date']} | {_counts(r)} | [{source['title']}{page}]({source['url']}) |")
    return "\n".join(lines) + "\n\n"


def _missing_html(rows: list[dict[str, Any]]) -> str:
    lines = ["", "    <ul class=\"not-held\">"]
    for r in rows:
        source = r["source"]
        page = f", PDF p. {source['pdf_page']}" if source["pdf_page"] else ""
        name = html.escape(r["company"])
        if r["elibrary_url"]:
            name = f"<a href=\"{html.escape(r['elibrary_url'])}\" rel=\"noopener\">{name}</a>"
        lines.append(
            f"      <li><strong>{name}</strong>, {r['docket']}, issued {r['issued_date']}: {_counts(r)}. "
            f"<a href=\"{html.escape(source['url'])}\" rel=\"noopener\">{html.escape(source['title'])}{page}</a></li>")
    return "\n".join(lines) + "\n    </ul>\n    "


def _counts(row: dict[str, Any]) -> str:
    if row["findings"] is None:
        return "not stated in a yearly report yet" if row["source"]["title"] == "FERC eLibrary" else "FERC's yearly report does not state its counts"
    return f"{row['findings']} findings, {row['recommendations']} recommendations"


def values(meta: dict[str, Any], as_html: bool) -> dict[str, str]:
    counts = meta["by_collection"]
    rows = meta["ferc_audits_not_held"]
    return {
        **{key: str(n) for key, n in counts.items()},
        "records": str(sum(counts.values())),
        "jurisdictions": str(len(meta["jurisdictions_covered"])),
        "listing_captured_at": str(meta["listing_captured_at"]),
        "partly_captured": str(meta["ferc_audits_partly_captured"]),
        "not_held": str(len(rows)),
        "not_held_list": _missing_html(rows) if as_html else _missing_markdown(rows),
    }


def render(text: str, vals: dict[str, str]) -> str:
    """Fill every marker. An unknown name raises KeyError rather than leaving old text."""
    return _MARK.sub(lambda m: f"<!-- count:{m.group(1)} -->{vals[m.group(1)]}<!-- /count -->", text)


def rendered_pages() -> dict[Path, str]:
    meta = json.loads((config.SITE_DATA_DIR / "meta.json").read_text(encoding="utf-8"))
    return {p: render(p.read_text(encoding="utf-8"), values(meta, p.suffix == ".html")) for p in PAGES}


def main() -> None:
    for path, text in rendered_pages().items():
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
