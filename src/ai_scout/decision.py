"""Stage 8: the decision sheet.

One page for the "coach" (Brighton: the head coach makes the final choice). For
each top need it gives a recommended lead to scout first, the alternatives that
answer a different question (cheaper, ready now, younger), the open questions
the scouts must answer, and the budget picture. The sheet only reorganises
what earlier stages computed; it adds no new judgement beyond the rules below.

Top lead per need: the highest total among players in the need's preferred
horizons (verdict order breaks ties). Alternatives:
  * cheaper option  : best total in a lower budget tier than the lead, preferred horizons
  * ready now       : best short-term option, if the lead is not short term
  * one for later   : best long-term option, if the lead is not long term
A player appears at most once per need.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

VERDICT_ORDER = {"Priority target": 2, "Strong option": 1, "Monitor": 0}
BUDGET_ORDER = {"low": 0, "mid": 1, "high": 2}


@dataclass
class NeedDecision:
    brief: dict
    lead: object | None              # ScoutReport
    cheaper: object | None
    ready_now: object | None
    for_later: object | None
    pool_size: int


def _score(r) -> tuple:
    return (VERDICT_ORDER.get(r.verdict, 0), r.payload["score_breakdown_0_100"]["total"])


def _best(reps: list) -> object | None:
    return max(reps, key=_score) if reps else None


def decide(briefs: list[dict], reports: list) -> list[NeedDecision]:
    out = []
    for b in briefs:
        key = f"{b['slot']}:{b['role']}"
        mine = [r for r in reports if r.key == key]
        pref = [r for r in mine if r.payload["horizon"].replace(" ", "_") in b["horizons"]]
        lead = _best(pref) or _best(mine)
        cheaper = ready = later = None
        if lead is not None:
            lb = BUDGET_ORDER.get(lead.payload["budget_tier"], 0)
            used = {id(lead)}

            def pick(cands):
                best = _best([r for r in cands if id(r) not in used])
                if best is not None:
                    used.add(id(best))
                return best
            cheaper = pick([r for r in pref if BUDGET_ORDER.get(r.payload["budget_tier"], 0) < lb])
            if lead.payload["horizon"] != "short term":
                ready = pick([r for r in mine if r.payload["horizon"] == "short term"])
            if lead.payload["horizon"] != "long term":
                later = pick([r for r in mine if r.payload["horizon"] == "long term"])
        out.append(NeedDecision(b, lead, cheaper, ready, later, len(mine)))
    return out


def star_calibration(u, cfg: dict) -> pd.DataFrame:
    """Share of Premier League pool players at each star level, averaged over
    roles (each player counted in the roles he is eligible for)."""
    rows = []
    for role in cfg["roles"]:
        s = u.stars.loc[u.pool & u.is_pl, role].dropna()
        if s.empty:
            continue
        rows.append({
            "role": role,
            "players": len(s),
            "4.5-5": (s >= 4.5).mean(),
            "3.5-4": s.between(3.5, 4.0).mean(),
            "2-3": s.between(2.0, 3.0).mean(),
            "1-1.5": (s <= 1.5).mean(),
        })
    return pd.DataFrame(rows)
