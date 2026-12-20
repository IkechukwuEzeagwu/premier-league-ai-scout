"""Name normalisation helpers."""

from __future__ import annotations

import re

from unidecode import unidecode

_NON_ALPHA = re.compile(r"[^a-z ]+")
_SPACES = re.compile(r"\s+")


def norm_name(name: object) -> str:
    """Lower-case ASCII name with punctuation removed: 'Šeško' -> 'sesko'."""
    if not isinstance(name, str):
        return ""
    s = unidecode(name).lower().replace("-", " ").replace("'", "")
    s = _NON_ALPHA.sub(" ", s)
    return _SPACES.sub(" ", s).strip()


def name_variants(*names: object) -> list[str]:
    out: list[str] = []
    for n in names:
        v = norm_name(n)
        if v and v not in out:
            out.append(v)
    return out
