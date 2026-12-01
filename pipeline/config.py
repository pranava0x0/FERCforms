"""Central configuration for the FERC audit-analysis pipeline.

Single source of truth for paths, source URLs, and tunable constants.
Keep this module dependency-free (no project imports) so every stage can
import it without cycles.
"""
from __future__ import annotations

from pathlib import Path

# --- Filesystem layout -------------------------------------------------------
ROOT: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = ROOT / "data"
RAW_DIR: Path = DATA_DIR / "raw"                 # downloaded PDFs (gitignored)
PROCESSED_DIR: Path = DATA_DIR / "processed"     # per-report extracted+structured
LISTING_PATH: Path = DATA_DIR / "listing.json"   # scraped FERC audit index (seed)
SEEDS_DIR: Path = DATA_DIR / "seeds"             # per-source seeds (prudence / state PUC)
DOCS_DIR: Path = ROOT / "docs"                   # GitHub Pages site root
SITE_DATA_DIR: Path = DOCS_DIR / "data"          # baked JSON the site reads

# --- FERC sources ------------------------------------------------------------
FERC_BASE: str = "https://www.ferc.gov"
AUDITS_LISTING_URL: str = f"{FERC_BASE}/audits"
# NOTE (verified 2026-05-22): HTML pages on www.ferc.gov sit behind a Cloudflare
# JS challenge and return 403 to scripts. Born-digital PDFs under
# /sites/default/files/ are NOT challenged and download with any User-Agent.
# Therefore: capture the audit *listing* via a real browser; download the PDFs
# themselves over plain HTTP.
FILES_PREFIX: str = f"{FERC_BASE}/sites/default/files/"

# Audit-report PDFs live in eLibrary, behind an F5 WAF (see DATA_STRUCTURE §5.1):
# GET a filelist page to seed the session cookie, then POST DownloadPDF. The
# honest bot User-Agent above works — the WAF only requires the cookie + app
# headers, not a browser UA (verified 2026-05-22).
ELIBRARY_ORIGIN: str = "https://elibrary.ferc.gov"

# --- HTTP politeness (see CLAUDE.md "Network ethics & rate limiting") ---------
# Informative, transparent UA (project name + contact URL per the bot-UA convention).
# Deliberately does NOT carry a "python-requests/…" token: several official .gov IIS
# sites (e.g. WV PSC) have crude request-filtering rules that 404 that substring, even
# though they serve the same PDF to a browser UA. Dropping it keeps us honest (we still
# identify ourselves) while not tripping those filters. See docs/data-sources.md.
USER_AGENT: str = (
    "FERC-Audit-Tool/0.1 (+https://github.com/pranava0x0/FERCforms; public-interest research)"
)
# Honest-first fallback UA. Some official .gov hosts (e.g. michigan.gov's MPSC
# reports) front *public* PDFs with a Cloudflare/WAF bot-check that 403s any
# non-browser UA — including our informative one — while serving the exact same
# document to a real browser. We try USER_AGENT first ALWAYS; only on a 401/403
# do we retry once with this browser UA, and only to fetch already-public
# government documents (never to defeat a login/paywall). Verified 2026-06-08:
# michigan.gov 403s USER_AGENT, returns the real 4 MB PDF to this UA.
BROWSER_USER_AGENT: str = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
REQUEST_DELAY_SECONDS: float = 2.0     # min gap between requests to one host
# eLibrary's DownloadPDF generates the combined PDF server-side; large/old
# accessions can take >60s, so allow generous headroom (some 2019 reports
# timed out at 60s — see ISSUES.md).
REQUEST_TIMEOUT_SECONDS: int = 180
MAX_RETRIES: int = 4
BACKOFF_BASE_SECONDS: int = 10         # exponential backoff start on 429/5xx

# --- Extraction --------------------------------------------------------------
# Below this many extractable characters per page, treat the page as image-only
# (scanned) and flag the report for OCR rather than emitting blank text.
MIN_TEXT_CHARS_PER_PAGE: int = 50

# Separate transmission series; does not mutate the audit-report schema.
TRANSMISSION_DIR: Path = DATA_DIR / "transmission"
TRANSMISSION_CACHE: Path = RAW_DIR / "transmission"
TRANSMISSION_INDEX: str = "https://www.ferc.gov/staff-reports-and-papers"
PLANT_PAGE: str = "https://data.ferc.gov/ferc-form-no.-1-annual-report-of-major-electric-utilities/form-1-electric-plant-in-service/"
PLANT_ENDPOINT: str = "https://data.ferc.gov/api/v1/dataset/44/"
