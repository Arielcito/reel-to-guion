#!/usr/bin/env python3
"""Parse a content-plan CSV (exported from Google Sheets) into structured rows.

The plan has one idea per row. We only care about rows that carry a reference
reel URL in the "Referencia" column, because those are the ones we transcribe
and turn into a guion. Rows without a reference are reported separately so they
are never silently dropped.

Usage:
  uv run parse_plan.py "Ideas Bernardo Reto.csv"            # prints JSON
  uv run parse_plan.py plan.csv --out rows.json
  uv run parse_plan.py plan.csv --reference-col Referencia  # override column name

Output JSON shape:
  {
    "with_reference": [
      {"orden": "1", "idea": "...", "formato": "POV", "referencia": "https://...",
       "lugar": "", "material": "", "referentes": ""}
    ],
    "skipped": [{"orden": "3", "idea": "..."}]   # rows with no reference reel
  }
"""
import argparse
import csv
import json
import re
import sys

URL_RE = re.compile(r"https?://\S+")

# Header name -> output field. Matched case-insensitively, accent-insensitively,
# against the detected header row so small spelling/spacing changes still map.
COLUMN_ALIASES = {
    "idea": ["idea central de contenido", "idea central", "idea"],
    "formato": ["formato"],
    "referencia": ["referencia"],
    "lugar": ["ubicacion", "lugar"],
    "material": ["notas", "material"],
    "referentes": ["referentes", "referente"],
    "orden": ["#", "orden", "n"],
}


def norm(s):
    s = (s or "").strip().lower()
    for a, b in zip("áéíóúü", "aeiouu"):
        s = s.replace(a, b)
    return s


def find_header(rows):
    """Locate the header row by looking for the 'Idea Central' column."""
    for i, row in enumerate(rows):
        cells = [norm(c) for c in row]
        if any("idea central" in c or c == "idea" for c in cells):
            return i, row
    sys.exit("ERROR: could not find a header row containing 'Idea Central'.")


def build_index(header, reference_col):
    idx = {}
    norm_header = [norm(c) for c in header]
    for field, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if norm(alias) in norm_header:
                idx[field] = norm_header.index(norm(alias))
                break
    if reference_col:
        nc = norm(reference_col)
        if nc in norm_header:
            idx["referencia"] = norm_header.index(nc)
        else:
            sys.exit(f"ERROR: reference column '{reference_col}' not found in header.")
    if "referencia" not in idx:
        sys.exit("ERROR: could not find a 'Referencia' column (use --reference-col).")
    if "idea" not in idx:
        sys.exit("ERROR: could not find an 'Idea' column.")
    return idx


def cell(row, idx, field):
    pos = idx.get(field)
    if pos is None or pos >= len(row):
        return ""
    return (row[pos] or "").strip()


def first_url(text):
    m = URL_RE.search(text or "")
    return m.group(0).rstrip(" ,;") if m else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path")
    ap.add_argument("--out")
    ap.add_argument("--reference-col", default=None)
    args = ap.parse_args()

    with open(args.csv_path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))

    header_i, header = find_header(rows)
    idx = build_index(header, args.reference_col)

    with_reference, skipped = [], []
    for row in rows[header_i + 1 :]:
        if not any((c or "").strip() for c in row):
            continue
        idea = cell(row, idx, "idea")
        ref = first_url(cell(row, idx, "referencia"))
        orden = cell(row, idx, "orden")
        if not idea and not ref:
            continue
        if ref:
            with_reference.append(
                {
                    "orden": orden,
                    "idea": idea,
                    "formato": cell(row, idx, "formato"),
                    "referencia": ref,
                    "lugar": cell(row, idx, "lugar"),
                    "material": cell(row, idx, "material"),
                    "referentes": cell(row, idx, "referentes"),
                }
            )
        else:
            skipped.append({"orden": orden, "idea": idea})

    result = {"with_reference": with_reference, "skipped": skipped}
    out = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(out)
        print(
            f"Parsed {len(with_reference)} rows with a reference reel, "
            f"{len(skipped)} skipped (no reel). Wrote {args.out}"
        )
    else:
        print(out)


if __name__ == "__main__":
    main()
