#!/usr/bin/env python3

import hashlib
import os
import secrets
from datetime import datetime
from typing import Dict

import requests
from flask import Flask, jsonify, request
from flask_cors import CORS

from aptos_client import AptosClientError, AptosRewardsClient, hash_hex

app = Flask(__name__)
CORS(app)

# Lightweight auth storage for demo/dev. Swap with a database in production.
USERS: Dict[str, Dict[str, str]] = {}


def fetch_product(barcode_id: str):
    url = f"https://world.openfoodfacts.org/api/v2/product/{barcode_id}.json"
    resp = requests.get(url, timeout=8)
    if resp.status_code != 200:
        return None
    data = resp.json()
    if data.get("status") == 1:
        return data.get("product", {})
    return None


def fetch_packaging_score(product: dict) -> int:
    score = product.get("ecoscore_data", {}).get("adjustments", {}).get("packaging", {}).get("value", 0)
    try:
        return max(0, min(100, int(score)))
    except (TypeError, ValueError):
        return 0


def map_score_to_points(score: int) -> int:
    # Preserve the existing business model while capping abuse.
    return max(1, min(20, score // 5 + 1))


def get_aptos_client():
    return AptosRewardsClient()


def ensure_user(pubkey: str):
    if pubkey not in USERS:
        USERS[pubkey] = {
            "password_hash": "",
            "created_at": datetime.utcnow().isoformat(),
        }


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "recycle-me-backend"})


@app.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}
    pubkey = (data.get("pubkey") or f"0x{secrets.token_hex(32)}").strip()
    password = secrets.token_urlsafe(12)

    ensure_user(pubkey)
    USERS[pubkey]["password_hash"] = hashlib.sha256(password.encode("utf-8")).hexdigest()

    tx_hash = None
    try:
        tx_hash = get_aptos_client().register_user(pubkey)
    except AptosClientError:
        # User registration on-chain may already exist or be deferred.
        tx_hash = None

    return jsonify({
        "pubkey": pubkey,
        "password": password,
        "chain": "aptos",
        "register_tx": tx_hash,
    })


@app.route("/signin", methods=["POST"])
def signin():
    data = request.get_json() or {}
    pubkey = (data.get("pubkey") or "").strip()
    password = data.get("password") or ""

    if not pubkey or not password:
        return jsonify({"error": "pubkey and password are required"}), 400
    if pubkey not in USERS:
        return jsonify({"error": "wallet not found"}), 404

    expected = USERS[pubkey].get("password_hash")
    actual = hashlib.sha256(password.encode("utf-8")).hexdigest()
    if expected != actual:
        return jsonify({"error": "invalid password"}), 403

    return jsonify({"status": "success", "pubkey": pubkey, "chain": "aptos"})


@app.route("/api/validate", methods=["POST"])
def validate_barcode_and_award_points():
    payload = request.get_json(silent=True) if request.is_json else None
    barcode_id = (request.form.get("barcode_id") or (payload or {}).get("barcode_id"))
    pubkey = (request.form.get("pubkey") or (payload or {}).get("pubkey"))

    if not barcode_id or not pubkey:
        return jsonify({"error": "barcode_id and pubkey are required"}), 400

    product = fetch_product(barcode_id)
    if product is None:
        return jsonify({"error": "invalid barcode"}), 400

    packaging_score = fetch_packaging_score(product)
    points_awarded = map_score_to_points(packaging_score)
    barcode_hash = hash_hex(barcode_id)
    image_hash = hash_hex(f"{barcode_id}:{datetime.utcnow().isoformat()}")

    try:
        tx_hash = get_aptos_client().submit_recycling_proof(
            user_address=pubkey,
            barcode_hash_hex=barcode_hash,
            image_hash_hex=image_hash,
            points=points_awarded,
        )
    except AptosClientError as exc:
        return jsonify({"error": str(exc)}), 502

    return jsonify(
        {
            "status": "success",
            "chain": "aptos",
            "barcode_id": barcode_id,
            "packaging_score": packaging_score,
            "points_awarded": points_awarded,
            "transaction_hash": tx_hash,
        }
    )


@app.route("/api/proof", methods=["POST"])
def submit_recycling_proof_with_image():
    barcode_id = request.form.get("barcode_id")
    wallet_address = request.form.get("wallet_address")
    image_file = request.files.get("image")

    if not barcode_id or not wallet_address or not image_file:
        return jsonify({"error": "barcode_id, wallet_address, and image are required"}), 400

    product = fetch_product(barcode_id)
    if product is None:
        return jsonify({"error": "invalid barcode"}), 400

    packaging_score = fetch_packaging_score(product)
    points_awarded = map_score_to_points(packaging_score)
    barcode_hash = hash_hex(barcode_id)
    image_hash = hashlib.sha256(image_file.read()).hexdigest()

    try:
        tx_hash = get_aptos_client().submit_recycling_proof(
            user_address=wallet_address,
            barcode_hash_hex=barcode_hash,
            image_hash_hex=image_hash,
            points=points_awarded,
        )
    except AptosClientError as exc:
        return jsonify({"error": str(exc)}), 502

    return jsonify(
        {
            "status": "success",
            "chain": "aptos",
            "barcode_id": barcode_id,
            "packaging_score": packaging_score,
            "points_awarded": points_awarded,
            "image_hash": image_hash,
            "transaction_hash": tx_hash,
        }
    )


@app.route("/wallet/<pubkey>", methods=["GET"])
def wallet_info(pubkey: str):
    try:
        snapshot = get_aptos_client().user_snapshot(pubkey)
        reward_pool = get_aptos_client().reward_pool()
    except AptosClientError as exc:
        return jsonify({"error": str(exc)}), 502

    return jsonify(
        {
            "wallet": pubkey,
            "chain": "aptos",
            "points": snapshot["points_today"],
            "total_points": snapshot["total_points_lifetime"],
            "reward_balance": snapshot["rewards_lifetime"],
            "daily_pool": reward_pool,
        }
    )


@app.route("/distribute", methods=["POST"])
def distribute_daily_rewards():
    try:
        tx_hash = get_aptos_client().distribute_daily_rewards()
    except AptosClientError as exc:
        return jsonify({"error": str(exc)}), 502

    return jsonify({"status": "success", "chain": "aptos", "transaction_hash": tx_hash})


@app.route("/events/distributions", methods=["GET"])
def distribution_events():
    limit = int(request.args.get("limit", "20"))
    events = get_aptos_client().get_distribution_events(limit=limit)
    return jsonify({"status": "success", "events": events})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8888")), debug=True)
