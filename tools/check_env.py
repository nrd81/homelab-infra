#!/usr/bin/env python3
"""Keep `.env.example` honest.

Fails when docker-compose.yml reads a `${VARIABLE}` that the template does not
document, or when the template documents a variable the compose file never reads.
Stdlib only: `python tools/check_env.py`.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "docker-compose.yml"
TEMPLATE = ROOT / ".env.example"

# ${NAME}, ${NAME:-default}, ${NAME-default}, ${NAME:?error}, ${NAME?error}
VAR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::?[-?][^}]*)?\}")
ASSIGN_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")


def compose_variables(text: str) -> set[str]:
    live = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    return set(VAR_RE.findall(live))


def template_variables(text: str) -> set[str]:
    return {m.group(1) for line in text.splitlines() if (m := ASSIGN_RE.match(line))}


def main() -> int:
    used = compose_variables(COMPOSE.read_text(encoding="utf-8"))
    documented = template_variables(TEMPLATE.read_text(encoding="utf-8"))
    missing = sorted(used - documented)
    unused = sorted(documented - used)
    for name in missing:
        print(f"MISSING  {name}: read by docker-compose.yml, not in .env.example")
    for name in unused:
        print(f"UNUSED   {name}: in .env.example, never read by docker-compose.yml")
    if missing or unused:
        return 1
    print(f"ok: {len(used)} variables, compose and template agree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
