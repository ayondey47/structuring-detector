import pytest

from structuring import (
    Transaction,
    is_near_threshold,
    detect_structuring,
    summarize,
)


def tx(account, date, amount, direction="deposit"):
    return Transaction.create(account, date, amount, direction)


# ---- near-threshold ---------------------------------------------------------

def test_near_threshold_inside_band():
    assert is_near_threshold(9_500, 10_000, 1_000)
    assert is_near_threshold(9_000, 10_000, 1_000)  # inclusive lower edge


def test_at_or_above_threshold_is_not_near():
    assert not is_near_threshold(10_000)
    assert not is_near_threshold(12_000)


def test_below_band_is_not_near():
    assert not is_near_threshold(8_999.99, 10_000, 1_000)


def test_negative_band_rejected():
    with pytest.raises(ValueError):
        is_near_threshold(9_500, band=-1)


# ---- transaction validation -------------------------------------------------

def test_amount_must_be_positive():
    with pytest.raises(ValueError):
        tx("A", "2026-01-01", 0)


def test_direction_validated_and_normalised():
    t = tx("A", "2026-01-01", 100, "DEPOSIT")
    assert t.direction == "deposit"
    with pytest.raises(ValueError):
        tx("A", "2026-01-01", 100, "transfer")


# ---- aggregation ------------------------------------------------------------

def test_classic_structuring_cluster_flagged():
    txns = [
        tx("A", "2026-03-01", 4_000),
        tx("A", "2026-03-02", 4_000),
        tx("A", "2026-03-03", 4_000),
    ]
    alerts = [a for a in detect_structuring(txns) if a.kind == "aggregation"]
    assert len(alerts) == 1
    assert alerts[0].total == 12_000
    assert len(alerts[0].transactions) == 3


def test_single_large_txn_not_aggregated():
    # one $12k deposit is reported normally (>= threshold), not structuring
    txns = [tx("A", "2026-03-01", 12_000)]
    alerts = [a for a in detect_structuring(txns) if a.kind == "aggregation"]
    assert alerts == []


def test_window_boundary_excludes_far_apart_txns():
    txns = [
        tx("A", "2026-03-01", 6_000),
        tx("A", "2026-03-20", 6_000),  # 19 days apart, default window 7
    ]
    alerts = [a for a in detect_structuring(txns) if a.kind == "aggregation"]
    assert alerts == []


def test_directions_do_not_combine():
    txns = [
        tx("A", "2026-03-01", 6_000, "deposit"),
        tx("A", "2026-03-01", 6_000, "withdrawal"),
    ]
    alerts = [a for a in detect_structuring(txns) if a.kind == "aggregation"]
    assert alerts == []


def test_accounts_do_not_combine():
    txns = [
        tx("A", "2026-03-01", 6_000),
        tx("B", "2026-03-01", 6_000),
    ]
    alerts = [a for a in detect_structuring(txns) if a.kind == "aggregation"]
    assert alerts == []


def test_min_count_respected():
    txns = [
        tx("A", "2026-03-01", 9_500),
        tx("A", "2026-03-02", 9_500),
    ]
    alerts = [a for a in detect_structuring(txns, min_count=3)
              if a.kind == "aggregation"]
    assert alerts == []


def test_near_threshold_can_be_disabled():
    txns = [tx("A", "2026-03-01", 9_500)]
    alerts = detect_structuring(txns, flag_near_threshold=False)
    assert alerts == []
    alerts = detect_structuring(txns, flag_near_threshold=True)
    assert any(a.kind == "near_threshold" for a in alerts)


def test_summary_counts():
    txns = [
        tx("A", "2026-03-01", 4_000),
        tx("A", "2026-03-02", 4_000),
        tx("A", "2026-03-03", 4_000),
        tx("B", "2026-03-01", 9_900),
    ]
    alerts = detect_structuring(txns)
    s = summarize(alerts)
    assert s["total_alerts"] == len(alerts)
    assert "A" in s["flagged_accounts"]
    assert "B" in s["flagged_accounts"]
    assert s["by_kind"]["aggregation"] >= 1
    assert s["by_kind"]["near_threshold"] >= 1
