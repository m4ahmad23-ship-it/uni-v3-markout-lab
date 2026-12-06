-- Uniswap v3 Microstructure & Markout Lab - SQLite Schema
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS pools (
    pool_address TEXT PRIMARY KEY,
    label        TEXT NOT NULL,
    token0_sym   TEXT NOT NULL,
    token1_sym   TEXT NOT NULL,
    token0_dec   INTEGER NOT NULL CHECK (token0_dec >= 0),
    token1_dec   INTEGER NOT NULL CHECK (token1_dec >= 0),
    fee_bps      REAL NOT NULL CHECK (fee_bps > 0)
);

CREATE TABLE IF NOT EXISTS blocks (
    block_number INTEGER PRIMARY KEY,
    block_hash   TEXT NOT NULL,
    timestamp    INTEGER NOT NULL CHECK (timestamp > 0)
);

CREATE TABLE IF NOT EXISTS swaps (
    block_number    INTEGER NOT NULL,
    log_index       INTEGER NOT NULL,
    tx_hash         TEXT NOT NULL,
    tx_index        INTEGER NOT NULL CHECK (tx_index >= 0),
    block_hash      TEXT NOT NULL,
    pool_address    TEXT NOT NULL,
    sender          TEXT NOT NULL,
    recipient       TEXT NOT NULL,
    amount0_raw     TEXT NOT NULL,
    amount1_raw     TEXT NOT NULL,
    sqrt_price_x96  TEXT NOT NULL,
    liquidity_raw   TEXT NOT NULL,
    tick            INTEGER NOT NULL,
    amount0_usdc    REAL NOT NULL,
    amount1_eth     REAL NOT NULL,
    notional_usdc   REAL NOT NULL CHECK (notional_usdc >= 0),
    fee_usdc        REAL NOT NULL CHECK (fee_usdc >= 0),
    taker_side      INTEGER NOT NULL CHECK (taker_side IN (-1, 1)),
    exec_price_usdc REAL NOT NULL CHECK (exec_price_usdc > 0),
    post_price_usdc REAL NOT NULL CHECK (post_price_usdc > 0),
    PRIMARY KEY (block_number, log_index),
    FOREIGN KEY (pool_address) REFERENCES pools(pool_address),
    FOREIGN KEY (block_number) REFERENCES blocks(block_number)
);

CREATE TABLE IF NOT EXISTS cex_prices (
    symbol       TEXT NOT NULL,
    open_time_ms INTEGER NOT NULL,
    minute_ts    INTEGER NOT NULL,
    open_price   REAL NOT NULL CHECK (open_price > 0),
    high_price   REAL NOT NULL CHECK (high_price > 0),
    low_price    REAL NOT NULL CHECK (low_price > 0),
    close_price  REAL NOT NULL CHECK (close_price > 0),
    volume       REAL NOT NULL CHECK (volume >= 0),
    PRIMARY KEY (symbol, open_time_ms)
);

CREATE INDEX IF NOT EXISTS idx_swaps_pool_block_log
    ON swaps(pool_address, block_number, log_index);

CREATE INDEX IF NOT EXISTS idx_swaps_pool_tx_index
    ON swaps(pool_address, tx_index);

CREATE INDEX IF NOT EXISTS idx_blocks_timestamp
    ON blocks(timestamp);

CREATE INDEX IF NOT EXISTS idx_cex_symbol_minute
    ON cex_prices(symbol, minute_ts);
