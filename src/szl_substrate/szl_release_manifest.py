# SPDX-License-Identifier: Apache-2.0
# © 2026 Lutar, Stephen P. - SZL Holdings · ORCID 0009-0001-0110-4173 · Doctrine v11
"""Deterministic, propose-only release manifests for normative metric binding.

Why
---
A release envelope gives independent consumers one explicit identity for the
metric contract, calibration evidence, helper versions, and artifact label.
Verification recomputes the digest from supplied inputs rather than trusting a
stored value. Chain verification additionally rejects unresolved drift.

Honesty
-------
These are integrity and consistency checks, not signatures or key-based proof of
origin. A valid self-consistent manifest does not establish that artifact_label
names a real file, that a file has the claimed bytes, or that calibration evidence
is accurate. Callers must still authenticate the installed artifact. No digest
input contains a timestamp, random nonce, or unordered mapping traversal.

DCO: Signed-off-by: Yachay <yachay@szlholdings.ai>
"""
from __future__ import annotations

import importlib

_contract = importlib.import_module(
    f"{__package__}.szl_metric_contract" if __package__ else "szl_metric_contract"
)
METRIC_CONTRACT_VERSION = _contract.METRIC_CONTRACT_VERSION
bind_artifact_digest = _contract.bind_artifact_digest
normative_metric_digest = _contract.normative_metric_digest

MANIFEST_SCHEMA = "szl-release-manifest/1.0.0"

_REQUIRED_KEYS = {
    "schema",
    "artifact_label",
    "metric_contract_version",
    "metrics",
    "calibration_digest",
    "helper_versions",
    "artifact_digest",
}

__all__ = [
    "MANIFEST_SCHEMA",
    "build_manifest",
    "verify_manifest",
    "verify_chain",
]


def _result(valid: bool, reason: str) -> dict[str, object]:
    return {"valid": valid, "reason": reason}


def build_manifest(
    metric_names: object,
    calibration_digest_hex: object,
    helper_versions: object,
    artifact_label: object,
) -> dict:
    """Build a canonical manifest with sorted metrics and helper versions.

    The artifact digest is computed from the same validated inputs. No fabricated
    observations, helper versions, or artifact identifiers are introduced.
    """
    if isinstance(metric_names, (str, bytes, bytearray, dict)):
        raise ValueError("metric_names must be an iterable of metric strings")
    try:
        names = list(metric_names)  # type: ignore[arg-type]
    except Exception as error:
        raise ValueError("metric_names must be iterable") from error
    if any(type(name) is not str for name in names):
        raise ValueError("metric_names must contain only strings")
    if isinstance(helper_versions, (str, bytes, bytearray, dict)):
        raise ValueError("helper_versions must be an iterable of version strings")
    try:
        helpers = list(helper_versions)  # type: ignore[arg-type]
    except Exception as error:
        raise ValueError("helper_versions must be iterable") from error
    if any(type(version) is not str for version in helpers):
        raise ValueError("helper_versions must contain only strings")
    if type(calibration_digest_hex) is not str:
        raise ValueError("calibration_digest must be a string")
    if type(artifact_label) is not str:
        raise ValueError("artifact_label must be a string")

    metrics = {
        name: normative_metric_digest(name)
        for name in sorted(names)
    }
    # Binding performs duplicate, digest, label, and helper validation.
    artifact_digest = bind_artifact_digest(
        names,
        calibration_digest_hex,
        helpers,
        artifact_label,
    )
    return {
        "schema": MANIFEST_SCHEMA,
        "artifact_label": artifact_label,
        "metric_contract_version": METRIC_CONTRACT_VERSION,
        "metrics": metrics,
        "calibration_digest": calibration_digest_hex,
        "helper_versions": sorted(helpers),
        "artifact_digest": artifact_digest,
    }


def verify_manifest(
    manifest: object,
    metric_names: object,
    calibration_digest_hex: object,
    helper_versions: object,
    artifact_label: object,
) -> dict[str, object]:
    """Fail closed unless the envelope and all supplied inputs agree.

    This function never propagates an exception. The expected artifact digest is
    recomputed from the supplied inputs and compared with the stored digest.
    """
    try:
        if not isinstance(manifest, dict):
            return _result(False, "malformed_envelope")
        if set(manifest) != _REQUIRED_KEYS:
            return _result(False, "malformed_envelope")
        if any(type(key) is not str for key in manifest):
            return _result(False, "malformed_envelope")

        string_fields = (
            "schema",
            "artifact_label",
            "metric_contract_version",
            "calibration_digest",
            "artifact_digest",
        )
        if any(type(manifest[field]) is not str for field in string_fields):
            return _result(False, "non_string_types")
        if not isinstance(manifest["metrics"], dict):
            return _result(False, "malformed_envelope")
        if any(
            type(name) is not str or type(digest) is not str
            for name, digest in manifest["metrics"].items()
        ):
            return _result(False, "non_string_types")
        helpers = manifest["helper_versions"]
        if not isinstance(helpers, (list, tuple)):
            return _result(False, "malformed_envelope")
        if any(type(version) is not str for version in helpers):
            return _result(False, "non_string_types")

        if manifest["schema"] != MANIFEST_SCHEMA:
            return _result(False, "schema_mismatch")
        if manifest["metric_contract_version"] != METRIC_CONTRACT_VERSION:
            return _result(False, "metric_contract_version_mismatch")
        if type(artifact_label) is not str:
            return _result(False, "non_string_types")
        if manifest["artifact_label"] != artifact_label:
            return _result(False, "artifact_label_mismatch")

        names = list(metric_names)  # type: ignore[arg-type]
        if any(type(name) is not str for name in names):
            return _result(False, "non_string_types")
        if sorted(names) != sorted(manifest["metrics"]):
            return _result(False, "metric_names_mismatch")
        if len(names) != len(set(names)):
            return _result(False, "metric_names_mismatch")

        if type(calibration_digest_hex) is not str:
            return _result(False, "non_string_types")
        if manifest["calibration_digest"] != calibration_digest_hex:
            return _result(False, "calibration_digest_mismatch")
        expected_helpers = list(helper_versions)  # type: ignore[arg-type]
        if any(type(version) is not str for version in expected_helpers):
            return _result(False, "non_string_types")
        if sorted(expected_helpers) != sorted(helpers):
            return _result(False, "helper_versions_mismatch")

        expected_metrics = {
            name: normative_metric_digest(name)
            for name in sorted(names)
        }
        if manifest["metrics"] != expected_metrics:
            return _result(False, "metric_digest_mismatch")
        if helpers != sorted(helpers):
            return _result(False, "malformed_envelope")

        expected_digest = bind_artifact_digest(
            names,
            calibration_digest_hex,
            expected_helpers,
            artifact_label,
        )
        if manifest["artifact_digest"] != expected_digest:
            return _result(False, "artifact_digest_mismatch")
        return _result(True, "ok")
    except Exception:
        return _result(False, "internal_error")


def verify_chain(manifests: object) -> dict[str, object]:
    """Validate a non-empty chain as one artifact claim with no drift.

    Each manifest is checked against its own declared inputs, then every entry
    must retain the first entry's artifact label, artifact digest, and sorted
    helper versions. This does not authenticate externally supplied evidence.
    """
    try:
        if not isinstance(manifests, (list, tuple)) or not manifests:
            return _result(False, "empty_or_malformed_chain")

        first = manifests[0]
        if not isinstance(first, dict):
            return _result(False, "malformed_envelope")
        try:
            first_label = first["artifact_label"]
            first_digest = first["artifact_digest"]
            first_helpers = first["helper_versions"]
        except (KeyError, TypeError):
            return _result(False, "malformed_envelope")

        for manifest in manifests:
            if not isinstance(manifest, dict):
                return _result(False, "malformed_envelope")
            result = verify_manifest(
                manifest,
                list(manifest.get("metrics", {})),
                manifest.get("calibration_digest"),
                manifest.get("helper_versions"),
                manifest.get("artifact_label"),
            )
            if not result["valid"]:
                return result
            if manifest["artifact_label"] != first_label:
                return _result(False, "artifact_label_drift")
            if manifest["artifact_digest"] != first_digest:
                return _result(False, "artifact_digest_drift")
            if manifest["helper_versions"] != first_helpers:
                return _result(False, "helper_versions_drift")
        return _result(True, "ok")
    except Exception:
        return _result(False, "internal_error")
