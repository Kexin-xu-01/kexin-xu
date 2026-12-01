#!/usr/bin/env python3
"""CV (PDF, DOCX, ODT, text) -> plain text, the first step of turning a CV into content/*.yml.

Owner: A.  Step 1 here works. Step 2 (turning the text into YAML) is deliberately not
automatic: your agent drafts the YAML, you check every line against the CV, and only then is
it content. See .agents/skills/cv-to-site/ for the whole procedure.

    python scripts/ingest_cv.py path/to/cv.pdf
    python scripts/ingest_cv.py path/to/cv.docx
    python scripts/ingest_cv.py path/to/cv.pdf --tables
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def shown(path: Path) -> str:
    """Path as written in output: relative to the project when possible."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)

OUT = ROOT / "data" / "cv-text.txt"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--tables", action="store_true", help="also dump detected tables")
    parser.add_argument("--keep-pdf", action="store_true", help="copy the PDF into data/")
    args = parser.parse_args()

    if not args.out.is_absolute():
        args.out = ROOT / args.out

    if not args.pdf.exists():
        print(f"no such file: {args.pdf}", file=sys.stderr)
        return 1

    suffix = args.pdf.suffix.lower()
    if suffix == ".pdf":
        chunks = extract_pdf(args.pdf, args.tables)
    elif suffix in {".docx", ".doc", ".odt", ".rtf"}:
        chunks = extract_with_pandoc(args.pdf)
    elif suffix in {".txt", ".md"}:
        chunks = [args.pdf.read_text(encoding="utf-8", errors="replace")]
    else:
        print(f"unsupported file type {suffix!r}: use PDF, DOCX, ODT, TXT or MD", file=sys.stderr)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(chunks), encoding="utf-8")
    print(f"wrote {shown(args.out)} ({args.out.stat().st_size} bytes)")

    if args.keep_pdf:
        target = args.out.parent / args.pdf.name
        shutil.copy2(args.pdf, target)
        print(f"copied the CV to {shown(target)} (data/ is not on git)")

    print("\nnext: read data/cv-text.txt, then follow .agents/skills/cv-to-site/SKILL.md")
    print("Check every date and title against the CV before it becomes content.")
    return 0


def extract_pdf(path: Path, with_tables: bool) -> list[str]:
    import pdfplumber

    chunks: list[str] = []
    with pdfplumber.open(path) as pdf:
        print(f"{len(pdf.pages)} pages")
        for number, page in enumerate(pdf.pages, start=1):
            chunks.append(f"\n--- page {number} ---\n{page.extract_text() or ''}")
            if with_tables:
                for index, table in enumerate(page.extract_tables(), start=1):
                    chunks.append(f"\n--- page {number} table {index} ---")
                    for row in table:
                        chunks.append(" | ".join("" if cell is None else str(cell) for cell in row))
    return chunks


def extract_with_pandoc(path: Path) -> list[str]:
    """Word and OpenDocument files: pandoc reads them better than any Python library."""
    result = subprocess.run(
        ["pandoc", str(path), "-t", "plain", "--wrap=none"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise SystemExit(f"pandoc failed on {path.name}: {result.stderr.strip()}")
    print("converted with pandoc")
    return [result.stdout]


if __name__ == "__main__":
    raise SystemExit(main())
