# recycle-me

recycle-me is an Aptos-native recycling rewards platform.

Users submit recycling proofs tied to product barcodes, earn eco-points, and receive proportional daily rewards from a fixed on-chain pool.

## Architecture

- Frontend: React + Vite + TypeScript
- Backend: Flask API service with Aptos transaction submission and event reads
- Smart Contracts: Aptos Move modules under aptos-move/sources/recycle_me.move

## Smart Contract Design (Aptos Move)

The Move package defines modular on-chain responsibilities:

- recycle_me::access_control
  - Admin capability management and signer authorization.
- recycle_me::user_accounts
  - User registration and user registry events.
- recycle_me::points_tracker
  - Daily and lifetime point accounting per user.
- recycle_me::proof_submissions
  - Recycling proof persistence and proof submission events.
- recycle_me::daily_rewards
  - Fixed daily pool distribution, eligibility filtering, and point reset.
- recycle_me::recycle_me
  - Facade entrypoints used by backend integrations.

### Reward Distribution Rules

- Distribution can run only once per day.
- Only users with points_today > 0 are eligible.
- The fixed pool is split proportionally:
  - user_share = (fixed_pool * user_points_today) / total_points_today
- After payout, each eligible user's points_today resets to 0.

## Backend API Overview

The backend service is in backend/server.py and keeps existing business behavior for barcode and eco-score based point awarding.

Key endpoints:

- GET /health
- POST /signup
- POST /signin
- POST /api/validate
- POST /api/proof
- GET /wallet/<pubkey>
- POST /distribute
- GET /events/distributions

## Required Environment Variables

Set these before running the backend:

- APTOS_NODE_URL
  - Example: https://fullnode.devnet.aptoslabs.com/v1
- APTOS_MODULE_ADDRESS
  - Deployed Move package address (for example 0xCAFE)
- APTOS_MODULE_NAME
  - recycle_me
- APTOS_ADMIN_ADDRESS
  - Admin account address used as sender
- APTOS_ADMIN_PRIVATE_KEY_HEX
  - Hex private key for APTOS_ADMIN_ADDRESS (without spaces)
- PORT (optional)
  - Default: 8888

## Local Setup

### 1) Smart Contracts (Aptos Move)

1. Install Aptos CLI.
2. Go to aptos-move.
3. Update addresses in Move.toml for your deployment account.
4. Compile and publish:

```bash
aptos move compile
aptos move publish
```

### 2) Backend

```bash
cd backend
python -m venv .venv
. .venv/Scripts/activate
pip install -r requirements.txt
python server.py
```

### 3) Frontend

```bash
npm install
npm run dev
```

Open the frontend in your browser and connect an Aptos wallet (Petra or Martian).

## Security Notes

- Admin-only entry functions are capability-gated on-chain.
- Proof points are bounded to reduce abuse.
- Daily distribution is timestamp-guarded against duplicate same-day execution.
- Production deployment should replace in-memory auth storage with persistent storage.

## Production Recommendations

- Move to persistent storage (PostgreSQL) for user credentials and API metadata.
- Add backend rate limits for scan and proof endpoints.
- Add observability for transaction latency and failed submissions.
- Use a dedicated signer service or HSM-backed key management.
