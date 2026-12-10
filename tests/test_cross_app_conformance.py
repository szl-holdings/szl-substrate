# SPDX-License-Identifier: Apache-2.0
# © 2026 Lutar, Stephen P. - SZL Holdings · ORCID 0009-0001-0110-4173 · Doctrine v11
"""Independent conformance receipts for one normative metric artifact.

The references deliberately use reversed and pairwise/Kahan accumulation instead
of copying the installed helpers. They test observable behavior, not proof of
statistical calibration or cryptographic authenticity.

DCO: Signed-off-by: Yachay <yachay@szlholdings.ai>
"""
from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import math
import sys

import pytest

from szl_substrate import szl_calibration, szl_conformal
from szl_substrate import szl_metric_contract as contract
from szl_substrate import szl_release_manifest as release

TOLERANCE = 1e-9
HELPERS = ["szl_calibration/1.0.0", "szl_conformal/1.0.0"]
METRICS = ["brier", "ece", "conformal_quantile"]
LABEL = "szl-substrate:0.1.1"


def pairwise_sum(values: list[float]) -> float:
    """Recursively divide the reversed input, then use Kahan summation."""
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    middle = len(values) // 2
    left = pairwise_sum(values[:middle])
    right = pairwise_sum(values[middle:])
    total = 0.0
    compensation = 0.0
    for value in (right, left):
        adjusted = value - compensation
        updated = total + adjusted
        compensation = (updated - total) - adjusted
        total = updated
    return total


def reference_binary_brier(confidences: list[float], correct: list[bool]) -> float | None:
    if not confidences:
        return None
    residuals = [
        (confidence - float(outcome)) ** 2
        for confidence, outcome in zip(confidences, correct)
    ]
    return round(pairwise_sum(residuals[::-1]) / len(confidences), 6)


def reference_ece(confidences: list[float], correct: list[bool]) -> float | None:
    if not confidences:
        return None
    buckets: list[list[int]] = [[] for _ in range(10)]
    for index in range(len(confidences) - 1, -1, -1):
        confidence = confidences[index]
        bucket = min(9, int(confidence * 10))
        buckets[bucket].append(index)
    weighted_errors = []
    for indexes in reversed(buckets):
        if not indexes:
            continue
        accuracy = pairwise_sum([float(correct[i]) for i in indexes]) / len(indexes)
        confidence = pairwise_sum([confidences[i] for i in indexes]) / len(indexes)
        weighted_errors.append((len(indexes) / len(confidences)) * abs(accuracy - confidence))
    return round(pairwise_sum(weighted_errors[::-1]), 6)


def reference_quantile(scores: list[float], alpha: float) -> float:
    try:
        bounded_alpha = min(0.999, max(1e-6, float(alpha)))
        ordered = sorted(float(score) for score in scores)
    except (TypeError, ValueError, OverflowError):
        return 1.0
    if any(not math.isfinite(score) or not 0.0 <= score <= 1.0 for score in ordered):
        return 1.0
    if not ordered:
        return 1.0
    rank = math.ceil((len(ordered) + 1) * (1.0 - bounded_alpha))
    if rank > len(ordered):
        return 1.0
    rank = max(1, rank)
    # Iterate from the high end, converting the ascending rank explicitly.
    return next(
        score
        for reverse_rank, score in enumerate(reversed(ordered), start=1)
        if len(ordered) - reverse_rank + 1 == rank
    )


BRIER_CASES = [
    ([0.7], [True]),
    ([1.0, 1.0, 1.0], [True, True, True]),
    ([1.0, 1.0, 1.0], [False, False, False]),
    ([0.9, 0.1], [True, False]),
    ([0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95],
     [False, False, False, False, True, True, True, False, True, True]),
    ([0.123456789, 0.987654321, 0.5, 0.333333333],
     [True, False, True, False]),
    ([], []),
]


@pytest.mark.parametrize("confidences,correct", BRIER_CASES)
def test_binary_brier_independent_reference(confidences, correct):
    actual = szl_calibration.brier_binary(confidences, correct)
    expected = reference_binary_brier(confidences, correct)
    if expected is None:
        assert actual is None
    else:
        assert actual == pytest.approx(expected, abs=TOLERANCE)


ECE_CASES = [
    ([0.8], [True]),
    ([0.4, 0.6, 0.8], [True, True, True]),
    ([1.0, 1.0, 1.0], [False, False, False]),
    ([0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
     [False, False, False, True, False, True, False, True, True, True, True]),
    ([0.11, 0.19, 0.21, 0.29, 0.51, 0.59, 0.91, 0.99],
     [True, False, True, False, True, False, True, False]),
    ([0.05, 0.05, 0.15, 0.15, 0.95, 0.95],
     [False, True, False, True, True, False]),
    ([], []),
]


@pytest.mark.parametrize("confidences,correct", ECE_CASES)
def test_ece_independent_reference(confidences, correct):
    actual = szl_calibration.expected_calibration_error(confidences, correct, n_bins=10)
    expected = reference_ece(confidences, correct)
    if expected is None:
        assert actual is None
    else:
        assert actual == pytest.approx(expected, abs=TOLERANCE)


QUANTILE_CASES = [
    ([0.2], 0.5),
    ([0.1], 0.05),
    ([0.1, 0.2, 0.3], 0.05),
    ([0.9, 0.0, 0.3, 1.0, 0.1], 0.5),
    ([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0.0),
    ([1.0, 1.0, 1.0], 1.0),
    ([0.2, 0.1, 0.4, 0.3], 0.999999),
    ([], 0.1),
]


@pytest.mark.parametrize("scores,alpha", QUANTILE_CASES)
def test_conformal_quantile_independent_reference(scores, alpha):
    actual = szl_conformal.conformal_quantile(scores, alpha)
    expected = reference_quantile(scores, alpha)
    assert actual == pytest.approx(expected, abs=TOLERANCE)


def valid_inputs():
    calibration = contract.calibration_digest(
        [0.1, 0.8, 0.95, 0.4], [False, True, True, False]
    )
    return METRICS, calibration, HELPERS, LABEL


def test_formula_and_calibration_hash_vectors():
    for name, formula in contract.NORMATIVE_FORMULAS.items():
        expected = hashlib.sha256(
            (formula + contract.METRIC_CONTRACT_VERSION).encode("utf-8")
        ).hexdigest()
        assert contract.normative_metric_digest(name) == expected

    payload = {
        "metric_contract_version": "szl-metric-contract/1.0.0",
        "pairs": [[0.1234567891, 1], [1.0, 0]],
    }
    encoded = json.dumps(
        payload, ensure_ascii=False, allow_nan=False, sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    assert contract.calibration_digest(
        [0.12345678906, 1.0], [True, False]
    ) == hashlib.sha256(encoded).hexdigest()


def test_binding_and_manifest_determinism_and_order_independence():
    names, calibration, helpers, label = valid_inputs()
    assert contract.bind_artifact_digest(names, calibration, helpers, label) == (
        contract.bind_artifact_digest(names, calibration, helpers, label)
    )
    assert contract.bind_artifact_digest(names, calibration, helpers, label) == (
        contract.bind_artifact_digest(names, calibration, list(reversed(helpers)), label)
    )
    first = release.build_manifest(names, calibration, helpers, label)
    second = release.build_manifest(names, calibration, list(reversed(helpers)), label)
    assert first["artifact_digest"] == second["artifact_digest"]
    assert list(first["metrics"]) == sorted(first["metrics"])
    assert first["helper_versions"] == sorted(helpers)
    assert release.verify_manifest(first, names, calibration, helpers, label) == {
        "valid": True, "reason": "ok"
    }


def test_distinct_calibration_inputs_produce_distinct_digests():
    first = contract.calibration_digest([0.1, 0.9], [False, True])
    second = contract.calibration_digest([0.1, 0.9], [True, True])
    assert first != second
    assert contract.bind_artifact_digest(METRICS, first, HELPERS, LABEL) != (
        contract.bind_artifact_digest(METRICS, second, HELPERS, LABEL)
    )


def test_one_hex_character_tamper_fails_with_digest_mismatch():
    names, calibration, helpers, label = valid_inputs()
    manifest = release.build_manifest(names, calibration, helpers, label)
    original = manifest["artifact_digest"]
    manifest["artifact_digest"] = ("0" if original[0] != "0" else "1") + original[1:]
    result = release.verify_manifest(manifest, names, calibration, helpers, label)
    assert result["valid"] is False
    assert "digest" in result["reason"] or "mismatch" in result["reason"]


def test_metric_version_skew_fails():
    names, calibration, helpers, label = valid_inputs()
    manifest = release.build_manifest(names, calibration, helpers, label)
    result = release.verify_manifest(
        manifest, ["brier", "ece"], calibration, helpers, label
    )
    assert result["valid"] is False
    assert result["reason"] == "metric_names_mismatch"


@pytest.mark.parametrize("key", sorted(release._REQUIRED_KEYS))
def test_missing_manifest_key_fails(key):
    names, calibration, helpers, label = valid_inputs()
    manifest = release.build_manifest(names, calibration, helpers, label)
    del manifest[key]
    assert release.verify_manifest(manifest, names, calibration, helpers, label)["valid"] is False


@pytest.mark.parametrize("bad_flag", [1, 0, "true", None])
def test_calibration_rejects_non_boolean_correctness(bad_flag):
    with pytest.raises(ValueError):
        contract.calibration_digest([0.5], [bad_flag])


@pytest.mark.parametrize(
    "confidences,correct",
    [
        ([0.5], [True, False]),
        ([-0.1], [True]),
        ([1.1], [True]),
        ([float("nan")], [True]),
        ([float("inf")], [True]),
        ([True], [True]),
        (["0.5"], [True]),
    ],
)
def test_calibration_rejects_invalid_evidence(confidences, correct):
    with pytest.raises(ValueError):
        contract.calibration_digest(confidences, correct)


def test_calibration_retains_pair_order_and_rounding():
    assert contract.calibration_digest([0.12345678901], [True]) == (
        contract.calibration_digest([0.12345678904], [True])
    )
    assert contract.calibration_digest([0.2, 0.8], [False, True]) != (
        contract.calibration_digest([0.8, 0.2], [True, False])
    )


def test_unknown_metric_name_fails_closed():
    with pytest.raises(ValueError):
        contract.normative_metric_digest("unknown")
    with pytest.raises(ValueError):
        contract.bind_artifact_digest(["unknown"], "0" * 64, HELPERS, LABEL)


@pytest.mark.parametrize(
    "garbage",
    [{}, [], None, "not a manifest", 7, {"artifact_digest": None}],
)
def test_verify_manifest_never_raises_on_garbage(garbage):
    names, calibration, helpers, label = valid_inputs()
    result = release.verify_manifest(garbage, names, calibration, helpers, label)
    assert type(result) is dict
    assert result["valid"] is False
    assert type(result["reason"]) is str


def test_verify_manifest_catches_garbage_arguments_without_raising():
    names, calibration, helpers, label = valid_inputs()
    manifest = release.build_manifest(names, calibration, helpers, label)
    for arguments in [
        (manifest, None, calibration, helpers, label),
        (manifest, names, None, helpers, label),
        (manifest, names, calibration, None, label),
        (manifest, names, calibration, helpers, None),
    ]:
        result = release.verify_manifest(*arguments)
        assert result["valid"] is False
        assert type(result["reason"]) is str


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema", 1),
        ("artifact_label", None),
        ("metric_contract_version", False),
        ("calibration_digest", 1),
        ("artifact_digest", []),
        ("helper_versions", [1]),
        ("metrics", {"brier": 1}),
    ],
)
def test_verify_manifest_rejects_non_string_types(field, value):
    names, calibration, helpers, label = valid_inputs()
    manifest = release.build_manifest(names, calibration, helpers, label)
    manifest[field] = value
    assert release.verify_manifest(manifest, names, calibration, helpers, label)["valid"] is False


def test_wrong_schema_label_helpers_and_contract_version_fail():
    names, calibration, helpers, label = valid_inputs()
    for field, value in [
        ("schema", "szl-release-manifest/0.0.0"),
        ("artifact_label", "other-artifact"),
        ("metric_contract_version", "szl-metric-contract/0.0.0"),
        ("helper_versions", ["szl_calibration/0.0.0", "szl_conformal/1.0.0"]),
    ]:
        manifest = release.build_manifest(names, calibration, helpers, label)
        manifest[field] = value
        assert release.verify_manifest(manifest, names, calibration, helpers, label)["valid"] is False


@pytest.mark.parametrize("module_name", ["szl_calibration", "szl_conformal", "szl_metric_contract", "szl_release_manifest"])
def test_two_consumers_resolve_one_module_without_vendoring(module_name):
    plain_consumers = {"szl_calibration": szl_calibration, "szl_conformal": szl_conformal,
                       "szl_metric_contract": contract, "szl_release_manifest": release}
    plain_consumer = plain_consumers[module_name]
    qualified_name = f"szl_substrate.{module_name}"
    dynamic_consumer = importlib.import_module(qualified_name)
    assert plain_consumer is dynamic_consumer
    assert plain_consumer is sys.modules[qualified_name]
    assert dynamic_consumer is sys.modules[qualified_name]
    assert plain_consumer.__name__ == qualified_name
    if module_name == "szl_release_manifest":
        assert release.bind_artifact_digest.__module__ == "szl_substrate.szl_metric_contract"
        assert release._contract is contract
    source = inspect.getsource(plain_consumer)
    assert "except ImportError" not in source
    assert "base64.b64decode" not in source
    assert "exec(" not in source
    assert "vendor_blob" not in source.lower()
    assert "_vendor_blobs" not in source


def test_three_manifest_chain_is_valid():
    names, calibration, helpers, label = valid_inputs()
    manifests = [
        release.build_manifest(names, calibration, helpers, label)
        for _ in range(3)
    ]
    assert release.verify_chain(manifests) == {"valid": True, "reason": "ok"}


def test_chain_drift_fails_closed():
    names, calibration, helpers, label = valid_inputs()
    manifest = release.build_manifest(names, calibration, helpers, label)
    drifted_label = release.build_manifest(names, calibration, helpers, "other-label")
    assert release.verify_chain([manifest, manifest, drifted_label]) == {
        "valid": False, "reason": "artifact_label_drift"
    }

    other_calibration = contract.calibration_digest([0.9], [True])
    drifted_digest = release.build_manifest(names, other_calibration, helpers, label)
    drifted_digest["artifact_label"] = label
    assert release.verify_chain([manifest, drifted_digest]) == {
        "valid": False, "reason": "artifact_digest_drift"
    }

    drifted_helpers = release.build_manifest(
        names, calibration, ["szl_calibration/2.0.0", "szl_conformal/1.0.0"], label
    )
    assert release.verify_chain([manifest, drifted_helpers])["valid"] is False


def test_chain_rejects_invalid_empty_and_garbage_without_raising():
    names, calibration, helpers, label = valid_inputs()
    manifest = release.build_manifest(names, calibration, helpers, label)
    invalid = dict(manifest)
    invalid["artifact_digest"] = "0" * 64
    for chain in [[], [manifest, invalid], [None], "garbage", None, {}]:
        result = release.verify_chain(chain)
        assert result["valid"] is False
        assert type(result["reason"]) is str
