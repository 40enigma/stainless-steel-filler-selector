"""Build the MME-429(L) Part A8 submission ZIP: G4_StainlessSteelFillerSelector.zip.

Structure per MME-429_OEL.pdf Section A8:
    G4_StainlessSteelFillerSelector.zip
    ├── 1_GitHub_Files/   (full clean copy of repository)
    ├── 2_URL.txt         (from docs/2_URL.txt)
    ├── 3_Report/         (report_draft.pdf and report_draft.docx)
    └── 4_User_Manual/    (user_manual_draft.pdf)

Usage:
    python3 docs/build_submission_zip.py
"""

from __future__ import annotations

import zipfile
from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parent
ROOT = DOCS_DIR.parent
OUT_ZIP = ROOT / "G4_StainlessSteelFillerSelector.zip"

EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", "_site", ".ipynb_checkpoints"}
EXCLUDE_SUFFIXES = {".zip", ".pyc"}


def should_include_repo_file(rel: Path) -> bool:
    if any(part in EXCLUDE_DIRS for part in rel.parts):
        return False
    if rel.suffix.lower() in EXCLUDE_SUFFIXES:
        return False
    return True


def main() -> None:
    required = [
        DOCS_DIR / "2_URL.txt",
        DOCS_DIR / "report_draft.pdf",
        DOCS_DIR / "report_draft.docx",
        DOCS_DIR / "user_manual_draft.pdf",
    ]
    missing = [str(p.relative_to(ROOT)) for p in required if not p.exists()]
    if missing:
        raise FileNotFoundError(f"Missing required submission artifacts (run docs/export_docs.py first): {missing}")

    if OUT_ZIP.exists():
        OUT_ZIP.unlink()

    repo_count = 0
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(ROOT.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT)
            if not should_include_repo_file(rel):
                continue
            zf.write(path, arcname=f"1_GitHub_Files/{rel.as_posix()}")
            repo_count += 1

        zf.write(DOCS_DIR / "2_URL.txt", arcname="2_URL.txt")
        zf.write(DOCS_DIR / "report_draft.pdf", arcname="3_Report/G4_Report.pdf")
        zf.write(DOCS_DIR / "report_draft.docx", arcname="3_Report/G4_Report.docx")
        zf.write(DOCS_DIR / "user_manual_draft.pdf", arcname="4_User_Manual/G4_User_Manual.pdf")

    print(f"Built {OUT_ZIP.name} ({OUT_ZIP.stat().st_size // 1024} KB) — {repo_count} repo files + 2_URL.txt + 3_Report/ + 4_User_Manual/")


if __name__ == "__main__":
    main()
