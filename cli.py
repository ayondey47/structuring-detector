#!/usr/bin/env python3
"""Command-line interface for the structuring detector.

Reads transactions from a CSV with columns: account,date,amount,direction
(direction optional, defaults to deposit). Emits structuring alerts.

Examples:
    python cli.py transactions.csv
    python cli.py transactions.csv --threshold 10000 --window 7 --json
"""
import argparse
import csv
import json
import sys

from structuring import detect_structuring, summarize, Transaction


def load_csv(path: str):
    txns = []
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            txns.append(Transaction.create(
                account=row["account"],
                date=row["date"],
                amount=float(row["amount"]),
                direction=row.get("direction") or "deposit",
            ))
    return txns


def main(argv=None):
    p = argparse.ArgumentParser(description="Detect transaction structuring (smurfing).")
    p.add_argument("csv", help="CSV file: account,date,amount[,direction]")
    p.add_argument("--threshold", type=float, default=10_000.0,
                   help="CTR reporting threshold (default 10000)")
    p.add_argument("--window", type=int, default=7,
                   help="rolling window in days for aggregation (default 7)")
    p.add_argument("--min-count", type=int, default=2,
                   help="min transactions to form a cluster (default 2)")
    p.add_argument("--band", type=float, default=1_000.0,
                   help="near-threshold band below the threshold (default 1000)")
    p.add_argument("--no-near", action="store_true",
                   help="disable single near-threshold flags")
    p.add_argument("--json", action="store_true", help="emit JSON")
    args = p.parse_args(argv)

    try:
        txns = load_csv(args.csv)
    except (OSError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    alerts = detect_structuring(
        txns,
        threshold=args.threshold,
        window_days=args.window,
        min_count=args.min_count,
        band=args.band,
        flag_near_threshold=not args.no_near,
    )

    if args.json:
        payload = {
            "summary": summarize(alerts),
            "alerts": [
                {
                    "account": a.account,
                    "direction": a.direction,
                    "kind": a.kind,
                    "total": a.total,
                    "start": str(a.start),
                    "end": str(a.end),
                    "count": len(a.transactions),
                    "reason": a.reason,
                }
                for a in alerts
            ],
        }
        print(json.dumps(payload, indent=2))
        return 0

    s = summarize(alerts)
    print(f"{s['total_alerts']} alert(s) across {len(s['flagged_accounts'])} account(s)")
    for a in alerts:
        print(f"  [{a.kind}] account {a.account} {a.direction} "
              f"{a.start}..{a.end} total={a.total}: {a.reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
