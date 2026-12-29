"""Typed, read-only view of the data subnet-doctor reasons over.

Three payloads matter: a metagraph snapshot, the subnet's hyperparameters, and
the cost-to-participate report. All three arrive as JSON from a data source; this
module only parses and validates them. Nothing here can write to a chain.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Sequence

#: Version of the *tool's* JSON output contract, not of the upstream API.
SCHEMA_VERSION = 1


class DoctorError(Exception):
    """An error that reaches the user as one sentence, never as a traceback."""

    code = "error"

    def __init__(self, sentence: str, *, hint: Optional[str] = None) -> None:
        super().__init__(sentence)
        self.sentence = sentence
        self.hint = hint


class NoSnapshot(DoctorError):
    """The endpoint answered, but there is no snapshot for that netuid."""

    code = "no-snapshot"


class BadPayload(DoctorError):
    """The endpoint answered with something that is not the payload we asked for."""

    code = "bad-payload"


class EndpointUnreachable(DoctorError):
    code = "unreachable"


class RateLimited(DoctorError):
    code = "rate-limited"


def _num(value: Any, default: float = 0.0) -> float:
    """Coerce a JSON number, string number, or null into a float."""
    if value is None:
        return default
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return default
    return default


def _opt_num(value: Any) -> Optional[float]:
    if value is None:
        return None
    return _num(value)


def _opt_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


@dataclass(frozen=True)
class Neuron:
    """One UID on a subnet, exactly as the snapshot reports it."""

    uid: int
    hotkey: str
    coldkey: str
    active: bool
    validator_permit: bool
    rank: Optional[float]
    trust: float
    validator_trust: float
    consensus: float
    incentive: float
    dividends: float
    emission_tao: float
    stake_tao: float
    voting_weight: float
    registered_at_block: Optional[int]
    is_immunity_period: bool
    is_burn_uid: bool
    take: Optional[float]
    axon: Optional[str]

    @classmethod
    def from_json(cls, row: Mapping[str, Any]) -> "Neuron":
        return cls(
            uid=int(row.get("uid", -1)),
            hotkey=str(row.get("hotkey") or ""),
            coldkey=str(row.get("coldkey") or ""),
            active=_bool(row.get("active")),
            validator_permit=_bool(row.get("validator_permit")),
            rank=_opt_num(row.get("rank")),
            trust=_num(row.get("trust")),
            validator_trust=_num(row.get("validator_trust")),
            consensus=_num(row.get("consensus")),
            incentive=_num(row.get("incentive")),
            dividends=_num(row.get("dividends")),
            emission_tao=_num(row.get("emission_tao")),
            stake_tao=_num(row.get("stake_tao")),
            voting_weight=_num(row.get("voting_weight")),
            registered_at_block=_opt_int(row.get("registered_at_block")),
            is_immunity_period=_bool(row.get("is_immunity_period")),
            is_burn_uid=_bool(row.get("is_burn_uid")),
            take=_opt_num(row.get("take")),
            axon=row.get("axon") if isinstance(row.get("axon"), str) else None,
        )


@dataclass(frozen=True)
class Snapshot:
    """A metagraph snapshot: what the subnet looked like at one block."""

    netuid: int
    captured_at: Optional[str]
    block_number: Optional[int]
    neurons: Sequence[Neuron]
    source: str
    contract_version: Optional[str] = None

    @property
    def neuron_count(self) -> int:
        return len(self.neurons)

    def earning(self) -> list[Neuron]:
        """Neurons that were paid incentive in this snapshot."""
        return [n for n in self.neurons if n.incentive > 0]

    def with_permit(self) -> list[Neuron]:
        return [n for n in self.neurons if n.validator_permit]

    def incentive_total(self) -> float:
        return sum(n.incentive for n in self.neurons)

    def dividends_total(self) -> float:
        return sum(n.dividends for n in self.neurons)

    def emission_total(self) -> float:
        return sum(n.emission_tao for n in self.neurons)


@dataclass(frozen=True)
class Hyperparameters:
    """The subnet's current hyperparameters, plus a few subnet-level settings."""

    netuid: int
    values: Mapping[str, Any]
    captured_at: Optional[str] = None
    block_number: Optional[int] = None

    def get(self, key: str, default: Any = None) -> Any:
        return self.values.get(key, default)

    def number(self, key: str) -> Optional[float]:
        return _opt_num(self.values.get(key))

    def flag(self, key: str) -> Optional[bool]:
        if key not in self.values or self.values[key] is None:
            return None
        return _bool(self.values[key])


@dataclass(frozen=True)
class CostToParticipate:
    """What it costs to enter, and what entrants actually earn."""

    netuid: int
    registration_cost_tao: Optional[float]
    validator_permit_floor_tao: Optional[float]
    validator_earning_floor_tao: Optional[float]
    miner_uid_count: Optional[int]
    zero_emission_pct: Optional[float]
    never_earned_count: Optional[int]
    median_earning_days: Optional[float]
    days_covered: Optional[int]

    @classmethod
    def from_json(cls, payload: Mapping[str, Any]) -> "CostToParticipate":
        entry = payload.get("entry_cost") or {}
        earnings = payload.get("earnings") or {}
        return cls(
            netuid=int(payload.get("netuid", -1)),
            registration_cost_tao=_opt_num(entry.get("registration_cost_tao")),
            validator_permit_floor_tao=_opt_num(entry.get("validator_permit_floor_tao")),
            validator_earning_floor_tao=_opt_num(entry.get("validator_earning_floor_tao")),
            miner_uid_count=_opt_int(earnings.get("miner_uid_count")),
            zero_emission_pct=_opt_num(earnings.get("zero_emission_pct")),
            never_earned_count=_opt_int(earnings.get("never_earned_count")),
            median_earning_days=_opt_num(earnings.get("median_earning_days")),
            days_covered=_opt_int(earnings.get("days_covered")),
        )


@dataclass(frozen=True)
class WeightSimilarity:
    """How alike the validators' weight vectors are on this subnet."""

    netuid: int
    validator_count: int
    pair_count: int
    near_identical_pairs: int
    near_identical_share: float
    mean_cosine: Optional[float]
    median_cosine: Optional[float]
    threshold: float
    captured_at: Optional[str] = None

    @classmethod
    def from_json(cls, payload: Mapping[str, Any]) -> "WeightSimilarity":
        summary = payload.get("summary") or {}
        return cls(
            netuid=int(payload.get("netuid", -1)),
            validator_count=int(payload.get("validator_count") or 0),
            pair_count=int(payload.get("pair_count") or 0),
            near_identical_pairs=int(summary.get("near_identical_pairs") or 0),
            near_identical_share=_num(summary.get("near_identical_share")),
            mean_cosine=_opt_num(summary.get("mean_cosine")),
            median_cosine=_opt_num(summary.get("median_cosine")),
            threshold=_num(payload.get("near_identical_threshold"), 0.99),
            captured_at=payload.get("captured_at"),
        )


def unwrap(payload: Any) -> tuple[Mapping[str, Any], Mapping[str, Any]]:
    """Return (data, meta) from either the enveloped or the flat API shape.

    The upstream API wraps payloads as ``{"ok": true, "data": {...}, "meta": {...}}``
    but has also answered with the bare object. Both are accepted so a shape
    change upstream does not break a run.
    """
    if not isinstance(payload, Mapping):
        raise BadPayload(
            "the endpoint answered with something that is not a JSON object",
            hint="check --endpoint, or use --source file with a saved snapshot",
        )
    data = payload.get("data")
    if isinstance(data, Mapping):
        meta = payload.get("meta")
        return data, meta if isinstance(meta, Mapping) else {}
    return payload, {}


def parse_snapshot(payload: Any, *, requested_netuid: int, source: str) -> Snapshot:
    """Parse a metagraph payload, or raise a sentence explaining why it cannot be used.

    An unknown netuid is not an HTTP error upstream: the API answers 200 with an
    empty neuron list and a null ``captured_at``. So the payload decides, never the
    status code.
    """
    data, meta = unwrap(payload)
    neurons_raw = data.get("neurons")
    captured_at = data.get("captured_at")
    reported_netuid = data.get("netuid", requested_netuid)

    if not isinstance(neurons_raw, list):
        raise BadPayload(
            "the metagraph payload has no neuron list",
            hint="the endpoint may not be a metagraph API; check --endpoint",
        )

    if not neurons_raw or captured_at is None:
        raise NoSnapshot(
            f"no snapshot for netuid {reported_netuid}; it may not exist or may be new",
            hint="try another netuid, or check the subnet list at /api/v1/subnets",
        )

    neurons = []
    for row in neurons_raw:
        if not isinstance(row, Mapping):
            raise BadPayload("the metagraph payload contains a neuron that is not an object")
        neurons.append(Neuron.from_json(row))

    return Snapshot(
        netuid=int(reported_netuid),
        captured_at=str(captured_at),
        block_number=_opt_int(data.get("block_number")),
        neurons=neurons,
        source=source,
        contract_version=str(meta.get("contract_version")) if meta.get("contract_version") else None,
    )


def parse_hyperparameters(payload: Any) -> Hyperparameters:
    data, _ = unwrap(payload)
    values = data.get("hyperparameters")
    if not isinstance(values, Mapping):
        raise BadPayload("the hyperparameter payload has no hyperparameters object")
    return Hyperparameters(
        netuid=int(data.get("netuid", -1)),
        values=dict(values),
        captured_at=data.get("captured_at"),
        block_number=_opt_int(data.get("block_number")),
    )


def parse_cost(payload: Any) -> CostToParticipate:
    data, _ = unwrap(payload)
    return CostToParticipate.from_json(data)


def parse_similarity(payload: Any) -> WeightSimilarity:
    data, _ = unwrap(payload)
    return WeightSimilarity.from_json(data)
