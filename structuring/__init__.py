"""Detect transaction structuring (smurfing) designed to evade CTR reporting.

Pure-stdlib AML heuristics: near-threshold detection and sliding-window
aggregation of sub-threshold cash transactions on the same account/direction.
"""
from .detector import (
    Transaction,
    Alert,
    is_near_threshold,
    detect_structuring,
    summarize,
)

__all__ = [
    "Transaction",
    "Alert",
    "is_near_threshold",
    "detect_structuring",
    "summarize",
]
