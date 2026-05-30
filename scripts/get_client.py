#!/usr/bin/env python3
"""Resolve a client by name from the skill-local clients.json (gitignored).

The streamlined flow takes just a plan URL + a client name; this maps that name
to the client's CTA and context notes so the guion can be adapted and signed off
correctly without re-typing the CTA every time.

Usage:
  uv run get_client.py "Ejemplo Cliente"

Prints the matched client as JSON ({name, cta, notes, ...}). If there's no
confident match, exits with an error listing the available clients so the caller
can ask the user.

clients.json shape (copy clients.example.json to clients.json and fill it in):
  {"clients": [
    {"name": "Ejemplo Cliente", "aliases": ["ejemplo"],
     "cta": "Si te sirvió, seguime. Soy <Nombre>.",
     "notes": "Tono/audiencia del cliente (guía SOLO palabra y CTA)."}
  ]}
"""
import json
import sys
import unicodedata
from pathlib import Path


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return s.lower().strip()


def names(c):
    return [c.get("name", ""), *c.get("aliases", [])]


def main():
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        sys.exit("usage: get_client.py <client name>")
    query = norm(sys.argv[1])

    path = Path(__file__).resolve().parent.parent / "clients.json"
    if not path.exists():
        sys.exit(
            "ERROR: no clients.json found next to the skill. Copy "
            "clients.example.json to clients.json and add your clients (each with "
            "name, cta and optional notes)."
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    clients = data.get("clients", []) if isinstance(data, dict) else data
    if not clients:
        sys.exit("ERROR: clients.json has no clients.")

    exact = [c for c in clients if any(norm(n) == query for n in names(c))]
    if len(exact) == 1:
        print(json.dumps(exact[0], ensure_ascii=False))
        return

    partial = [
        c for c in clients
        if any(q and (query in norm(n) or norm(n) in query) for n in names(c) for q in [query])
    ]
    available = ", ".join(c.get("name", "?") for c in clients)
    if len(partial) == 1:
        print(json.dumps(partial[0], ensure_ascii=False))
        return
    if not partial:
        sys.exit(f"ERROR: no client matches '{sys.argv[1]}'. Available: {available}")
    sys.exit(
        f"ERROR: '{sys.argv[1]}' is ambiguous "
        f"({', '.join(c.get('name', '?') for c in partial)}). Be more specific."
    )


if __name__ == "__main__":
    main()
