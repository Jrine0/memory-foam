#![no_std]
use soroban_sdk::{contract, contractimpl, contracttype, symbol_short, Address, BytesN, Env, Symbol, Vec};

#[derive(Clone)]
#[contracttype]
pub struct MemoryRecord {
    pub owner: Address,
    pub payload_hash: BytesN<32>,
    pub payload_ref: Symbol,
    pub timestamp: u64,
    pub version: u32,
    pub is_public: bool,
}

#[contracttype]
enum DataKey { Latest(Address), History(Address, u32) }

#[contract]
pub struct MemoryFoam;

#[contractimpl]
impl MemoryFoam {
    pub fn update_memory(env: Env, owner: Address, payload_hash: BytesN<32>, payload_ref: Symbol, is_public: bool) {
        owner.require_auth();
        let mut version: u32 = 1;
        if let Some(last) = env.storage().persistent().get::<_, MemoryRecord>(&DataKey::Latest(owner.clone())) { version = last.version + 1; }
        let record = MemoryRecord { owner: owner.clone(), payload_hash, payload_ref, timestamp: env.ledger().timestamp(), version, is_public };
        env.storage().persistent().set(&DataKey::Latest(owner.clone()), &record);
        env.storage().persistent().set(&DataKey::History(owner.clone(), version), &record);
        env.events().publish((symbol_short!("memory"), owner), record.version);
    }

    pub fn latest(env: Env, owner: Address) -> Option<MemoryRecord> { env.storage().persistent().get(&DataKey::Latest(owner)) }

    pub fn history(env: Env, owner: Address, from_version: u32, to_version: u32) -> Vec<MemoryRecord> {
        let mut out = Vec::new(&env);
        let mut i = from_version;
        while i <= to_version {
            if let Some(r) = env.storage().persistent().get::<_, MemoryRecord>(&DataKey::History(owner.clone(), i)) { out.push_back(r); }
            i += 1;
        }
        out
    }
}
