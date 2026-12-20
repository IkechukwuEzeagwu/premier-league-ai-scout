"""Command line: python -m ai_scout {download,audit,needs,targets,reports,decision,backtest,wider} --config configs/man_utd.yaml"""

from __future__ import annotations

import argparse
import re
import warnings

from .config import REPORTS, load_config


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="ai_scout")
    parser.add_argument("command", choices=["download", "audit", "needs", "targets", "reports", "decision", "backtest", "wider"])
    parser.add_argument("--config", default="configs/man_utd.yaml")
    parser.add_argument("--refresh-crosswalk", action="store_true",
                        help="rebuild the benchmark <-> FC 27 player links instead of using the cache")
    parser.add_argument("--no-llm", action="store_true", help="reports: use the template, make no API calls")
    parser.add_argument("--limit", type=int, default=None, help="reports: only the first N players")
    args = parser.parse_args(argv)

    if args.command == "download":
        from .download import download_all
        download_all()
        return

    warnings.filterwarnings("ignore", category=Warning, module="pandas")
    from .audit import run_audit
    from .pipeline import build_universe
    from .report import write_audit

    cfg = load_config(args.config)
    u = build_universe(cfg, refresh_crosswalk=args.refresh_crosswalk)
    slug = re.sub(r"[^a-z0-9]+", "_", cfg["club"].lower()).strip("_")
    out_dir = REPORTS / f"{slug}_{cfg['as_of_date']}"
    if args.command == "backtest":
        from .backtest import run_backtest
        from .figures import backtest_figure
        from .report import write_backtest
        bt = run_backtest(u, cfg)
        backtest_figure(bt.stats, out_dir)
        print(f"wrote {write_backtest(bt, cfg, out_dir)}")
        from .report import write_reweight
        from .reweight import tune
        print(f"wrote {write_reweight(tune(bt.rows), cfg, out_dir)}")
        return
    a = run_audit(u, cfg)
    print(f"wrote {write_audit(a, cfg, u.anchors, out_dir)}")
    from . import figures as figs
    figs.write_audit_figures(a, u.anchors, cfg, out_dir)
    if args.command in ("needs", "targets", "reports", "decision", "wider"):
        from .needs import run_needs
        from .report import write_needs
        n = run_needs(a, cfg, u.anchors)
        print(f"wrote {write_needs(n, cfg, out_dir)}")
        figs.write_needs_figures(n, cfg, out_dir)
        if args.command == "wider":
            from .report import write_wider
            from .wider import run_wider
            w = run_wider(u, cfg, n.briefs)
            figs.wider_figure(w, u, out_dir)
            print(f"wrote {write_wider(w, cfg, out_dir)}")
            return
        if args.command in ("targets", "reports", "decision"):
            from .report import write_targets
            from .targets import run_targets
            t = run_targets(u, cfg, n)
            print(f"wrote {write_targets(t, cfg, out_dir)}")
            figs.write_target_figures(t, figs.starter_scores(a, cfg), out_dir)
            if args.command in ("reports", "decision"):
                from .report import write_scout_reports
                from .scout_reports import run_reports
                reps = run_reports(u, t, cfg, a, use_llm=not args.no_llm, limit=args.limit)
                print(f"wrote {write_scout_reports(reps, cfg, out_dir)}")
                print(f"drew {len(figs.write_profile_figures(reps, out_dir))} report profiles in {out_dir / figs.FIG_DIR}")
                if reps and reps[0].llm_error:
                    print(f"LLM not used: {reps[0].llm_error}")
                if args.command == "decision":
                    from .decision import decide, star_calibration
                    from .report import write_decision
                    from .report import write_wider
                    from .wider import run_wider
                    w = run_wider(u, cfg, n.briefs)
                    figs.wider_figure(w, u, out_dir)
                    print(f"wrote {write_wider(w, cfg, out_dir)}")
                    out = write_decision(decide(t.briefs, reps), a, n, t, cfg, star_calibration(u, cfg), out_dir, w)
                    print(f"wrote {out}")


if __name__ == "__main__":
    main()
