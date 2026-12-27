-- Luoc do co so du lieu hop nhat chuan 24/7 cho tu dung cu co khi (Raspberry Pi 4)
-- Thiet lap bat buoc tren moi ket noi:
--   PRAGMA journal_mode = WAL;
--   PRAGMA synchronous = FULL;
--   PRAGMA foreign_keys = ON;
--   PRAGMA busy_timeout = 5000;
--   PRAGMA temp_store = MEMORY;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version         INTEGER PRIMARY KEY,
    applied_at_utc  TEXT NOT NULL,
    checksum        TEXT NOT NULL
);

-- 1. Nguoi dung & phien xac thuc (Chu so huu ghi: xac_thuc_the / bao_mat)
CREATE TABLE IF NOT EXISTS users (
    user_id                  TEXT PRIMARY KEY,
    employee_code            TEXT NOT NULL UNIQUE,
    full_name                TEXT NOT NULL,
    role                     TEXT NOT NULL CHECK (role IN ('OPERATOR','SUPERVISOR','ADMIN')),
    rfid_uid                 TEXT UNIQUE,
    pin_hash                 TEXT,
    password_hash            TEXT,
    totp_secret_enc          TEXT,
    allowed_tool_groups_json TEXT NOT NULL DEFAULT '["*"]',
    is_active                INTEGER NOT NULL DEFAULT 1,
    failed_attempts          INTEGER NOT NULL DEFAULT 0,
    locked_until_utc         TEXT,
    created_at_utc           TEXT NOT NULL,
    updated_at_utc           TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS auth_sessions (
    session_id      TEXT PRIMARY KEY,
    user_id         TEXT NOT NULL REFERENCES users(user_id),
    role            TEXT NOT NULL,
    channel         TEXT NOT NULL CHECK (channel IN ('KIOSK_LOCAL','LAN_WEB')),
    client_ip       TEXT NOT NULL,
    token_hash      TEXT NOT NULL UNIQUE,
    created_at_utc  TEXT NOT NULL,
    last_seen_utc   TEXT NOT NULL,
    expires_at_utc  TEXT NOT NULL,
    revoked_at_utc  TEXT
);

-- 2. Khay, phien ban profile & hoc dung cu (Chu so huu ghi: quy_trinh Setup & Custody)
CREATE TABLE IF NOT EXISTS trays (
    tray_id                TEXT PRIMARY KEY,
    display_name           TEXT NOT NULL,
    storage_mode           TEXT NOT NULL CHECK (storage_mode IN ('SLOT_TRAY','BULK_BIN')),
    active_profile_version INTEGER,
    status                 TEXT NOT NULL CHECK (status IN ('ACTIVE','LOCKED_DISCREPANCY','MAINTENANCE')),
    maintenance_by_user_id TEXT REFERENCES users(user_id),
    updated_at_utc         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tray_profile_versions (
    tray_id              TEXT NOT NULL REFERENCES trays(tray_id),
    version              INTEGER NOT NULL,
    status               TEXT NOT NULL CHECK (status IN ('DRAFT','VERIFIED','ACTIVE','ARCHIVED')),
    profile_dir          TEXT NOT NULL,
    sha256_manifest      TEXT NOT NULL,
    dry_run_report_json  TEXT,
    created_by_user_id   TEXT NOT NULL REFERENCES users(user_id),
    published_by_user_id TEXT REFERENCES users(user_id),
    created_at_utc       TEXT NOT NULL,
    published_at_utc     TEXT,
    PRIMARY KEY (tray_id, version)
);

CREATE TABLE IF NOT EXISTS pockets (
    tray_id                TEXT NOT NULL REFERENCES trays(tray_id),
    pocket_id              TEXT NOT NULL,
    tool_code              TEXT NOT NULL,
    tool_name              TEXT NOT NULL,
    tool_group             TEXT NOT NULL DEFAULT 'GENERAL',
    expected_qty_when_full INTEGER NOT NULL DEFAULT 1,
    unit_weight_g          REAL,
    current_state          TEXT NOT NULL CHECK (current_state IN ('OCCUPIED','VACANT','UNKNOWN','HAZARD')),
    current_qty            INTEGER NOT NULL DEFAULT 1,
    holder_user_id         TEXT REFERENCES users(user_id),
    last_tx_id             TEXT,
    updated_at_utc         TEXT NOT NULL,
    PRIMARY KEY (tray_id, pocket_id)
);

-- 3. Metadata anh bang chung ngoai dia (Chu so huu ghi: bang_chung)
CREATE TABLE IF NOT EXISTS evidence_files (
    evidence_id     TEXT PRIMARY KEY,
    tray_id         TEXT NOT NULL REFERENCES trays(tray_id),
    op_session_id   TEXT,
    kind            TEXT NOT NULL CHECK (kind IN ('BEFORE','AFTER','OVERLAY','SETUP_CALIB','DRY_RUN')),
    rel_path        TEXT NOT NULL UNIQUE,
    sha256          TEXT NOT NULL,
    size_bytes      INTEGER NOT NULL,
    retention_class TEXT NOT NULL CHECK (retention_class IN ('PASS_30D','INCIDENT_180D','LEGAL_HOLD')),
    created_at_utc  TEXT NOT NULL,
    purged_at_utc   TEXT
);

-- 4. Khoa 1 phien van hanh duy nhat - Single-Flight Lock (Chu so huu ghi: quy_trinh W1)
CREATE TABLE IF NOT EXISTS active_sessions (
    lock_id             INTEGER PRIMARY KEY CHECK (lock_id = 1),
    op_session_id       TEXT NOT NULL UNIQUE,
    user_id             TEXT NOT NULL REFERENCES users(user_id),
    tray_id             TEXT REFERENCES trays(tray_id),
    intent              TEXT NOT NULL CHECK (intent IN ('BORROW','RETURN','INSPECT_ONLY','RESTOCK','SCRAP_REMOVE','CYCLE_COUNT')),
    state               TEXT NOT NULL,
    retry_fix_count     INTEGER NOT NULL DEFAULT 0,
    before_evidence_id  TEXT REFERENCES evidence_files(evidence_id),
    plc_nonce           INTEGER NOT NULL DEFAULT 0,
    started_at_utc      TEXT NOT NULL,
    deadline_utc        TEXT NOT NULL,
    updated_at_utc      TEXT NOT NULL
);

-- 5. So cai giao dich bat bien (Append-Only)
CREATE TABLE IF NOT EXISTS transactions (
    tx_id                 TEXT PRIMARY KEY,
    op_session_id         TEXT NOT NULL UNIQUE,
    tray_id               TEXT NOT NULL REFERENCES trays(tray_id),
    user_id               TEXT NOT NULL REFERENCES users(user_id),
    profile_version       INTEGER NOT NULL,
    status                TEXT NOT NULL,
    plc_rotation_allowed  INTEGER NOT NULL CHECK (plc_rotation_allowed IN (0,1)),
    borrowed_pockets_json TEXT NOT NULL,
    returned_pockets_json TEXT NOT NULL,
    before_evidence_id    TEXT REFERENCES evidence_files(evidence_id),
    after_evidence_id     TEXT REFERENCES evidence_files(evidence_id),
    overlay_evidence_id   TEXT REFERENCES evidence_files(evidence_id),
    metrics_json          TEXT NOT NULL,
    created_at_utc        TEXT NOT NULL
);

-- 6. Hang doi sai lech & bien ban giai toa cua quan doc
CREATE TABLE IF NOT EXISTS discrepancies (
    discrepancy_id      TEXT PRIMARY KEY,
    tx_id               TEXT REFERENCES transactions(tx_id),
    tray_id             TEXT NOT NULL REFERENCES trays(tray_id),
    pocket_id           TEXT,
    culprit_user_id     TEXT REFERENCES users(user_id),
    discrepancy_type    TEXT NOT NULL,
    severity            TEXT NOT NULL CHECK (severity IN ('BLOCK_ROTATION','ALERT_ONLY')),
    status              TEXT NOT NULL CHECK (status IN ('OPEN','RESOLVED')),
    created_at_utc      TEXT NOT NULL,
    resolved_by_user_id TEXT REFERENCES users(user_id),
    resolution_code     TEXT,
    resolution_note     TEXT,
    escalated_override  INTEGER NOT NULL DEFAULT 0,
    resolved_at_utc     TEXT
);

-- 7. Nhat ky kiem toan chuoi bam bat bien (Hash-Chained Append-Only)
CREATE TABLE IF NOT EXISTS audit_logs (
    seq           INTEGER PRIMARY KEY AUTOINCREMENT,
    event_at_utc  TEXT NOT NULL,
    actor_user_id TEXT,
    actor_role    TEXT NOT NULL,
    channel       TEXT NOT NULL,
    client_ip     TEXT NOT NULL,
    action        TEXT NOT NULL,
    target_type   TEXT NOT NULL,
    target_id     TEXT NOT NULL,
    before_json   TEXT,
    after_json    TEXT,
    prev_hash     TEXT NOT NULL,
    row_hash      TEXT NOT NULL
);

-- Trigger khoa cung chong sua/xoa o muc CSDL
CREATE TRIGGER IF NOT EXISTS trg_transactions_no_update BEFORE UPDATE ON transactions
BEGIN SELECT RAISE(ABORT, 'APPEND_ONLY_TABLE_TRANSACTIONS'); END;

CREATE TRIGGER IF NOT EXISTS trg_transactions_no_delete BEFORE DELETE ON transactions
BEGIN SELECT RAISE(ABORT, 'APPEND_ONLY_TABLE_TRANSACTIONS'); END;

CREATE TRIGGER IF NOT EXISTS trg_audit_no_update BEFORE UPDATE ON audit_logs
BEGIN SELECT RAISE(ABORT, 'APPEND_ONLY_TABLE_AUDIT'); END;

CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete BEFORE DELETE ON audit_logs
BEGIN SELECT RAISE(ABORT, 'APPEND_ONLY_TABLE_AUDIT'); END;
