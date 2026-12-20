"""Command line: python -m ai_scout {download,audit,needs,targets,reports} --config configs/man_utd.yaml"""

from __future__ import annotations

import argparse
import re
import warnings

from .config import REPORTS, load_config


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="ai_scout")
    parser.add_argument("command", choices=["download", "audit", "needs", "targets", "reports"])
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
    a = run_audit(u, cfg)
    slug = re.sub(r"[^a-z0-9]+", "_", cfg["club"].lower()).strip("_")
    out_dir = REPORTS / f"{slug}_{cfg['as_of_date']}"
    print(f"wrote {write_audit(a, cfg, u.anchors, out_dir)}")
    if args.command in ("needs", "targets", "reports"):
        from .needs import run_needs
        from .report import write_needs
        n = run_needs(a, cfg, u.anchors)
        print(f"wrote {write_needs(n, cfg, out_dir)}")
        if args.command in ("targets", "reports"):
            from .report import write_targets
            from .targets import run_targets
            t = run_targets(u, cfg, n)
            print(f"wrote {write_targets(t, cfg, out_dir)}")
            if args.command == "reports":
                from .report import write_scout_reports
                from .scout_reports import run_reports
                reps = run_reports(u, t, cfg, a, use_llm=not args.no_llm, limit=args.limit)
                print(f"wrote {write_scout_reports(reps, cfg, out_dir)}")
                if reps and reps[0].llm_error:
                    print(f"LLM not used: {reps[0].llm_error}")


if __name__ == "__main__":
    main()
