"""Version keys. 'major.minor' -> int so ranges compare numerically (1.10 > 1.9)."""

import re

OPEN_END = 999_999
# Invented game's release calendar. 1.3 is unreleased (internal only).
RELEASES = {"1.0": "2026-01-15", "1.1": "2026-03-10", "1.2": "2026-05-20", "1.3": "2026-09-01"}
LATEST_RELEASED = "1.2"
_VER = re.compile(r"^(\d+)\.(\d+)$")


def vkey(v: str | None, default: int = OPEN_END) -> int:
    if v is None or str(v).strip() == "":
        return default
    m = _VER.match(str(v).strip())
    if not m:
        raise ValueError(f"bad version: {v!r}")
    return int(m.group(1)) * 1000 + int(m.group(2))


def valid_at(vf: int, vt: int, v: int) -> bool:
    return vf <= v <= vt


def release_date(v: str) -> str:
    return RELEASES.get(v, "")
