# memory foam

memory foam is a stateful adaptive data platform on **Stellar Soroban**.

## What it does
- Stores user-owned memory records as evolving versions.
- Keeps on-chain data lightweight via `payload_hash` + `payload_ref` (CID/DB key), not large blobs.
- Enforces owner-only mutation with explicit authorization.
- Supports latest-state and history retrieval for analytics and visualization.

## Architecture
- **Smart contract (Soroban / Rust):** `soroban-memory-foam/`
  - Persistent storage for latest and historical versions.
  - Event emission on each memory update.
- **Backend (Flask):** `backend/server.py`
  - Authentication + API orchestration.
  - Memory update/retrieval APIs.
  - Optional off-chain blob pointer handling.
- **Frontend (React/Vite):** `src/`
  - Freighter wallet login.
  - Memory update form.
  - Memory state and version display.

## Core data model
Each memory version contains:
- `owner` (Stellar address)
- `payload_hash` (integrity)
- `payload_ref` (off-chain pointer)
- `timestamp`
- `version`
- `is_public`

## API endpoints
- `POST /signup`
- `POST /signin`
- `POST /memory/update`
- `GET /memory/<owner>`
- `GET /memory/<owner>/history`

## Local run
### Backend
```bash
cd backend
pip install -r requirements.txt
python server.py
```

### Frontend
```bash
npm install
npm run dev
```

### Soroban contract
```bash
cd soroban-memory-foam
cargo build --target wasm32-unknown-unknown --release
```

## Environment
- `SOROBAN_RPC_URL`
- `SOROBAN_CONTRACT_ID`
- `STELLAR_NETWORK_PASSPHRASE`
- `PORT` (optional)
