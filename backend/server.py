#!/usr/bin/env python3

import hashlib
import os
import secrets
from datetime import datetime
from typing import Dict, List

from flask import Flask, jsonify, request
from flask_cors import CORS

from soroban_client import SorobanClientError, SorobanMemoryClient

app = Flask(__name__)
CORS(app)

USERS: Dict[str, Dict[str, str]] = {}
MEMORY: Dict[str, List[Dict[str, object]]] = {}


def get_soroban_client() -> SorobanMemoryClient:
    return SorobanMemoryClient()


def ensure_user(pubkey: str):
    if pubkey not in USERS:
        USERS[pubkey] = {"password_hash": "", "created_at": datetime.utcnow().isoformat()}
        MEMORY[pubkey] = []


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "memory-foam-backend", "chain": "stellar-soroban"})


@app.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}
    pubkey = (data.get("pubkey") or f"G{secrets.token_hex(27).upper()}")[:56]
    password = secrets.token_urlsafe(12)
    ensure_user(pubkey)
    USERS[pubkey]["password_hash"] = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return jsonify({"pubkey": pubkey, "password": password, "chain": "stellar"})


@app.route("/signin", methods=["POST"])
def signin():
    data = request.get_json() or {}
    pubkey = (data.get("pubkey") or "").strip()
    password = data.get("password") or ""
    if not pubkey or not password:
        return jsonify({"error": "pubkey and password are required"}), 400
    if pubkey not in USERS:
        return jsonify({"error": "wallet not found"}), 404
    if USERS[pubkey].get("password_hash") != hashlib.sha256(password.encode("utf-8")).hexdigest():
        return jsonify({"error": "invalid password"}), 403
    return jsonify({"status": "success", "pubkey": pubkey, "chain": "stellar"})


@app.route('/memory/update', methods=['POST'])
def update_memory():
    payload = request.get_json(silent=True) or {}
    owner = (payload.get('owner') or '').strip()
    payload_ref = (payload.get('payload_ref') or '').strip()
    actor = (payload.get('actor') or owner).strip()
    is_public = bool(payload.get('is_public', False))

    if not owner or not payload_ref:
        return jsonify({'error': 'owner and payload_ref are required'}), 400
    if actor != owner:
        return jsonify({'error': 'only owner can modify memory'}), 403

    ensure_user(owner)
    version = len(MEMORY[owner]) + 1
    try:
        record = get_soroban_client().format_memory_record(owner, payload_ref, is_public, version)
    except SorobanClientError as exc:
        return jsonify({'error': str(exc)}), 502

    MEMORY[owner].append(record.__dict__)
    return jsonify({'status': 'success', 'chain': 'stellar-soroban', 'memory': record.__dict__})


@app.route('/memory/<owner>', methods=['GET'])
def get_latest(owner: str):
    history = MEMORY.get(owner, [])
    if not history:
        return jsonify({'error': 'memory not found'}), 404
    return jsonify({'owner': owner, 'latest': history[-1], 'versions': len(history)})


@app.route('/memory/<owner>/history', methods=['GET'])
def get_history(owner: str):
    history = MEMORY.get(owner, [])
    if not history:
        return jsonify({'error': 'memory not found'}), 404
    return jsonify({'owner': owner, 'history': history})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', '8888')), debug=True)
