# SPDX-License-Identifier: Apache-2.0
# © 2026 Lutar, Stephen P. - SZL Holdings · ORCID 0009-0001-0110-4173 · Doctrine v11
"""Normative metric identities and deterministic calibration binding.

Why
---
Consumers must resolve the same Brier, ECE, and conformal-quantile formulas from
one installed artifact. These functions bind the existing helper behavior to
stable formula, calibration, and artifact digests; they do not calculate metric
values or replace the existing implementations.

Honesty
-------
A digest proves byte-level agreement for these canonical inputs, not statistical
validity, calibration quality, file integrity, or authenticity. Calibration
pairs retain input order and are rounded only as specified. Invalid evidence is
rejected rather than clamped, coerced, or discarded. No time or random value is
included in a digest.

DCO: Signed-off-by: Yachay <yachay@szlholdings.ai>
"""
from __future__ import annotations

import hashlib
import json
import math

METRIC_CONTRACT_VERSION = "szl-metric-contract/1.0.0"

NORMATIVE_FORMULAS = {
    "brier": "Brier=(1/N)*sum((p_i-y_i)^2)",
    "ece": "ECE=sum_b((n_b/N)*abs(acc_b-conf_b))",
    "conformal_quantile": "q_hat=order_statistic(ceil((n+1)*(1-alpha)))",
}

__all__ = [
    "METRIC_CONTRACT_VERSION",
    "NORMATIVE_FORMULAS",
    "normative_metric_digest",
    "calibration_digest",
    "bind_artifact_digest",
]


def _canonical_json(value: object) -> str:
    """Return one UTF-8-ready JSON representation with no incidental spacing."""
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _string_items(values: object, field: str) -> list[str]:
    """Materialize and validate strings without accepting a mapping or scalar."""
    if isinstance(values, (str, bytes, bytearray, dict)):
        raise ValueError(f"{field} must be an iterable of strings")
    try:
        items = list(values)  # type: ignore[arg-type]
    except Exception as error:
        raise ValueError(f"{field} must be an iterable of strings") from error
    if any(type(item) is not str for item in items):
        raise ValueError(f"{field} must contain only strings")
    return items


def _digest_hex(value: object) -> str:
    if type(value) is not str or len(value) != 64:
        raise ValueError("digest must be 64 lowercase hexadecimal characters")
    if any(character not in "0123456789abcdef" for character in value):
        raise ValueError("digest must be 64 lowercase hexadecimal characters")
    return value


def normative_metric_digest(name: str) -> str:
    """Hash one exact formula string followed by the contract version.

    Unknown names fail closed with ValueError. The formula text is normative;
    implementations may use different accumulation strategies.
    """
    if type(name) is not str or name not in NORMATIVE_FORMULAS:
        raise ValueError("unknown normative metric name")
    return _sha256_text(NORMATIVE_FORMULAS[name] + METRIC_CONTRACT_VERSION)


def calibration_digest(confidences: object, correct: object) -> str:
    """Hash canonical JSON pairs of rounded confidence and strict boolean outcome.

    Confidences must be real finite ints or floats in [0, 1], excluding booleans.
    Outcomes must have type bool, so integers 0 and 1 are not accepted. Length,
    type, range, and finiteness violations raise ValueError.
    """
    try:
        confidence_items = list(confidences)  # type: ignore[arg-type]
        outcome_items = list(correct)  # type: ignore[arg-type]
    except Exception as error:
        raise ValueError("confidences and correct must be iterable") from error
    if len(confidence_items) != len(outcome_items):
        raise ValueError("confidence and outcome counts must match")

    pairs: list[list[object]] = []
    for confidence, outcome in zip(confidence_items, outcome_items):
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            raise ValueError("confidence must be a finite number in [0, 1]")
        try:
            probability = float(confidence)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError("confidence must be a finite number in [0, 1]") from error
        if not math.isfinite(probability) or not 0.0 <= probability <= 1.0:
            raise ValueError("confidence must be a finite number in [0, 1]")
        if type(outcome) is not bool:
            raise ValueError("correctness must be strictly boolean")
        pairs.append([round(probability, 10), 1 if outcome else 0])

    payload = {
        "metric_contract_version": METRIC_CONTRACT_VERSION,
        "pairs": pairs,
    }
    return _sha256_text(_canonical_json(payload))


def bind_artifact_digest(
    metric_names: object,
    calibration_digest_hex: object,
    helper_versions: object,
    artifact_label: object,
) -> str:
    """Bind sorted metric identities, calibration, helpers, and artifact label.

    Metric and helper input order cannot affect the result. Duplicate metric
    names and malformed digests are rejected to avoid ambiguous manifests.
    """
    names = _string_items(metric_names, "metric_names")
    if len(set(names)) != len(names):
        raise ValueError("metric_names must not contain duplicates")
    for name in names:
        normative_metric_digest(name)
    helpers = sorted(_string_items(helper_versions, "helper_versions"))
    calibration = _digest_hex(calibration_digest_hex)
    if type(artifact_label) is not str:
        raise ValueError("artifact_label must be a string")

    metrics = [
        [name, normative_metric_digest(name)]
        for name in sorted(names)
    ]
    payload = {
        "metric_contract_version": METRIC_CONTRACT_VERSION,
        "metrics": metrics,
        "calibration_digest": calibration,
        "helper_versions": helpers,
        "artifact_label": artifact_label,
    }
    return _sha256_text(_canonical_json(payload))
