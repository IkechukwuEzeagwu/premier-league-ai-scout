"""Link players across sources (benchmark season table <-> FC 27 cards, etc.).

Matching rule: names are compared with rapidfuzz's token_set_ratio, which scores
'bruno fernandes' vs 'bruno miguel borges fernandes' as 100. To avoid false
matches from that leniency, candidates must share a birth year (±1), and a match
is accepted only if it clearly beats the next-best candidate. A matching club
adds a small bonus.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from rapidfuzz import fuzz, process

from .names import name_variants, norm_name

ACCEPT = 90      # minimum name score
MARGIN = 4       # best must beat the runner-up by this much (unless the club also matches)
CLUB_BONUS = 5
YEAR_BONUS = 2
SORT_WEIGHT = 0.2   # weight of token_sort_ratio, used to break subset ties


# FC 27 short club names -> the names used in the FBref-based benchmark
CLUB_ALIASES = {
    "psg": "paris saint germain", "ol": "lyon", "om": "marseille", "stade rennais fc": "rennes",
    "losc lille": "lille", "spurs": "tottenham hotspur", "man utd": "manchester utd",
    "man city": "manchester city", "fc bayern munchen": "bayern munich", "inter": "internazionale",
    "nott m forest": "nottingham forest", "wolves": "wolverhampton wanderers",
    "newcastle utd": "newcastle united", "west ham": "west ham united", "atleti": "atletico madrid",
    "borussia mgladbach": "gladbach", "rb leipzig": "rb leipzig", "ac milan": "milan",
}


def _club_norm(name: object) -> str:
    n = norm_name(name)
    return CLUB_ALIASES.get(n, n)


def _club_match(a: object, b: object) -> bool:
    a = _club_norm(a)
    b = " / ".join(_club_norm(x) for x in str(b).split(" / ")) if isinstance(b, str) else ""
    if not a or not b:
        return False
    return fuzz.token_set_ratio(a, b) >= 80 or fuzz.partial_ratio(a, b) >= 90


def _strict_name_year(b: pd.Series, query: str, card: pd.Series) -> bool:
    """Extra checks when the club does not confirm a match (most often a summer
    transfer). Accept only when the name evidence is unambiguous:
      * single-word benchmark names ("Casemiro", "Rodri") must equal the card's
        common name and the birth year must be exact ("Igor" is not enough);
      * otherwise two shared name tokens, or a near-identical spelling, or the
        benchmark surname equals the card's common name ("Alex Grimaldo" ->
        common name "Grimaldo");
      * the birth year must be exact, unless the card has no birthdate and the
        full name is near-identical (Goretzka, Tuanzebe have no FC 27 birthdate).
    """
    common = norm_name(card["common_name"]) if isinstance(card["common_name"], str) else ""
    variants = name_variants(card["player_name"], card["full_name"], card["common_name"]
                             if isinstance(card["common_name"], str) else None)
    best_sort = max((fuzz.token_sort_ratio(query, v) for v in variants), default=0)
    if card["_year_exact"]:
        if card["_year"] != b["born"]:
            return False
    elif not (best_sort >= 95 and abs(card["_year"] - b["born"]) <= 1):
        return False
    q_tokens = query.split()
    if len(q_tokens) < 2:
        return bool(common) and query == common and bool(card["_year_exact"])
    if common and q_tokens[-1] == common:
        return True
    for v in variants:
        if len(set(q_tokens) & set(v.split())) >= 2 or fuzz.ratio(query, v) >= 92:
            return True
    return False


def _surname_club_match(b: pd.Series, query: str, cands: pd.DataFrame, fc: pd.DataFrame) -> int | None:
    """Fallback for players whose first names differ between sources
    ('Obite N'Dicka' vs 'Evan Ndicka'): same surname, same exact birth year, same club,
    and exactly one such card."""
    surname = query.split()[-1] if query else ""
    if len(surname) < 3:
        return None
    found = set()
    for _, c in cands.iterrows():
        if c["variant"].split()[-1] != surname:
            continue
        card = fc.loc[int(c["fc_idx"])]
        if card["_year_exact"] and card["_year"] == b["born"] and _club_match(card["club"], b["clubs_2025_26"]):
            found.add(int(c["fc_idx"]))
    return found.pop() if len(found) == 1 else None


def link_bench_to_fc27(bench: pd.DataFrame, fc: pd.DataFrame) -> pd.DataFrame:
    """Return bench with fc_eaId, fc_match_score and fc_match_note columns."""
    fc = fc.copy()
    approx_year = 2026 - pd.to_numeric(fc["age"], errors="coerce")
    fc["_year"] = fc["birth_year"].fillna(approx_year)
    fc["_year_exact"] = fc["birth_year"].notna()

    rows = []
    for idx, r in fc.iterrows():
        common = r["common_name"] if isinstance(r["common_name"], str) else None
        first_last = f"{r['first_name']} {r['last_name']}" if isinstance(r["first_name"], str) else None
        for v in name_variants(r["player_name"], r["full_name"], common, first_last):
            rows.append((idx, v, r["_year"]))
    variants = pd.DataFrame(rows, columns=["fc_idx", "variant", "year"])
    by_year = {int(y): g for y, g in variants.dropna(subset=["year"]).groupby(variants["year"].astype("Int64"))}

    eaids, scores, notes = [], [], []
    for _, b in bench.iterrows():
        query = norm_name(b["player"])
        year = b["born"]
        if not query or pd.isna(year):
            eaids.append(pd.NA); scores.append(np.nan); notes.append("no name or birth year")
            continue
        near = [by_year[y] for y in (int(year) - 1, int(year), int(year) + 1) if y in by_year]
        cands = pd.concat(near) if near else pd.DataFrame()
        if cands.empty:
            eaids.append(pd.NA); scores.append(np.nan); notes.append("no candidate")
            continue
        hits = process.extract(query, cands["variant"].tolist(), scorer=fuzz.token_set_ratio,
                               limit=15, score_cutoff=ACCEPT - CLUB_BONUS - YEAR_BONUS)
        best_by_card: dict[int, tuple[float, bool]] = {}
        for variant, score, pos in hits:
            fc_idx = int(cands.iloc[pos]["fc_idx"])
            card = fc.loc[fc_idx]
            club_ok = _club_match(card["club"], b["clubs_2025_26"])
            # token_set_ratio gives 100 to subsets ('anderson' vs 'elliot anderson');
            # a small token_sort term breaks those ties in favour of the full name
            s = score + SORT_WEIGHT * fuzz.token_sort_ratio(query, variant) - SORT_WEIGHT * 100
            s += CLUB_BONUS if club_ok else 0
            if card["_year_exact"] and card["_year"] == year:
                s += YEAR_BONUS
            if fc_idx not in best_by_card or s > best_by_card[fc_idx][0]:
                best_by_card[fc_idx] = (s, club_ok)
        ranked = sorted(best_by_card.items(), key=lambda kv: kv[1][0], reverse=True)
        if not ranked or ranked[0][1][0] < ACCEPT:
            fallback = _surname_club_match(b, query, cands, fc)
            if fallback is not None:
                eaids.append(int(fc.loc[fallback, "eaId"])); scores.append(np.nan)
                notes.append("matched (surname + club + birth year)")
                continue
            eaids.append(pd.NA); scores.append(ranked[0][1][0] if ranked else np.nan); notes.append("below threshold")
            continue
        (best_idx, (best_s, best_club)) = ranked[0]
        if not best_club and not _strict_name_year(b, query, fc.loc[best_idx]):
            eaids.append(pd.NA); scores.append(best_s); notes.append("weak (no club match)")
            continue
        runner = ranked[1][1][0] if len(ranked) > 1 else 0
        if best_s - runner < MARGIN and not best_club:
            eaids.append(pd.NA); scores.append(best_s); notes.append("ambiguous")
            continue
        eaids.append(int(fc.loc[best_idx, "eaId"])); scores.append(best_s)
        notes.append("matched" + (" (club)" if best_club else ""))

    out = bench.copy()
    out["fc_eaId"] = pd.array(eaids, dtype="Int64")
    out["fc_match_score"] = scores
    out["fc_match_note"] = notes
    # one card may be claimed by two benchmark rows (namesakes): keep the higher score
    dup = out["fc_eaId"].notna() & out.duplicated("fc_eaId", keep=False)
    if dup.any():
        keep = out[dup].sort_values("fc_match_score", ascending=False).drop_duplicates("fc_eaId").index
        drop = out[dup].index.difference(keep)
        out.loc[drop, "fc_eaId"] = pd.NA
        out.loc[drop, "fc_match_note"] = "card claimed by a better match"
    return out


def link_by_name_year(left: pd.DataFrame, right: pd.DataFrame, left_name: str, right_name: str,
                      left_year: str, right_year: str, threshold: int = 90) -> pd.Series:
    """Map each left row to the index of the best right row with the same birth year (±1)."""
    right = right.assign(_n=right[right_name].map(norm_name))
    out = {}
    for i, r in left.iterrows():
        y = r[left_year]
        if pd.isna(y):
            continue
        cands = right[(right[right_year] - y).abs() <= 1]
        if cands.empty:
            continue
        hit = process.extractOne(norm_name(r[left_name]), cands["_n"].tolist(),
                                 scorer=fuzz.token_set_ratio, score_cutoff=threshold)
        if hit:
            out[i] = cands.index[hit[2]]
    return pd.Series(out, dtype="object")
