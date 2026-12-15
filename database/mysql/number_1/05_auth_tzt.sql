-- 服务端专用。与八张业务表分开，不放入前端导入导出模板。
CREATE TABLE IF NOT EXISTS auth_credentials (
    user_id INTEGER PRIMARY KEY,
    password_hash VARCHAR(255) NOT NULL,
    can_manage INTEGER NOT NULL DEFAULT 0 CHECK (can_manage IN (0,1)),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1)),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS auth_sessions (
    token_hash CHAR(64) PRIMARY KEY,
    user_id INTEGER NOT NULL,
    expires_ms BIGINT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES auth_credentials(user_id) ON DELETE CASCADE
);
