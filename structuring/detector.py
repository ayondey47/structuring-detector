"""Core structuring-detection logic.

Structuring (a.k.a. "smurfing") is the practice of breaking a large cash
transaction into several smaller ones to stay under the $10,000 Currency
Transaction Report (CTR) threshold mandated by the US Bank Secrecy Act.

This module flags two complementary signals:

1. Near-threshold transactions: a single transaction whose amount sits just
   below the reporting threshold (e.g. $9,500 against a $10,000 threshold).
2. Aggregated structuring: a cluster of sub-threshold transactions on the same
   account and direction whose total reaches or exceeds the threshold within a
   short rolling window, which together would have triggered a CTR.

No third-party dependencies; dates are parsed from ISO ``YYYY-MM-DD`` strings.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Iterable, List, Sequence, Union

DateLike = Union[str, date, datetime]


def _to_date(value: DateLike) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    raise TypeError(f"unsupported date value: {value!r}")


@dataclass(frozen=True)
class Transaction:
    """A single cash transaction.

    direction is normalised to ``"deposit"`` or ``"withdrawal"``. Structuring is
    only aggregated within the same account *and* direction, because a deposit
    and a withdrawal do not combine into a single reportable cash event.
    """

    account: str
    date: date
    amount: float
    direction: str = "deposit"

    @classmethod
    def create(cls, account: str, date: DateLike, amount: float,
               direction: str = "deposit") -> "Transaction":
        if amount <= 0:
            raise ValueError("amount must be positive")
        d = direction.strip().lower()
        if d not in ("deposit", "withdrawal"):
            raise ValueError("direction must be 'deposit' or 'withdrawal'")
        return cls(str(account), _to_date(date), float(amount), d)


@dataclass(frozen=True)
class Alert:
    account: str
    direction: str
    kind: str  # "near_threshold" or "aggregation"
    transactions: tuple = field(default=())
    total: float = 0.0
    start: date = None
    end: date = None
    reason: str = ""


def is_near_threshold(amount: float, threshold: float = 10_000.0,
                      band: float = 1_000.0) -> bool:
    """True when amount falls in [threshold - band, threshold).

    Amounts at or above the threshold are *not* near-threshold: those are
    reported normally and are not evasion. Amounts below the band are ordinary.
    """
    if band < 0:
        raise ValueError("band must be non-negative")
    return (threshold - band) <= amount < threshold


def _aggregation_alerts(txns: Sequence[Transaction], threshold: float,
                        window_days: int, min_count: int) -> List[Alert]:
    """Find clusters of sub-threshold txns summing to >= threshold in a window.

    Uses a forward two-pointer scan over date-sorted transactions. Each
    qualifying maximal window is reported once; overlapping windows that share
    the same trailing transaction are deduplicated by the frozenset of members.
    """
    sub = [t for t in txns if t.amount < threshold]
    sub.sort(key=lambda t: t.date)
    alerts: List[Alert] = []
    seen = set()
    n = len(sub)
    lo = 0
    running = 0.0
    for hi in range(n):
        running += sub[hi].amount
        while (sub[hi].date - sub[lo].date).days > window_days:
            running -= sub[lo].amount
            lo += 1
        count = hi - lo + 1
        if count >= min_count and running >= threshold:
            window = tuple(sub[lo:hi + 1])
            key = frozenset(id(t) for t in window)
            if key not in seen:
                seen.add(key)
                alerts.append(Alert(
                    account=window[0].account,
                    direction=window[0].direction,
                    kind="aggregation",
                    transactions=window,
                    total=round(running, 2),
                    start=window[0].date,
                    end=window[-1].date,
                    reason=(f"{count} sub-threshold {window[0].direction}s "
                            f"totalling {round(running, 2)} within "
                            f"{window_days} day(s)"),
                ))
    return alerts


def detect_structuring(transactions: Iterable[Transaction],
                       threshold: float = 10_000.0,
                       window_days: int = 7,
                       min_count: int = 2,
                       band: float = 1_000.0,
                       flag_near_threshold: bool = True) -> List[Alert]:
    """Return structuring alerts across all accounts and directions.

    Transactions are grouped by (account, direction) before aggregation so that
    distinct accounts and deposit/withdrawal streams never bleed into each other.
    """
    txns = list(transactions)
    alerts: List[Alert] = []

    if flag_near_threshold:
        for t in txns:
            if is_near_threshold(t.amount, threshold, band):
                alerts.append(Alert(
                    account=t.account,
                    direction=t.direction,
                    kind="near_threshold",
                    transactions=(t,),
                    total=t.amount,
                    start=t.date,
                    end=t.date,
                    reason=(f"single {t.direction} of {t.amount} is within "
                            f"{band} of the {threshold} threshold"),
                ))

    groups: dict = {}
    for t in txns:
        groups.setdefault((t.account, t.direction), []).append(t)
    for key in sorted(groups):
        alerts.extend(_aggregation_alerts(
            groups[key], threshold, window_days, min_count))

    return alerts


def summarize(alerts: Sequence[Alert]) -> dict:
    """Aggregate counts and flagged accounts for reporting."""
    accounts = sorted({a.account for a in alerts})
    by_kind: dict = {}
    for a in alerts:
        by_kind[a.kind] = by_kind.get(a.kind, 0) + 1
    return {
        "total_alerts": len(alerts),
        "flagged_accounts": accounts,
        "by_kind": by_kind,
    }
