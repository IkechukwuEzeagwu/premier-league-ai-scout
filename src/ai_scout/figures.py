"""Static report figures (PNG), one function per report stage.

Design rules (kept the same across every figure):
  * form first: dot plots for scores against benchmarks, ranked bars for need,
    a scatter for score against price, dumbbells for metric profiles;
  * one accent hue (blue) for the thing the figure is about, a second (orange)
    only when a comparison needs it, grey for context and benchmarks;
  * benchmarks and limits are dashed or tick marks in secondary ink, never a series colour;
  * text in ink colours only; thin marks, hairline grid, direct labels used sparingly;
  * one axis per chart.

Each function returns the path it wrote. File names are fixed so the markdown
reports can link to them before or after the figures are drawn.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402
from PIL import Image  # noqa: E402

# ---------------------------------------------------------------- palette
BLUE, ORANGE = "#257de0", "#f47230"            # categorical slots 1 and 2
CONTEXT = "#c9c9c9"                             # de-emphasised marks
INK, INK2 = "#191919", "#666666"
GRID, BASE, SURFACE = "#e7e7e7", "#c2c2c2", "#ffffff"
DPI = 200

FIG_DIR = "figures"
PROFILE_DIR = "04_profiles"

plt.rcParams.update({
    "font.family": "Inter" if any(f.name == "Inter" for f in matplotlib.font_manager.fontManager.ttflist) else "DejaVu Sans",
    "font.size": 9,
    "text.color": INK,
    "axes.labelcolor": INK2,
    "axes.edgecolor": BASE,
    "axes.linewidth": 1.0,
    "xtick.color": INK2,
    "ytick.color": INK,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "axes.titlelocation": "left",
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
})


def _slug(text: str) -> str:
    from unidecode import unidecode
    return re.sub(r"[^a-z0-9]+", "_", unidecode(str(text)).lower()).strip("_")


def profile_name(slot: str, player: str) -> str:
    return f"{slot}_{_slug(player)}.png"


def _clean(ax, grid_axis: str = "x") -> None:
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(BASE)
    ax.grid(axis=grid_axis, color=GRID, linewidth=1.0)
    ax.set_axisbelow(True)


def _header(fig, title: str, subtitle: str, y: float = 0.985) -> None:
    fig.text(0.02, y, title, fontsize=12, fontweight=600, color=INK, va="top")
    fig.text(0.02, y - 0.055 * (6 / fig.get_figheight()), subtitle, fontsize=9, color=INK2, va="top")


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    fig.savefig(buf, dpi=DPI)
    plt.close(fig)
    # lossless-looking 128-colour palette: a third of the file size, which matters for files kept in git
    Image.open(buf).convert("RGB").quantize(colors=128, method=Image.Quantize.MEDIANCUT).save(path, optimize=True)
    return path


def _star_ticks(ax, y: float, xs: dict[str, float], label: bool) -> None:
    """Benchmark ticks along a row: 3★ typical PL starter, 4★ PL top-5 avg, 5★ EU top-5 avg."""
    lo, hi = xs["pl_starter"], xs["eu_top5"]
    ax.plot([lo, hi], [y, y], color=GRID, linewidth=6, solid_capstyle="round", zorder=1)
    for k, txt in (("pl_starter", "3★"), ("pl_top5", "4★"), ("eu_top5", "5★")):
        ax.plot([xs[k], xs[k]], [y - 0.22, y + 0.22], color=INK2, linewidth=1.5, zorder=2)
        if label:
            ax.text(xs[k], y - 0.42, txt, ha="center", va="bottom", fontsize=8, color=INK2)


# ---------------------------------------------------------------- 01 audit
def audit_figure(a, anchors: dict, cfg: dict, out_dir: Path) -> Path:
    """Main-formation XI: starter and best cover scores against the role's star benchmarks."""
    main = max(cfg["formations"], key=lambda f: cfg["formations"][f]["weight"])
    lu = a.lineups[main]
    rows = []
    for r in lu.itertuples():
        table = a.slots[main][r.slot]
        cover = str(r.depth).rstrip("*")
        hit = table[table["player"] == cover]["score"]
        rows.append({"slot": r.slot, "role": r.role, "starter": str(r.starter).rstrip("*"),
                     "low": str(r.starter).endswith("*"), "score": r.starter_score,
                     "cover": cover, "cover_score": hit.iloc[0] if len(hit) else np.nan})
    df = pd.DataFrame(rows)
    n = len(df)
    fig, ax = plt.subplots(figsize=(8, 0.42 * n + 1.6))
    fig.subplots_adjust(left=0.30, right=0.97, top=1 - 1.05 / fig.get_figheight(), bottom=0.55 / fig.get_figheight())
    for i, r in df.iterrows():
        y = n - 1 - i
        _star_ticks(ax, y, anchors[r.role], label=(i == 0))
        if pd.notna(r.cover_score):
            ax.scatter(r.cover_score, y, s=48, color=ORANGE, edgecolors=SURFACE, linewidths=1.5, zorder=3)
        if pd.notna(r.score):
            ax.scatter(r.score, y, s=64, color=BLUE, edgecolors=SURFACE, linewidths=1.5, zorder=4)
    ax.set_yticks(range(n))
    ax.set_yticklabels([f"{r.slot}  {r.starter}{' (low sample)' if r.low else ''}" for r in df.iloc[::-1].itertuples()])
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.7, n - 0.3)
    ax.set_xlabel("Role score, 0-100 (2025-26)")
    _clean(ax)
    ax.legend(handles=[
        Line2D([], [], marker="o", linestyle="", markersize=8, color=BLUE, label="Starter"),
        Line2D([], [], marker="o", linestyle="", markersize=7, color=ORANGE, label="Best cover"),
        Line2D([], [], marker="|", linestyle="", markersize=9, markeredgewidth=1.5, color=INK2,
               label="Star levels: 3★ typical PL starter · 4★ PL top-5 avg · 5★ Europe top-5 avg"),
    ], loc="lower left", bbox_to_anchor=(-0.38, 1.0), ncol=3, frameon=False, fontsize=8, handletextpad=0.3,
        columnspacing=1.2)
    _header(fig, f"{cfg['club']}: best {main} XI against the benchmarks for each role",
            "Each row has its own scale of stars, because each role has its own benchmarks. "
            "Further right is better.", y=0.985)
    return _save(fig, out_dir / FIG_DIR / "01_squad_vs_benchmarks.png")


# ---------------------------------------------------------------- 02 needs
def needs_figure(n, cfg: dict, out_dir: Path) -> Path:
    """All slots ranked by need; the briefed top needs in the accent colour."""
    df = n.combined.sort_values("combined_need", ascending=True).reset_index(drop=True)
    briefed = {b["slot"] for b in n.briefs}
    fig, ax = plt.subplots(figsize=(8, 0.34 * len(df) + 1.3))
    fig.subplots_adjust(left=0.30, right=0.95, top=1 - 0.95 / fig.get_figheight(), bottom=0.5 / fig.get_figheight())
    colours = [BLUE if s in briefed else CONTEXT for s in df["slot"]]
    ax.barh(range(len(df)), df["combined_need"], height=0.62, color=colours, zorder=2)
    for i, v in enumerate(df["combined_need"]):
        ax.text(v + 0.006, i, f"{v:.2f}", va="center", fontsize=8, color=INK if df["slot"][i] in briefed else INK2)
    ax.set_yticks(range(len(df)))
    dup = df["slot"].duplicated(keep=False)
    ax.set_yticklabels([f"{r.slot}{' (' + r.role.replace('_', ' ') + ')' if d else ''} · {r.need_type}"
                        for r, d in zip(df.itertuples(), dup)])
    for lab, s in zip(ax.get_yticklabels(), df["slot"]):
        lab.set_color(INK if s in briefed else INK2)
    ax.set_xlim(0, max(df["combined_need"].max() * 1.15, 0.1))
    ax.set_ylim(-0.6, len(df) - 0.4)
    ax.set_xlabel("Need score, 0-1 (quality, depth, age, contract, availability, team style)")
    _clean(ax)
    _header(fig, f"{cfg['club']}: where the squad needs help most",
            f"Blue = the top {len(briefed)} needs that get a scouting brief. Formations weighted "
            + ", ".join(f"{f} {v['weight']:.0%}" for f, v in cfg["formations"].items()) + ".")
    return _save(fig, out_dir / FIG_DIR / "02_needs.png")


# ---------------------------------------------------------------- 03 value vs score
def _money(x, _pos=None) -> str:
    return f"€{x:g}m"


def value_figure(t, brief: dict, out_dir: Path) -> Path:
    """Role score against market value for one need: all candidates in grey, the
    target grid in blue, the best grid player per horizon labelled."""
    key = f"{brief['slot']}:{brief['role']}"
    c = t.candidates[key].copy()
    c = c[c["market_value_eur"].notna() & (c["market_value_eur"] > 0)]
    c["mv"] = c["market_value_eur"] / 1e6
    grid_rows = [df for h in t.grids[key].values() for df in h.values() if df is not None and len(df)]
    grid = pd.concat(grid_rows) if grid_rows else c.iloc[0:0]
    in_grid = c["player"].isin(set(grid["player"]))
    fig, ax = plt.subplots(figsize=(8, 5))
    fig.subplots_adjust(left=0.09, right=0.97, top=0.83, bottom=0.11)
    ax.scatter(c.loc[~in_grid, "mv"], c.loc[~in_grid, "score"], s=18, color=CONTEXT, linewidths=0, zorder=2)
    ax.scatter(c.loc[in_grid, "mv"], c.loc[in_grid, "score"], s=56, color=BLUE, edgecolors=SURFACE,
               linewidths=1.5, zorder=4)
    ax.set_xscale("log")
    lo, hi = max(c["mv"].min() * 0.8, 0.1), c["mv"].max() * 1.25
    ax.set_xlim(lo, hi)
    ax.set_ylim(0, 110)
    ax.set_yticks([0, 20, 40, 60, 80, 100])
    ticks = [t_ for t_ in (0.5, 1, 2, 5, 10, 20, 50, 100, 200) if lo <= t_ <= hi]
    ax.set_xticks(ticks)
    ax.xaxis.set_major_formatter(FuncFormatter(_money))
    ax.xaxis.set_minor_formatter(FuncFormatter(lambda *_: ""))
    ax.tick_params(axis="y", colors=INK2)
    _clean(ax, grid_axis="y")
    ax.set_xlabel("Market value (Transfermarkt, June 2026), log scale")
    ax.set_ylabel("Role score, 0-100 (2025-26)")
    back = {"boxstyle": "square,pad=0.15", "facecolor": SURFACE, "edgecolor": "none"}
    # budget tiers
    for edge in (20, 50):
        if lo < edge < hi:
            ax.axvline(edge, color=INK2, linewidth=1.0, linestyle=(0, (6, 4)), zorder=1)
    for txt, x0, x1 in (("low budget (under €20m)", lo, 20), ("mid", 20, 50), ("high", 50, hi)):
        x0, x1 = max(x0, lo), min(x1, hi)
        if np.log10(x1 / x0) > 0.15:
            ax.text(np.sqrt(x0 * x1), 107, txt, ha="center", va="center", fontsize=8, color=INK2)
    # current starter
    starter = str(brief["current_starter"]).rstrip("*")
    score = brief.get("current_starter_score")
    if score is not None and not pd.isna(score):
        ax.axhline(score, color=INK2, linewidth=1.5, linestyle=(0, (6, 4)), zorder=1)
        ax.text(lo * 1.05, score - 1.5, f"Current starter: {starter} {score:.0f}", ha="left", va="top",
                fontsize=8, color=INK2, bbox=back, zorder=5)
    # label the best grid player per horizon, with leader lines into free space on the left
    picks = []
    for h in ("short_term", "medium_term", "long_term"):
        g = grid[grid["horizon"] == h]
        if g.empty:
            continue
        best = g.sort_values("total", ascending=False).iloc[0]
        row = c[c["player"] == best["player"]]
        if row.empty or best["player"] in [p_[0] for p_ in picks]:
            continue
        picks.append((best["player"], h, row["mv"].iloc[0], row["score"].iloc[0]))
    picks.sort(key=lambda p_: -p_[3])
    label_y = 98.0
    tx = min((p_[2] for p_ in picks), default=1) / 2.2
    for name, h, x, y in picks:
        ty = min(label_y, max(y + 8, 0))
        if score is not None and not pd.isna(score) and abs(ty - score) < 4:   # keep clear of the starter line
            ty = score - 5
        label_y = ty - 6.5
        ax.annotate(f"{name} · {h.replace('_', ' ')}", (x, y), xytext=(tx, ty), ha="right", va="center",
                    fontsize=8, color=INK, bbox=back, zorder=6,
                    arrowprops={"arrowstyle": "-", "color": INK2, "linewidth": 0.8, "shrinkA": 2, "shrinkB": 5})
    ax.legend(handles=[
        Line2D([], [], marker="o", linestyle="", markersize=8, color=BLUE, label="In the target grid"),
        Line2D([], [], marker="o", linestyle="", markersize=5, color=CONTEXT, label="Other candidates"),
    ], loc="lower left", bbox_to_anchor=(-0.01, 1.0), ncol=2, frameon=False, fontsize=8, handletextpad=0.3)
    missing = len(t.candidates[key]) - len(c)
    fig.text(0.02, 0.985, f"{brief['slot']} · {brief['role'].replace('_', ' ')}: role score against market value",
             fontsize=12, fontweight=600, va="top")
    fig.text(0.02, 0.935, f"{len(c)} candidates with a market value"
             + (f" ({missing} without one are left out)" if missing else "")
             + ". Up and to the left = more output for the money.", fontsize=9, color=INK2, va="top")
    return _save(fig, out_dir / FIG_DIR / f"03_value_{brief['slot']}.png")


# ---------------------------------------------------------------- 04 profiles
def profile_figure(r, out_dir: Path) -> Path:
    """One scouting report: the player's percentile on each role metric against the
    current starter and the Europe top-5 average."""
    p = r.payload
    ms = p["role_metrics_percentiles"]
    starter = p["current_starter"]["name"]
    n = len(ms)
    fig, ax = plt.subplots(figsize=(8, 0.36 * n + 1.5))
    fig.subplots_adjust(left=0.36, right=0.96, top=1 - 1.05 / fig.get_figheight(), bottom=0.5 / fig.get_figheight())
    for i, m in enumerate(ms):
        y = n - 1 - i
        pv, sv, ev = m["player_percentile"], m["current_starter_percentile"], m["europe_top5_average_percentile"]
        if pv is not None and sv is not None:
            ax.plot([sv, pv], [y, y], color=GRID, linewidth=3, solid_capstyle="round", zorder=1)
        if ev is not None:
            ax.plot([ev, ev], [y - 0.28, y + 0.28], color=INK2, linewidth=1.5, zorder=2)
        if sv is not None:
            ax.scatter(sv, y, s=48, color=ORANGE, edgecolors=SURFACE, linewidths=1.5, zorder=3)
        if pv is not None:
            ax.scatter(pv, y, s=64, color=BLUE, edgecolors=SURFACE, linewidths=1.5, zorder=4)
    ax.set_yticks(range(n))
    ax.set_yticklabels([f"{m['metric']} ({m['weight_in_role']:.0%})" for m in ms[::-1]])
    ax.set_xlim(-2, 102)
    ax.set_ylim(-0.6, n - 0.4)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("Percentile among top-5-league players in the role, 2025-26 (higher is better)")
    _clean(ax)
    ax.legend(handles=[
        Line2D([], [], marker="o", linestyle="", markersize=8, color=BLUE, label=p["player"]["name"]),
        Line2D([], [], marker="o", linestyle="", markersize=7, color=ORANGE, label=f"{starter} (current starter)"),
        Line2D([], [], marker="|", linestyle="", markersize=9, markeredgewidth=1.5, color=INK2,
               label="Europe top-5 average"),
    ], loc="lower left", bbox_to_anchor=(-0.5, 1.0), ncol=3, frameon=False, fontsize=8, handletextpad=0.3,
        columnspacing=1.2)
    _header(fig, f"{p['player']['name']}: role profile for {p['slot']} ({p['role']})",
            "Metrics ordered by their weight in the role score (weight in brackets).")
    return _save(fig, out_dir / FIG_DIR / PROFILE_DIR / profile_name(p["slot"], p["player"]["name"]))


# ---------------------------------------------------------------- stage entry points
def write_audit_figures(a, anchors: dict, cfg: dict, out_dir: Path) -> list[Path]:
    return [audit_figure(a, anchors, cfg, out_dir)]


def write_needs_figures(n, cfg: dict, out_dir: Path) -> list[Path]:
    return [needs_figure(n, cfg, out_dir)]


def write_target_figures(t, starter_scores: dict, out_dir: Path) -> list[Path]:
    out = []
    for b in t.briefs:
        b = dict(b, current_starter_score=starter_scores.get(b["slot"]))
        out.append(value_figure(t, b, out_dir))
    return out


def write_profile_figures(reports: list, out_dir: Path) -> list[Path]:
    """Draw one profile per report and remove profiles of players no longer on the shortlist."""
    paths = [profile_figure(r, out_dir) for r in reports]
    keep = {p.resolve() for p in paths}
    for old in (out_dir / FIG_DIR / PROFILE_DIR).glob("*.png"):
        if old.resolve() not in keep:
            old.unlink()
    return paths


def starter_scores(a, cfg: dict) -> dict:
    """slot -> current starter's role score in the main formation."""
    main = max(cfg["formations"], key=lambda f: cfg["formations"][f]["weight"])
    return dict(zip(a.lineups[main]["slot"], a.lineups[main]["starter_score"]))


# ---------------------------------------------------------------- 07 backtest
AQUA = "#00b894"                                # categorical slot 3


def backtest_figure(stats: pd.DataFrame, out_dir: Path, min_n: int = 30) -> Path:
    """Spearman rho with 95% intervals: scout total vs the two baselines, one panel per outcome."""
    from .backtest import OUTCOMES, PREDICTORS
    hz_label = {"short_term": "short term", "medium_term": "medium term", "long_term": "long term"}
    keep = stats.groupby(["as_of_year", "horizon"])["n"].transform("max") >= min_n
    d = stats[keep]
    cells = d[["as_of_year", "horizon"]].drop_duplicates().sort_values(
        ["as_of_year", "horizon"], key=lambda s: s.map({"short_term": 0, "medium_term": 1, "long_term": 2})
        if s.name == "horizon" else s)
    cells = list(cells.itertuples(index=False))
    colours = {"total": BLUE, "score": ORANGE, "log_value": AQUA}
    offs = {"total": 0.22, "score": 0.0, "log_value": -0.22}
    fig, axes = plt.subplots(1, len(OUTCOMES), figsize=(10, 0.62 * len(cells) + 2.0), sharey=True)
    fig.subplots_adjust(left=0.2, right=0.98, top=1 - 1.25 / fig.get_figheight(),
                        bottom=0.75 / fig.get_figheight(), wspace=0.12)
    for ax, (oc, label) in zip(axes, OUTCOMES.items()):
        for k, cell in enumerate(cells):
            y = len(cells) - 1 - k
            g = d[(d["outcome"] == oc) & (d["as_of_year"] == cell.as_of_year) & (d["horizon"] == cell.horizon)]
            for pr in PREDICTORS:
                r = g[g["predictor"] == pr]
                if r.empty or pd.isna(r["rho"].iloc[0]):
                    continue
                yy = y + offs[pr]
                ax.plot([r["lo"].iloc[0], r["hi"].iloc[0]], [yy, yy], color=colours[pr], linewidth=2,
                        alpha=0.45, solid_capstyle="round", zorder=2)
                ax.scatter(r["rho"].iloc[0], yy, s=40, color=colours[pr], edgecolors=SURFACE, linewidths=1.2,
                           zorder=3)
        ax.axvline(0, color=INK2, linewidth=1.5, linestyle=(0, (6, 4)), zorder=1)
        ax.set_xlim(-0.5, 0.9)
        ax.set_xticks([-0.4, 0, 0.4, 0.8])
        ax.set_ylim(-0.6, len(cells) - 0.4)
        ax.set_title(label[0].upper() + label[1:], fontsize=9, color=INK, loc="left", pad=6)
        ax.set_xlabel("Spearman ρ")
        _clean(ax)
    axes[0].set_yticks(range(len(cells)))
    axes[0].set_yticklabels([f"summer {c.as_of_year} · {hz_label[c.horizon]}" for c in cells[::-1]])
    axes[0].legend(handles=[Line2D([], [], marker="o", linestyle="", markersize=7, color=colours[p], label=lab)
                            for p, lab in PREDICTORS.items()],
                   loc="lower left", bbox_to_anchor=(-0.45, 1.09), ncol=3, frameon=False, fontsize=8,
                   handletextpad=0.3, columnspacing=1.2)
    _header(fig, "Backtest: did the scout's ranking predict what happened next?",
            f"Rank correlation, 95% interval as a line. 0 = no better than chance. Horizons with fewer than "
            f"{min_n} players are left out (long term).")
    return _save(fig, out_dir / FIG_DIR / "07_backtest_rho.png")


# ---------------------------------------------------------------- 05 wider search
def wider_figure(w, u, out_dir: Path, per_panel: int = 8) -> Path:
    """Estimated role score with its error range for the best wider-search players,
    one panel per role searched; star levels of the role as dashed lines."""
    league_colour = {"Eredivisie": BLUE, "Liga Portugal": ORANGE, "Süper Lig": AQUA}
    panels, seen = [], set()
    for b in w.briefs:
        s = w.shortlists[f"{b['slot']}:{b['role']}"]
        if s["role"] is None or not s["tables"]:
            continue
        d = pd.concat(s["tables"].values()).drop_duplicates("player_id")
        key = (s["role"], tuple(sorted(d["player_id"])))
        if key in seen:
            continue
        seen.add(key)
        slots = [x["slot"] for x in w.briefs if w.shortlists[f"{x['slot']}:{x['role']}"]["role"] == s["role"]]
        title = f"{'/'.join(dict.fromkeys(slots))} · ranked as {s['role'].replace('_', ' ')}" + (
            " (stand-in role)" if s["substitute"] else "")
        panels.append((title, s["role"], d.sort_values("est_score", ascending=False).head(per_panel)))
    if not panels:
        return out_dir / FIG_DIR / "05_wider_search.png"
    rows = sum(len(p[2]) for p in panels)
    fig, axes = plt.subplots(len(panels), 1, figsize=(8.5, 0.3 * rows + 0.55 * len(panels) + 1.5), sharex=True,
                             gridspec_kw={"height_ratios": [len(p[2]) + 0.8 for p in panels]})
    axes = np.atleast_1d(axes)
    fig.subplots_adjust(left=0.36, right=0.97, top=1 - 1.35 / fig.get_figheight(),
                        bottom=0.6 / fig.get_figheight(), hspace=0.3)
    for ax, (title, role, d) in zip(axes, panels):
        d = d.iloc[::-1]
        ys = np.arange(len(d))
        for y, r in zip(ys, d.itertuples()):
            col = league_colour.get(r.league_2025_26, INK2)
            ax.plot([r.est_low, r.est_high], [y, y], color=col, linewidth=2.2, alpha=0.4, solid_capstyle="round")
            ax.scatter(r.est_score, y, s=42, color=col, edgecolors=SURFACE, linewidths=1.2, zorder=3)
        ax.set_yticks(ys)
        def club(c: object) -> str:
            c = str(c)
            return c if len(c) <= 24 else c[:23].rstrip() + "…"
        ax.set_yticklabels([f"{r.name} ({club(r.club_now)}, {int(r.age)})" for r in d.itertuples()], fontsize=8)
        a = u.anchors[role]
        levels = [(a["pl_starter"], "3★"), (a["pl_top5"], "4★"), (a["eu_top5"], "5★")]
        for i, (lvl, lab) in enumerate(levels):
            ax.axvline(lvl, color=INK2, linewidth=1.2, linestyle=(0, (5, 4)), zorder=1)
            close_prev = i > 0 and lvl - levels[i - 1][0] < 5
            close_next = i < 2 and levels[i + 1][0] - lvl < 5
            ha = "left" if close_prev else "right" if close_next else "center"
            dx = 0.6 if ha == "left" else -0.6 if ha == "right" else 0
            ax.text(lvl + dx, len(d) - 0.25, lab, color=INK2, fontsize=8, ha=ha, va="bottom")
        ax.set_ylim(-0.6, len(d) + 0.35)
        ax.set_title(title, fontsize=9, color=INK, loc="left", pad=4)
        _clean(ax)
    axes[-1].set_xlim(0, 100)
    axes[-1].set_xlabel("Estimated role score (0-100), line = ± cross-validated error")
    axes[0].legend(handles=[Line2D([], [], marker="o", linestyle="", markersize=7, color=c, label=lg)
                            for lg, c in league_colour.items()],
                   loc="lower left", bbox_to_anchor=(-0.5, 1.1), ncol=3, frameon=False, fontsize=8,
                   handletextpad=0.3, columnspacing=1.2)
    _header(fig, "Wider search: the best estimates outside the top five leagues",
            "Light Sofascore metrics, 2025-26 to April; attacking output discounted by league. "
            "Estimates, not measurements.")
    return _save(fig, out_dir / FIG_DIR / "05_wider_search.png")
