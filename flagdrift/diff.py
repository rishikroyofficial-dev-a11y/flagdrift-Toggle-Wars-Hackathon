"""Pure drift-detection logic. No network and no third-party imports, so it is easy to test."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping


@dataclass(frozen=True)
class FlagValue:
    """What one environment says about one flag."""

    enabled: bool
    value: Any = None

    def label(self) -> str:
        state = "ON" if self.enabled else "OFF"
        return state if self.value is None else f"{state} ({self.value})"


# environment name -> feature name -> FlagValue
Snapshot = dict[str, dict[str, FlagValue]]


@dataclass
class Drift:
    feature: str
    values: dict[str, FlagValue | None]  # None means the flag is missing in that environment
    reasons: list[str] = field(default_factory=list)  # any of: missing, enabled, value


def _unwrap(raw: Any) -> Any:
    """Flagsmith values are usually plain, but unwrap typed dicts defensively."""
    if isinstance(raw, dict):
        for key in ("string_value", "integer_value", "boolean_value", "value"):
            if raw.get(key) is not None:
                return raw[key]
        return None
    return None if raw == "" else raw


def _feature_name(feature: Any, names: Mapping[int, str]) -> str:
    if isinstance(feature, dict):
        return feature.get("name") or str(feature.get("id"))
    return names.get(feature, str(feature))


def build_environment_flags(
    feature_states: Iterable[dict], feature_names: Mapping[int, str]
) -> dict[str, FlagValue]:
    """Turn raw feature-state rows from the Admin API into {feature name: FlagValue}.

    Identity overrides and segment overrides are skipped: we compare the environment defaults.
    """
    flags: dict[str, FlagValue] = {}
    for state in feature_states:
        if state.get("identity") or state.get("feature_segment"):
            continue
        name = _feature_name(state.get("feature"), feature_names)
        flags[name] = FlagValue(
            enabled=bool(state.get("enabled")),
            value=_unwrap(state.get("feature_state_value")),
        )
    return flags


def compute_drift(
    snapshot: Snapshot,
    ignore_values: bool = False,
    ignore_features: Iterable[str] = (),
) -> list[Drift]:
    """Return one Drift per feature whose state is not identical in every environment."""
    envs = list(snapshot)  # keep the caller's order (the CLI sorts it)
    skip = set(ignore_features)
    features = sorted({f for flags in snapshot.values() for f in flags} - skip)

    drifts: list[Drift] = []
    for feature in features:
        values = {env: snapshot[env].get(feature) for env in envs}
        present = [v for v in values.values() if v is not None]

        reasons: list[str] = []
        if len(present) < len(envs):
            reasons.append("missing")
        if len({v.enabled for v in present}) > 1:
            reasons.append("enabled")
        # Flagsmith stores values as strings, so compare as strings ("1" == 1).
        if not ignore_values and len({str(v.value) for v in present}) > 1:
            reasons.append("value")

        if reasons:
            drifts.append(Drift(feature=feature, values=values, reasons=reasons))
    return drifts


# Display order: dev -> test/qa -> staging (and unknown names) -> pre-prod -> production.
_ENV_RANKS = (("dev", 0), ("test", 1), ("qa", 1), ("stag", 2), ("pre", 3), ("prod", 4))


def environment_sort_key(name: str) -> tuple[int, str]:
    """Sort key that puts environments in a natural order instead of alphabetical."""
    lowered = name.lower()
    for keyword, rank in _ENV_RANKS:
        if keyword in lowered:
            return (rank, lowered)
    return (2, lowered)
