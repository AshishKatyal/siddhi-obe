"""Command line.

    siddhi-obe                                   open the app in your browser (runs locally, offline)
    siddhi-obe template course.xlsx              write an example workbook to fill in
    siddhi-obe run course.xlsx -o report.xlsx    calculate from one workbook (sheets Marks, Items, CO-PO, Survey)
    siddhi-obe run --marks m.csv --items i.csv --copo c.csv [--survey s.csv] -o report.xlsx
    siddhi-obe run course.xlsx --target 50 --levels 60,50,40 --weights 0.3,0.7 -o report.xlsx
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .config import Config
from .engine import compute
from .inputs import InputError, read_table, read_workbook, write_template


def _app(port: int, open_browser: bool) -> int:
    from streamlit.web import cli as stcli

    sys.argv = ["streamlit", "run", str(Path(__file__).with_name("app.py")), "--server.port", str(port),
                "--server.address", "localhost", "--server.headless", "false" if open_browser else "true",
                "--browser.gatherUsageStats", "false", "--client.toolbarMode", "minimal",
                "--theme.primaryColor", "#1F4E79"]
    return stcli.main()


def _config_from(args) -> Config:
    cfg = Config()
    if args.target is not None:
        cfg.target_percent = args.target
    if args.levels:
        l3, l2, l1 = (float(x) for x in args.levels.split(","))
        cfg.level_thresholds = {3: l3, 2: l2, 1: l1}
    if args.weights:
        cfg.internal_weight, cfg.external_weight = (float(x) for x in args.weights.split(","))
    if args.direct_indirect:
        cfg.direct_weight, cfg.indirect_weight = (float(x) for x in args.direct_indirect.split(","))
    if args.co_target is not None:
        cfg.co_target_level = args.co_target
    if args.external:
        cfg.external_assessments = tuple(x.strip() for x in args.external.split(","))
    return cfg


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="siddhi-obe", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"siddhi-obe {__version__}")
    sub = p.add_subparsers(dest="command")

    a = sub.add_parser("app", help="open the app (default)")
    a.add_argument("--port", type=int, default=8502)
    a.add_argument("--no-browser", action="store_true")

    t = sub.add_parser("template", help="write an example input workbook")
    t.add_argument("path", nargs="?", default="siddhi_template.xlsx")

    r = sub.add_parser("run", help="calculate attainment and write an Excel report")
    r.add_argument("workbook", nargs="?", help="Excel file with sheets Marks, Items, CO-PO and optional Survey")
    r.add_argument("--marks"), r.add_argument("--items"), r.add_argument("--copo"), r.add_argument("--survey")
    r.add_argument("-o", "--out", default="attainment_report.xlsx")
    r.add_argument("--target", type=float, help="target %% a student must score (default 60)")
    r.add_argument("--levels", help="%% of students for levels 3,2,1 (default 70,60,50)")
    r.add_argument("--weights", help="internal,external weights (default 0.4,0.6)")
    r.add_argument("--direct-indirect", help="direct,indirect weights (default 0.8,0.2)")
    r.add_argument("--co-target", type=float, help="CO target level (default 2)")
    r.add_argument("--external", help="assessment names counted as external (default ESE,SEE,END SEM,...)")

    args = p.parse_args(argv)
    if args.command in (None, "app"):
        return _app(getattr(args, "port", 8502), not getattr(args, "no_browser", False))
    if args.command == "template":
        print(f"Example workbook written to {write_template(args.path)}")
        return 0

    try:
        if args.workbook:
            data = read_workbook(args.workbook)
        elif args.marks and args.items and args.copo:
            data = {"marks": read_table(args.marks), "items": read_table(args.items), "copo": read_table(args.copo)}
            if args.survey:
                data["survey"] = read_table(args.survey)
        else:
            p.error("give a workbook, or --marks, --items and --copo")
        result = compute(data["marks"], data["items"], data["copo"], data.get("survey"), _config_from(args))
    except (InputError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    result.to_excel(args.out)
    print(result.summary())
    print(f"\nReport written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
