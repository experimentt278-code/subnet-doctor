"""Data sources.

Two work today: the keyless Metagraphed HTTP API (default, no key, no node) and a
local directory of recorded JSON snapshots (offline, and what the tests use).

Adding a third source means implementing the four methods below and nothing else.
"""

from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request
from typing import Any, Mapping, Optional

from .model import (
    BadPayload,
    CostToParticipate,
    DoctorError,
    EndpointUnreachable,
    Hyperparameters,
    NoSnapshot,
    RateLimited,
    Snapshot,
    WeightSimilarity,
    parse_cost,
    parse_hyperparameters,
    parse_similarity,
    parse_snapshot,
)

DEFAULT_ENDPOINT = "https://api.metagraph.sh"
USER_AGENT = "subnet-doctor/0.1 (+https://github.com/experimentt278-code/subnet-doctor)"


class Source:
    """What a data source has to provide. Four reads, all of them read-only."""

    name = "source"

    def metagraph(self, netuid: int) -> Snapshot:  # pragma: no cover - interface
        raise NotImplementedError

    def hyperparameters(self, netuid: int) -> Optional[Hyperparameters]:  # pragma: no cover
        return None

    def cost_to_participate(self, netuid: int) -> Optional[CostToParticipate]:  # pragma: no cover
        return None

    def weight_similarity(self, netuid: int) -> Optional[WeightSimilarity]:  # pragma: no cover
        return None


class MetagraphedSource(Source):
    """The keyless Metagraphed REST API: no key, no node, no wallet."""

    name = "metagraphed"

    def __init__(self, endpoint: str = DEFAULT_ENDPOINT, timeout: float = 20.0) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.timeout = timeout

    # -- transport -------------------------------------------------------
    def _get(self, path: str) -> Any:
        url = f"{self.endpoint}{path}"
        request = urllib.request.Request(url, headers={"accept": "application/json", "user-agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                retry = exc.headers.get("retry-after") if exc.headers else None
                wait = f"retry after {retry} seconds" if retry else "wait a moment"
                raise RateLimited(
                    f"the endpoint is rate limiting this run (HTTP 429); {wait}",
                    hint="the free tier allows 500 requests a minute; a diagnosis uses three",
                ) from None
            raise BadPayload(
                f"the endpoint answered HTTP {exc.code} for {path}",
                hint="check --endpoint, or try again in a minute",
            ) from None
        except (urllib.error.URLError, socket.timeout, TimeoutError) as exc:
            reason = getattr(exc, "reason", exc)
            raise EndpointUnreachable(
                f"could not reach {self.endpoint} ({reason})",
                hint="check the URL or your connection, or use --source file with a saved snapshot",
            ) from None

        try:
            return json.loads(body)
        except ValueError:
            raise BadPayload(
                f"the endpoint answered with something that is not JSON for {path}",
                hint="check --endpoint; a proxy or captive portal may be answering",
            ) from None

    # -- reads -----------------------------------------------------------
    def metagraph(self, netuid: int) -> Snapshot:
        payload = self._get(f"/api/v1/subnets/{netuid}/metagraph")
        return parse_snapshot(payload, requested_netuid=netuid, source=self.name)

    def hyperparameters(self, netuid: int) -> Optional[Hyperparameters]:
        try:
            return parse_hyperparameters(self._get(f"/api/v1/subnets/{netuid}/hyperparameters"))
        except DoctorError:
            return None

    def cost_to_participate(self, netuid: int) -> Optional[CostToParticipate]:
        try:
            return parse_cost(self._get(f"/api/v1/subnets/{netuid}/cost-to-participate"))
        except DoctorError:
            return None

    def weight_similarity(self, netuid: int) -> Optional[WeightSimilarity]:
        try:
            return parse_similarity(self._get(f"/api/v1/subnets/{netuid}/weights/similarity"))
        except DoctorError:
            return None


class FileSource(Source):
    """Recorded snapshots from a directory.

    Files are named ``metagraph-<netuid>.json``, ``hyperparameters-<netuid>.json``,
    ``cost-<netuid>.json`` and ``similarity-<netuid>.json``. A single metagraph
    file can be passed instead; the enrichments are then simply absent.
    """

    name = "file"

    def __init__(self, path: str) -> None:
        self.path = os.path.abspath(path)

    def _load(self, prefix: str, netuid: int) -> Optional[Any]:
        if os.path.isfile(self.path):
            candidates = [self.path] if prefix == "metagraph" else []
        else:
            candidates = [os.path.join(self.path, f"{prefix}-{netuid}.json")]
        for candidate in candidates:
            if os.path.exists(candidate):
                with open(candidate, "r", encoding="utf-8") as handle:
                    return json.load(handle)
        return None

    def metagraph(self, netuid: int) -> Snapshot:
        payload = self._load("metagraph", netuid)
        if payload is None:
            raise NoSnapshot(
                f"no recorded snapshot for netuid {netuid} in {self.path}",
                hint="pass --file with a metagraph JSON file, or a directory containing metagraph-<netuid>.json",
            )
        return parse_snapshot(payload, requested_netuid=netuid, source=self.name)

    def hyperparameters(self, netuid: int) -> Optional[Hyperparameters]:
        payload = self._load("hyperparameters", netuid)
        return parse_hyperparameters(payload) if payload is not None else None

    def cost_to_participate(self, netuid: int) -> Optional[CostToParticipate]:
        payload = self._load("cost", netuid)
        return parse_cost(payload) if payload is not None else None

    def weight_similarity(self, netuid: int) -> Optional[WeightSimilarity]:
        payload = self._load("similarity", netuid)
        return parse_similarity(payload) if payload is not None else None


def build_source(name: str, *, endpoint: str = DEFAULT_ENDPOINT, path: Optional[str] = None, timeout: float = 20.0) -> Source:
    if name == "metagraphed":
        return MetagraphedSource(endpoint=endpoint, timeout=timeout)
    if name == "file":
        if not path:
            raise DoctorError("--source file needs --file with a snapshot path")
        return FileSource(path)
    raise DoctorError(
        f"unknown source {name!r}",
        hint="available sources: metagraphed (default), file",
    )
