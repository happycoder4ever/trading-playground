-- Trading Playground schema scaffold (Phases 3–7).
-- Apply via Alembic once the database is available.

CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE IF NOT EXISTS market_candles (
    symbol      TEXT NOT NULL,
    interval    TEXT NOT NULL,
    ts          TIMESTAMPTZ NOT NULL,
    open        NUMERIC(24, 8) NOT NULL,
    high        NUMERIC(24, 8) NOT NULL,
    low         NUMERIC(24, 8) NOT NULL,
    close       NUMERIC(24, 8) NOT NULL,
    volume      NUMERIC(24, 8) NOT NULL,
    PRIMARY KEY (symbol, interval, ts)
);

SELECT create_hypertable('market_candles', 'ts', if_not_exists => TRUE);

CREATE TABLE IF NOT EXISTS accounts (
    id              UUID PRIMARY KEY,
    label           TEXT NOT NULL DEFAULT 'Paper Trading',
    cash            NUMERIC(24, 8) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS orders (
    id              UUID PRIMARY KEY,
    account_id      UUID REFERENCES accounts(id),
    session_id      UUID,
    symbol          TEXT NOT NULL,
    side            TEXT NOT NULL,
    type            TEXT NOT NULL,
    quantity        NUMERIC(24, 8) NOT NULL,
    limit_price     NUMERIC(24, 8),
    status          TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL,
    filled_at       TIMESTAMPTZ,
    fill_price      NUMERIC(24, 8),
    fee             NUMERIC(24, 8) NOT NULL DEFAULT 0,
    reject_reason   TEXT
);

CREATE TABLE IF NOT EXISTS trades (
    id              UUID PRIMARY KEY,
    order_id        UUID REFERENCES orders(id),
    account_id      UUID REFERENCES accounts(id),
    session_id      UUID,
    symbol          TEXT NOT NULL,
    side            TEXT NOT NULL,
    quantity        NUMERIC(24, 8) NOT NULL,
    price           NUMERIC(24, 8) NOT NULL,
    fee             NUMERIC(24, 8) NOT NULL,
    ts              TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS positions (
    account_id      UUID PRIMARY KEY REFERENCES accounts(id),
    symbol          TEXT NOT NULL,
    quantity        NUMERIC(24, 8) NOT NULL DEFAULT 0,
    avg_entry       NUMERIC(24, 8),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS training_sessions (
    id                  UUID PRIMARY KEY,
    account_id          UUID REFERENCES accounts(id),
    market              TEXT NOT NULL DEFAULT 'BTCUSDT',
    start_market_time   TIMESTAMPTZ NOT NULL,
    end_market_time     TIMESTAMPTZ,
    initial_balance     NUMERIC(24, 8) NOT NULL,
    replay_speed        NUMERIC(8, 2) NOT NULL DEFAULT 1,
    simulation_settings JSONB NOT NULL DEFAULT '{}'::jsonb,
    status              TEXT NOT NULL DEFAULT 'CREATED',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    stopped_at          TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS training_events (
    id              UUID PRIMARY KEY,
    session_id      UUID NOT NULL REFERENCES training_sessions(id) ON DELETE CASCADE,
    event_type      TEXT NOT NULL,
    market_ts       TIMESTAMPTZ NOT NULL,
    payload         JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_training_events_session_ts
    ON training_events (session_id, market_ts);

CREATE TABLE IF NOT EXISTS account_snapshots (
    id              UUID PRIMARY KEY,
    session_id      UUID NOT NULL REFERENCES training_sessions(id) ON DELETE CASCADE,
    market_ts       TIMESTAMPTZ NOT NULL,
    cash            NUMERIC(24, 8) NOT NULL,
    equity          NUMERIC(24, 8) NOT NULL,
    position_qty    NUMERIC(24, 8) NOT NULL,
    avg_entry       NUMERIC(24, 8),
    realized_pnl    NUMERIC(24, 8) NOT NULL,
    unrealized_pnl  NUMERIC(24, 8) NOT NULL,
    mark_price      NUMERIC(24, 8)
);

CREATE INDEX IF NOT EXISTS idx_account_snapshots_session_ts
    ON account_snapshots (session_id, market_ts);

CREATE TABLE IF NOT EXISTS session_statistics (
    session_id          UUID PRIMARY KEY REFERENCES training_sessions(id) ON DELETE CASCADE,
    starting_balance    NUMERIC(24, 8) NOT NULL,
    ending_balance      NUMERIC(24, 8) NOT NULL,
    total_return        NUMERIC(24, 8) NOT NULL,
    realized_pnl        NUMERIC(24, 8) NOT NULL,
    unrealized_pnl      NUMERIC(24, 8) NOT NULL,
    trade_count         INTEGER NOT NULL,
    winning_trades      INTEGER NOT NULL,
    losing_trades       INTEGER NOT NULL,
    win_rate            NUMERIC(8, 4) NOT NULL,
    total_fees          NUMERIC(24, 8) NOT NULL,
    max_drawdown        NUMERIC(24, 8) NOT NULL,
    duration_seconds    INTEGER NOT NULL
);
