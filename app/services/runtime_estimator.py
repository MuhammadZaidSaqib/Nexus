"""Transparent median/EMA runtime estimator from real measured history (no ML)."""

from __future__ import annotations

import statistics
from typing import Any

from flask import current_app
from app.models import RuntimeObservation

TEMPLATE_DEFAULT_SECONDS: dict[str, float] = {
    "prime_count": 2.0,
    "matrix_multiply": 2.0,
    "sort_benchmark": 2.0,
    "hash_compute": 2.0,
    "sleep_probe": 1.0,
    "fail_probe": 1.0,
}


def estimate_runtime(
    workload_type: str,
    worker_profile: str | None = None,
    fallback_estimate: float | None = None,
) -> dict[str, Any]:
    """Estimate runtime using median or EMA of comparable successful real observations."""
    method = str(current_app.config.get("NEXUS_RUNTIME_ESTIMATOR", "median")).lower()
    alpha = float(current_app.config.get("NEXUS_RUNTIME_EMA_ALPHA", 0.3))
    min_samples = int(current_app.config.get("NEXUS_RUNTIME_MIN_SAMPLES", 3))

    query = RuntimeObservation.query.filter_by(workload_type=workload_type)
    if worker_profile:
        scoped = query.filter_by(worker_profile=worker_profile).order_by(
            RuntimeObservation.observed_at.asc()
        ).all()
    else:
        scoped = []

    samples = scoped if len(scoped) >= min_samples else query.order_by(
        RuntimeObservation.observed_at.asc()
    ).all()
    sample_values = [float(o.actual_runtime_sec) for o in samples if o.actual_runtime_sec is not None]
    sample_count = len(sample_values)

    if sample_count >= min_samples:
        if method == "ema":
            ema = sample_values[0]
            for val in sample_values[1:]:
                ema = alpha * val + (1.0 - alpha) * ema
            est = round(ema, 4)
            source = "historical_ema"
        else:
            est = round(float(statistics.median(sample_values)), 4)
            source = "historical_median"
        confidence = "medium" if sample_count >= 10 else "low"
        return {
            "estimated_sec": est,
            "sample_count": sample_count,
            "confidence": confidence,
            "source": source,
            "method": method,
        }

    if fallback_estimate is not None and fallback_estimate > 0:
        return {
            "estimated_sec": round(float(fallback_estimate), 4),
            "sample_count": sample_count,
            "confidence": "none",
            "source": "declared_estimate",
            "method": "fallback",
        }

    default_val = TEMPLATE_DEFAULT_SECONDS.get(workload_type, 5.0)
    return {
        "estimated_sec": default_val,
        "sample_count": sample_count,
        "confidence": "none",
        "source": "template_default",
        "method": "fallback",
    }


def compute_prediction_error_stats(workload_type: str | None = None) -> dict[str, Any]:
    """Compute MAE, median absolute error, and bias from real observations."""
    query = RuntimeObservation.query.filter(
        RuntimeObservation.estimated_runtime_sec.isnot(None)
    )
    if workload_type:
        query = query.filter_by(workload_type=workload_type)
    rows = query.all()
    if not rows:
        return {
            "observations": 0,
            "mae_sec": None,
            "median_ae_sec": None,
            "bias_sec": None,
            "mape_pct": None,
        }

    abs_errors = [abs(r.actual_runtime_sec - (r.estimated_runtime_sec or 0.0)) for r in rows]
    signed_errors = [(r.estimated_runtime_sec or 0.0) - r.actual_runtime_sec for r in rows]
    pct_errors = [
        (abs(r.actual_runtime_sec - (r.estimated_runtime_sec or 0.0)) / r.actual_runtime_sec) * 100.0
        for r in rows
        if r.actual_runtime_sec > 0
    ]

    return {
        "observations": len(rows),
        "mae_sec": round(sum(abs_errors) / len(abs_errors), 4),
        "median_ae_sec": round(float(statistics.median(abs_errors)), 4),
        "bias_sec": round(sum(signed_errors) / len(signed_errors), 4),
        "mape_pct": round(sum(pct_errors) / len(pct_errors), 2) if pct_errors else None,
    }
