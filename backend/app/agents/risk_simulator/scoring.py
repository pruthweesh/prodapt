"""Deterministic ordinal risk matrix and residual risk rules (no fabricated probabilities)."""

from __future__ import annotations

from typing import List

from .schemas import OrdinalLevel, RiskItem, RiskSeverity

_SEVERITY_MATRIX = {
    (OrdinalLevel.HIGH, OrdinalLevel.HIGH): RiskSeverity.CRITICAL,
    (OrdinalLevel.HIGH, OrdinalLevel.MEDIUM): RiskSeverity.HIGH,
    (OrdinalLevel.MEDIUM, OrdinalLevel.HIGH): RiskSeverity.HIGH,
    (OrdinalLevel.MEDIUM, OrdinalLevel.MEDIUM): RiskSeverity.MEDIUM,
    (OrdinalLevel.HIGH, OrdinalLevel.LOW): RiskSeverity.MEDIUM,
    (OrdinalLevel.LOW, OrdinalLevel.HIGH): RiskSeverity.MEDIUM,
    (OrdinalLevel.MEDIUM, OrdinalLevel.LOW): RiskSeverity.LOW,
    (OrdinalLevel.LOW, OrdinalLevel.MEDIUM): RiskSeverity.LOW,
    (OrdinalLevel.LOW, OrdinalLevel.LOW): RiskSeverity.LOW,
}


def compute_ordinal_severity(likelihood: OrdinalLevel, impact: OrdinalLevel) -> RiskSeverity:
    """Deterministic ordinal risk matrix without fabricating numeric probabilities."""
    if likelihood == OrdinalLevel.UNKNOWN or impact == OrdinalLevel.UNKNOWN:
        if impact == OrdinalLevel.HIGH or likelihood == OrdinalLevel.HIGH:
            return RiskSeverity.HIGH
        return RiskSeverity.MEDIUM
    return _SEVERITY_MATRIX[(likelihood, impact)]


def compute_residual_severity(initial: RiskSeverity) -> RiskSeverity:
    """Reduce severity by one ordinal step assuming mitigation is implemented."""
    if initial == RiskSeverity.CRITICAL:
        return RiskSeverity.HIGH
    if initial == RiskSeverity.HIGH:
        return RiskSeverity.MEDIUM
    return RiskSeverity.LOW


def summarize_overall_risk(risks: List[RiskItem]) -> RiskSeverity:
    if any(r.overall_severity == RiskSeverity.CRITICAL for r in risks):
        return RiskSeverity.CRITICAL
    if any(r.overall_severity == RiskSeverity.HIGH for r in risks):
        return RiskSeverity.HIGH
    if any(r.overall_severity == RiskSeverity.MEDIUM for r in risks):
        return RiskSeverity.MEDIUM
    return RiskSeverity.LOW
