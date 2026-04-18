module recycle_me::access_control {
    use std::signer;

    const E_NOT_ADMIN: u64 = 1;
    const E_ALREADY_INITIALIZED: u64 = 2;

    struct AdminCapability has key {}

    public entry fun initialize_admin(admin: &signer) {
        let admin_addr = signer::address_of(admin);
        assert!(!exists<AdminCapability>(admin_addr), E_ALREADY_INITIALIZED);
        move_to(admin, AdminCapability {});
    }

    public fun assert_admin(admin: &signer) acquires AdminCapability {
        let admin_addr = signer::address_of(admin);
        assert!(exists<AdminCapability>(admin_addr), E_NOT_ADMIN);
    }

    public fun is_admin(admin_addr: address): bool acquires AdminCapability {
        exists<AdminCapability>(admin_addr)
    }
}

module recycle_me::user_accounts {
    use std::signer;
    use std::vector;
    use aptos_framework::event;
    use aptos_framework::timestamp;
    use recycle_me::access_control;

    const E_ALREADY_INITIALIZED: u64 = 10;
    const E_USER_ALREADY_REGISTERED: u64 = 11;

    struct UserRegisteredEvent has drop, store {
        user: address,
        registered_at_seconds: u64,
    }

    struct UserRegistry has key {
        users: vector<address>,
        user_registered: event::EventHandle<UserRegisteredEvent>,
    }

    public entry fun initialize(admin: &signer) acquires UserRegistry {
        access_control::assert_admin(admin);
        let admin_addr = signer::address_of(admin);
        assert!(!exists<UserRegistry>(admin_addr), E_ALREADY_INITIALIZED);

        move_to(admin, UserRegistry {
            users: vector::empty<address>(),
            user_registered: event::new_event_handle<UserRegisteredEvent>(admin),
        });
    }

    public entry fun register_user(admin: &signer, user_addr: address) acquires UserRegistry {
        access_control::assert_admin(admin);
        let admin_addr = signer::address_of(admin);
        let registry = borrow_global_mut<UserRegistry>(admin_addr);
        assert!(!contains_user(&registry.users, user_addr), E_USER_ALREADY_REGISTERED);

        vector::push_back(&mut registry.users, user_addr);
        event::emit_event<UserRegisteredEvent>(
            &mut registry.user_registered,
            UserRegisteredEvent {
                user: user_addr,
                registered_at_seconds: timestamp::now_seconds(),
            },
        );
    }

    public fun is_registered(admin_addr: address, user_addr: address): bool acquires UserRegistry {
        if (!exists<UserRegistry>(admin_addr)) {
            return false
        };

        contains_user(&borrow_global<UserRegistry>(admin_addr).users, user_addr)
    }

    public fun users(admin_addr: address): vector<address> acquires UserRegistry {
        if (!exists<UserRegistry>(admin_addr)) {
            return vector::empty<address>()
        };
        borrow_global<UserRegistry>(admin_addr).users
    }

    fun contains_user(users: &vector<address>, user_addr: address): bool {
        let len = vector::length(users);
        let mut i = 0;
        while (i < len) {
            if (*vector::borrow(users, i) == user_addr) {
                return true
            };
            i = i + 1;
        };
        false
    }
}

module recycle_me::points_tracker {
    use std::signer;
    use std::vector;
    use recycle_me::access_control;
    use recycle_me::user_accounts;

    const E_ALREADY_INITIALIZED: u64 = 20;
    const E_INVALID_POINTS: u64 = 21;
    const E_USER_NOT_REGISTERED: u64 = 22;

    const MAX_POINTS_PER_SUBMISSION: u64 = 1_000;

    struct UserPoints has copy, drop, store {
        user: address,
        points_today: u64,
        total_points_lifetime: u64,
    }

    struct PointsState has key {
        records: vector<UserPoints>,
    }

    public entry fun initialize(admin: &signer) acquires PointsState {
        access_control::assert_admin(admin);
        let admin_addr = signer::address_of(admin);
        assert!(!exists<PointsState>(admin_addr), E_ALREADY_INITIALIZED);
        move_to(admin, PointsState { records: vector::empty<UserPoints>() });
    }

    public fun award_points(admin: &signer, user_addr: address, points: u64) acquires PointsState {
        access_control::assert_admin(admin);
        assert!(points > 0 && points <= MAX_POINTS_PER_SUBMISSION, E_INVALID_POINTS);

        let admin_addr = signer::address_of(admin);
        assert!(user_accounts::is_registered(admin_addr, user_addr), E_USER_NOT_REGISTERED);

        let state = borrow_global_mut<PointsState>(admin_addr);
        let (exists_user, idx) = user_index(&state.records, user_addr);
        if (!exists_user) {
            vector::push_back(
                &mut state.records,
                UserPoints {
                    user: user_addr,
                    points_today: points,
                    total_points_lifetime: points,
                },
            );
            return
        };

        let record = vector::borrow_mut(&mut state.records, idx);
        record.points_today = record.points_today + points;
        record.total_points_lifetime = record.total_points_lifetime + points;
    }

    public fun reset_user_points(admin: &signer, user_addr: address) acquires PointsState {
        access_control::assert_admin(admin);
        let state = borrow_global_mut<PointsState>(signer::address_of(admin));
        let (exists_user, idx) = user_index(&state.records, user_addr);
        if (!exists_user) {
            return
        };
        let record = vector::borrow_mut(&mut state.records, idx);
        record.points_today = 0;
    }

    public fun get_user_points_today(admin_addr: address, user_addr: address): u64 acquires PointsState {
        if (!exists<PointsState>(admin_addr)) {
            return 0
        };

        let records = &borrow_global<PointsState>(admin_addr).records;
        let (exists_user, idx) = user_index(records, user_addr);
        if (!exists_user) {
            return 0
        };
        vector::borrow(records, idx).points_today
    }

    public fun get_user_total_points_lifetime(admin_addr: address, user_addr: address): u64 acquires PointsState {
        if (!exists<PointsState>(admin_addr)) {
            return 0
        };

        let records = &borrow_global<PointsState>(admin_addr).records;
        let (exists_user, idx) = user_index(records, user_addr);
        if (!exists_user) {
            return 0
        };
        vector::borrow(records, idx).total_points_lifetime
    }

    fun user_index(records: &vector<UserPoints>, user_addr: address): (bool, u64) {
        let len = vector::length(records);
        let mut i = 0;
        while (i < len) {
            if (vector::borrow(records, i).user == user_addr) {
                return (true, i)
            };
            i = i + 1;
        };
        (false, 0)
    }
}

module recycle_me::proof_submissions {
    use std::signer;
    use std::vector;
    use aptos_framework::event;
    use aptos_framework::timestamp;
    use recycle_me::access_control;
    use recycle_me::points_tracker;
    use recycle_me::user_accounts;

    const E_ALREADY_INITIALIZED: u64 = 30;
    const E_USER_NOT_REGISTERED: u64 = 31;

    struct RecyclingProof has copy, drop, store {
        id: u64,
        user: address,
        barcode_hash: vector<u8>,
        image_hash: vector<u8>,
        points: u64,
        submitted_at_seconds: u64,
    }

    struct ProofSubmittedEvent has drop, store {
        user: address,
        proof_id: u64,
        points: u64,
    }

    struct ProofState has key {
        proofs_count: u64,
        proofs: vector<RecyclingProof>,
        proof_submitted: event::EventHandle<ProofSubmittedEvent>,
    }

    public entry fun initialize(admin: &signer) acquires ProofState {
        access_control::assert_admin(admin);
        let admin_addr = signer::address_of(admin);
        assert!(!exists<ProofState>(admin_addr), E_ALREADY_INITIALIZED);
        move_to(admin, ProofState {
            proofs_count: 0,
            proofs: vector::empty<RecyclingProof>(),
            proof_submitted: event::new_event_handle<ProofSubmittedEvent>(admin),
        });
    }

    public entry fun submit_recycling_proof(
        admin: &signer,
        user_addr: address,
        barcode_hash: vector<u8>,
        image_hash: vector<u8>,
        points: u64,
    ) acquires ProofState {
        access_control::assert_admin(admin);
        let admin_addr = signer::address_of(admin);
        assert!(user_accounts::is_registered(admin_addr, user_addr), E_USER_NOT_REGISTERED);

        let state = borrow_global_mut<ProofState>(admin_addr);
        state.proofs_count = state.proofs_count + 1;

        vector::push_back(
            &mut state.proofs,
            RecyclingProof {
                id: state.proofs_count,
                user: user_addr,
                barcode_hash,
                image_hash,
                points,
                submitted_at_seconds: timestamp::now_seconds(),
            },
        );

        points_tracker::award_points(admin, user_addr, points);
        event::emit_event<ProofSubmittedEvent>(
            &mut state.proof_submitted,
            ProofSubmittedEvent {
                user: user_addr,
                proof_id: state.proofs_count,
                points,
            },
        );
    }
}

module recycle_me::daily_rewards {
    use std::signer;
    use std::vector;
    use aptos_framework::event;
    use aptos_framework::timestamp;
    use recycle_me::access_control;
    use recycle_me::points_tracker;
    use recycle_me::user_accounts;

    const E_ALREADY_INITIALIZED: u64 = 40;
    const E_ALREADY_DISTRIBUTED_TODAY: u64 = 41;
    const E_NO_ELIGIBLE_USERS: u64 = 42;

    struct RewardRecord has copy, drop, store {
        user: address,
        rewards_lifetime: u64,
    }

    struct DailyRewardDistributedEvent has drop, store {
        day_number: u64,
        reward_pool: u64,
        eligible_users: u64,
        total_points_distributed: u64,
    }

    struct RewardsState has key {
        fixed_reward_pool: u64,
        last_distribution_day: u64,
        rewards: vector<RewardRecord>,
        daily_reward_distributed: event::EventHandle<DailyRewardDistributedEvent>,
    }

    public entry fun initialize(admin: &signer, fixed_reward_pool: u64) acquires RewardsState {
        access_control::assert_admin(admin);
        let admin_addr = signer::address_of(admin);
        assert!(!exists<RewardsState>(admin_addr), E_ALREADY_INITIALIZED);
        move_to(admin, RewardsState {
            fixed_reward_pool,
            last_distribution_day: 0,
            rewards: vector::empty<RewardRecord>(),
            daily_reward_distributed: event::new_event_handle<DailyRewardDistributedEvent>(admin),
        });
    }

    public entry fun update_reward_pool(admin: &signer, fixed_reward_pool: u64) acquires RewardsState {
        access_control::assert_admin(admin);
        let state = borrow_global_mut<RewardsState>(signer::address_of(admin));
        state.fixed_reward_pool = fixed_reward_pool;
    }

    public entry fun distribute_daily_rewards(admin: &signer) acquires RewardsState {
        access_control::assert_admin(admin);
        let admin_addr = signer::address_of(admin);
        let state = borrow_global_mut<RewardsState>(admin_addr);

        let current_day = timestamp::now_seconds() / 86_400;
        assert!(state.last_distribution_day < current_day, E_ALREADY_DISTRIBUTED_TODAY);

        let users = user_accounts::users(admin_addr);
        let users_len = vector::length(&users);

        let mut i = 0;
        let mut total_points: u64 = 0;
        while (i < users_len) {
            let user_addr = *vector::borrow(&users, i);
            total_points = total_points + points_tracker::get_user_points_today(admin_addr, user_addr);
            i = i + 1;
        };

        assert!(total_points > 0, E_NO_ELIGIBLE_USERS);

        let mut eligible_users: u64 = 0;
        i = 0;
        while (i < users_len) {
            let user_addr = *vector::borrow(&users, i);
            let user_points = points_tracker::get_user_points_today(admin_addr, user_addr);
            if (user_points > 0) {
                let reward_share = (state.fixed_reward_pool * user_points) / total_points;
                add_reward(&mut state.rewards, user_addr, reward_share);
                points_tracker::reset_user_points(admin, user_addr);
                eligible_users = eligible_users + 1;
            };
            i = i + 1;
        };

        state.last_distribution_day = current_day;
        event::emit_event<DailyRewardDistributedEvent>(
            &mut state.daily_reward_distributed,
            DailyRewardDistributedEvent {
                day_number: current_day,
                reward_pool: state.fixed_reward_pool,
                eligible_users,
                total_points_distributed: total_points,
            },
        );
    }

    public fun get_user_rewards_lifetime(admin_addr: address, user_addr: address): u64 acquires RewardsState {
        if (!exists<RewardsState>(admin_addr)) {
            return 0
        };

        let rewards = &borrow_global<RewardsState>(admin_addr).rewards;
        let len = vector::length(rewards);
        let mut i = 0;
        while (i < len) {
            let record = vector::borrow(rewards, i);
            if (record.user == user_addr) {
                return record.rewards_lifetime
            };
            i = i + 1;
        };
        0
    }

    public fun get_reward_pool(admin_addr: address): u64 acquires RewardsState {
        if (!exists<RewardsState>(admin_addr)) {
            return 0
        };
        borrow_global<RewardsState>(admin_addr).fixed_reward_pool
    }

    fun add_reward(rewards: &mut vector<RewardRecord>, user_addr: address, amount: u64) {
        let len = vector::length(rewards);
        let mut i = 0;
        while (i < len) {
            let reward = vector::borrow_mut(rewards, i);
            if (reward.user == user_addr) {
                reward.rewards_lifetime = reward.rewards_lifetime + amount;
                return
            };
            i = i + 1;
        };

        vector::push_back(
            rewards,
            RewardRecord {
                user: user_addr,
                rewards_lifetime: amount,
            },
        );
    }
}

module recycle_me::recycle_me {
    use std::signer;
    use std::vector;
    use recycle_me::access_control;
    use recycle_me::daily_rewards;
    use recycle_me::points_tracker;
    use recycle_me::proof_submissions;
    use recycle_me::user_accounts;

    public entry fun initialize(admin: &signer, fixed_reward_pool: u64) {
        access_control::initialize_admin(admin);
        user_accounts::initialize(admin);
        points_tracker::initialize(admin);
        proof_submissions::initialize(admin);
        daily_rewards::initialize(admin, fixed_reward_pool);
    }

    public entry fun update_reward_pool(admin: &signer, fixed_reward_pool: u64) {
        access_control::assert_admin(admin);
        daily_rewards::update_reward_pool(admin, fixed_reward_pool);
    }

    public entry fun register_user(admin: &signer, user_addr: address) {
        access_control::assert_admin(admin);
        user_accounts::register_user(admin, user_addr);
    }

    public entry fun submit_recycling_proof(
        admin: &signer,
        user_addr: address,
        barcode_hash: vector<u8>,
        image_hash: vector<u8>,
        points: u64,
    ) {
        access_control::assert_admin(admin);
        proof_submissions::submit_recycling_proof(admin, user_addr, barcode_hash, image_hash, points);
    }

    public entry fun distribute_daily_rewards(admin: &signer) {
        access_control::assert_admin(admin);
        daily_rewards::distribute_daily_rewards(admin);
    }

    public fun get_user_points_today(admin_addr: address, user_addr: address): u64 {
        points_tracker::get_user_points_today(admin_addr, user_addr)
    }

    public fun get_user_rewards_lifetime(admin_addr: address, user_addr: address): u64 {
        daily_rewards::get_user_rewards_lifetime(admin_addr, user_addr)
    }

    public fun get_user_total_points_lifetime(admin_addr: address, user_addr: address): u64 {
        points_tracker::get_user_total_points_lifetime(admin_addr, user_addr)
    }

    public fun get_reward_pool(admin_addr: address): u64 {
        daily_rewards::get_reward_pool(admin_addr)
    }
}
