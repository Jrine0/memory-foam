import hashlib
import os
import time
from dataclasses import dataclass
from typing import Any, Dict, List

import requests


class SorobanClientError(Exception):
    pass


@dataclass
class MemoryRecord:
    owner: str
    payload_hash: str
    payload_ref: str
    timestamp: int
    version: int
    is_public: bool


class SorobanMemoryClient:
    """HTTP wrapper for Soroban-RPC simulation + invocation.

    This module intentionally stores only hashes/references on-chain.
    """

    def __init__(self) -> None:
        self.rpc_url = os.getenv("SOROBAN_RPC_URL", "https://soroban-testnet.stellar.org").rstrip("/")
        self.network_passphrase = os.getenv("STELLAR_NETWORK_PASSPHRASE", "Test SDF Network ; September 2015")
        self.contract_id = os.getenv("SOROBAN_CONTRACT_ID", "").strip()
        if not self.contract_id:
            raise SorobanClientError("SOROBAN_CONTRACT_ID must be configured")

    def _rpc(self, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        payload = {"jsonrpc": "2.0", "id": int(time.time()), "method": method, "params": params}
        response = requests.post(self.rpc_url, json=payload, timeout=20)
        if not response.ok:
            raise SorobanClientError(f"Soroban RPC call failed: {response.status_code} {response.text}")
        data = response.json()
        if "error" in data:
            raise SorobanClientError(str(data["error"]))
        return data.get("result", {})

    def compute_hash(self, value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    # Backend persists state for UX; production should submit signed invokeHostFunction txns.
    def format_memory_record(self, owner: str, payload_ref: str, is_public: bool, version: int) -> MemoryRecord:
        return MemoryRecord(
            owner=owner,
            payload_hash=self.compute_hash(payload_ref),
            payload_ref=payload_ref,
            timestamp=int(time.time()),
            version=version,
            is_public=is_public,
        )
