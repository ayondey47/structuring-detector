# structuring-detector

![tests](https://github.com/ayondey47/structuring-detector/actions/workflows/tests.yml/badge.svg)

Detect transaction **structuring** ("smurfing") — the practice of breaking a
large cash transaction into several smaller ones to stay under the **$10,000
Currency Transaction Report (CTR)** threshold mandated by the US Bank Secrecy
Act. A pure-stdlib AML heuristics engine with no third-party dependencies.

## What it flags

1. **Near-threshold transactions** — a single transaction sitting just below the
   reporting threshold (e.g. `$9,500` against a `$10,000` threshold and a
   `$1,000` band). Amounts *at or above* the threshold are reported normally and
   are not evasion.
2. **Aggregated structuring** — a cluster of sub-threshold transactions on the
   **same account and direction** whose total reaches or exceeds the threshold
   within a short rolling window (default 7 days). Deposits and withdrawals are
   never combined, and accounts never bleed into each other.

## Usage

```bash
python cli.py transactions.csv --threshold 10000 --window 7
python cli.py transactions.csv --json
```

CSV columns: `account,date,amount[,direction]` where `date` is `YYYY-MM-DD` and
`direction` is `deposit` (default) or `withdrawal`.

```python
from structuring import Transaction, detect_structuring

txns = [
    Transaction.create("ACME-01", "2026-03-01", 4000),
    Transaction.create("ACME-01", "2026-03-02", 4000),
    Transaction.create("ACME-01", "2026-03-03", 4000),
]
alerts = detect_structuring(txns)          # one aggregation alert, total 12000
```

## How the aggregation works

Transactions are grouped by `(account, direction)`, then a forward two-pointer
scan over date-sorted sub-threshold transactions finds every window whose span
is within `window_days` and whose running total reaches the threshold with at
least `min_count` members. Each maximal qualifying window is reported once.

## Tests

```bash
python -m pytest -q
```

Covers near-threshold edges (inclusive lower band, exclusive upper), window
boundaries, account/direction isolation, `min_count`, and summary aggregation.

## Disclaimer

Educational tooling for portfolio and learning purposes. Real BSA/AML monitoring
requires far richer typologies, tuned thresholds, and qualified compliance review.

## License

MIT © Ayon Dey
