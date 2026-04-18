import hashlib
import os
import time
from typing import Any, Dict, List, Optional

import requests
from nacl.signing import SigningKey


class AptosClientError(Exception):
    pass


class AptosRewardsClient:
    def __init__(self) -> None:
        self.node_url = os.getenv("APTOS_NODE_URL", "https://fullnode.devnet.aptoslabs.com/v1").rstrip("/")
        self.module_address = os.getenv("APTOS_MODULE_ADDRESS", "0xCAFE")
        self.module_name = os.getenv("APTOS_MODULE_NAME", "recycle_me")
        self.admin_address = os.getenv("APTOS_ADMIN_ADDRESS", "").strip()
        private_key_hex = os.getenv("APTOS_ADMIN_PRIVATE_KEY_HEX", "").strip().removeprefix("0x")

        if not self.admin_address or not private_key_hex:
            raise AptosClientError(
                "APTOS_ADMIN_ADDRESS and APTOS_ADMIN_PRIVATE_KEY_HEX must be configured"
            )

        self._signing_key = SigningKey(bytes.fromhex(private_key_hex))
        self._public_key_hex = self._signing_key.verify_key.encode().hex()

    def _get(self, path: str) -> Dict[str, Any]:
        response = requests.get(f"{self.node_url}{path}", timeout=12)
        if not response.ok:
            raise AptosClientError(f"Aptos GET {path} failed: {response.status_code} {response.text}")
        return response.json()

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        response = requests.post(f"{self.node_url}{path}", json=payload, timeout=20)
        if not response.ok:
            raise AptosClientError(f"Aptos POST {path} failed: {response.status_code} {response.text}")
        return response.json()

    def _chain_id(self) -> int:
        ledger = self._get("")
        return int(ledger["chain_id"])

    def _sequence_number(self, address: str) -> int:
        account = self._get(f"/accounts/{address}")
        return int(account["sequence_number"])

    def _entry_function_payload(self, function_name: str, arguments: List[Any]) -> Dict[str, Any]:
        return {
            "type": "entry_function_payload",
            "function": f"{self.module_address}::{self.module_name}::{function_name}",
            "type_arguments": [],
            "arguments": arguments,
        }

    def _submit_entry_function(self, function_name: str, arguments: List[Any]) -> str:
        now = int(time.time())
        raw_txn = {
            "sender": self.admin_address,
            "sequence_number": str(self._sequence_number(self.admin_address)),
            "max_gas_amount": "5000",
            "gas_unit_price": "100",
            "expiration_timestamp_secs": str(now + 300),
            "chain_id": self._chain_id(),
            "payload": self._entry_function_payload(function_name, arguments),
        }

        encoded = requests.post(
            f"{self.node_url}/transactions/encode_submission", json=raw_txn, timeout=20
        )
        if not encoded.ok:
            raise AptosClientError(
                f"Aptos encode_submission failed: {encoded.status_code} {encoded.text}"
            )

        encoded_hex = encoded.text.strip().strip('"').removeprefix("0x")
        signature = self._signing_key.sign(bytes.fromhex(encoded_hex)).signature.hex()

        submit_payload = {
            **raw_txn,
            "signature": {
                "type": "ed25519_signature",
                "public_key": f"0x{self._public_key_hex}",
                "signature": f"0x{signature}",
            },
        }

        submitted = self._post("/transactions", submit_payload)
        return submitted["hash"]

    def register_user(self, user_address: str) -> str:
        return self._submit_entry_function("register_user", [user_address])

    def submit_recycling_proof(
        self,
        user_address: str,
        barcode_hash_hex: str,
        image_hash_hex: str,
        points: int,
    ) -> str:
        return self._submit_entry_function(
            "submit_recycling_proof",
            [
                user_address,
                f"0x{barcode_hash_hex}",
                f"0x{image_hash_hex}",
                str(points),
            ],
        )

    def distribute_daily_rewards(self) -> str:
        return self._submit_entry_function("distribute_daily_rewards", [])

    def view_u64(self, function_name: str, args: List[Any]) -> int:
        payload = {
            "function": f"{self.module_address}::{self.module_name}::{function_name}",
            "type_arguments": [],
            "arguments": args,
        }
        response = self._post("/view", payload)
        if not response:
            return 0
        return int(response[0])

    def user_snapshot(self, user_address: str) -> Dict[str, int]:
        points_today = self.view_u64(
            "get_user_points_today", [self.admin_address, user_address]
        )
        rewards_lifetime = self.view_u64(
            "get_user_rewards_lifetime", [self.admin_address, user_address]
        )
        total_points_lifetime = self.view_u64(
            "get_user_total_points_lifetime", [self.admin_address, user_address]
        )
        return {
            "points_today": points_today,
            "rewards_lifetime": rewards_lifetime,
            "total_points_lifetime": total_points_lifetime,
        }

    def reward_pool(self) -> int:
        return self.view_u64("get_reward_pool", [self.admin_address])

    def get_distribution_events(self, limit: int = 20) -> List[Dict[str, Any]]:
        primary_path = (
            f"/accounts/{self.admin_address}/events/"
            f"{self.module_address}::daily_rewards::RewardsState/daily_reward_distributed"
            f"?limit={limit}"
        )
        legacy_path = (
            f"/accounts/{self.admin_address}/events/"
            f"{self.module_address}::{self.module_name}::AppState/daily_reward_distributed"
            f"?limit={limit}"
        )
        try:
            response = requests.get(f"{self.node_url}{primary_path}", timeout=12)
            if not response.ok:
                # Backward-compatible fallback if an older module layout is deployed.
                response = requests.get(f"{self.node_url}{legacy_path}", timeout=12)
                if not response.ok:
                    return []
            data = response.json()
            return data if isinstance(data, list) else []
        except requests.RequestException:
            return []


def hash_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
