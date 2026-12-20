"""Command line: python -m ai_scout {download,audit} --config configs/man_utd.yaml"""

from __future__ import annotations

import argparse
import re
import warnings

from .config import REPORTS, load_config


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="ai_scout")
    parser.add_argument("command", choices=["download", "audit"])
    parser.add_argument("--config", default="configs/man_utd.yaml")
    parser.add_argument("--refresh-crosswalk", action="store_true",
                        help="rebuild the benchmark <-> FC 27 player links instead of using the cache")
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
    out = write_audit(a, cfg, u.anchors, REPORTS / f"{slug}_{cfg['as_of_date']}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
