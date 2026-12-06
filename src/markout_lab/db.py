"""SQLite storage layer with schema initialization and idempotent upserts."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from markout_lab.config import POOLS, PoolConfig, sql_dir
from markout_lab.decoder import DecodedSwap


@dataclass(frozen=True)
class BlockRow:
    block_number: int
    block_hash: str
    timestamp: int


@dataclass(frozen=True)
class CexCandle:
    symbol: str
    open_time_ms: int
    minute_ts: int
    open_price: float
    high_price: float
    low_price: float
    close_price: float
    volume: float


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON;")
    con.execute("PRAGMA journal_mode = WAL;")
    return con


def init_db(con: sqlite3.Connection, pools: Sequence[PoolConfig] = POOLS) -> None:
    schema_sql = (sql_dir() / "schema.sql").read_text(encoding="utf-8")
    con.executescript(schema_sql)
    upsert_pools(con, pools)


def upsert_pools(con: sqlite3.Connection, pools: Iterable[PoolConfig]) -> int:
    rows = [
        (
            p.address.lower(),
            p.label,
            p.token0_sym,
            p.token1_sym,
            p.token0_dec,
            p.token1_dec,
            p.fee_bps,
        )
        for p in pools
    ]
    with con:
        con.executemany(
            """
            INSERT INTO pools (
                pool_address, label, token0_sym, token1_sym, token0_dec, token1_dec, fee_bps
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(pool_address) DO UPDATE SET
                label = excluded.label,
                fee_bps = excluded.fee_bps
            """,
            rows,
        )
    return len(rows)


def upsert_blocks(con: sqlite3.Connection, blocks: Iterable[BlockRow]) -> int:
    rows = [(b.block_number, b.block_hash.lower(), b.timestamp) for b in blocks]
    with con:
        con.executemany(
            """
            INSERT INTO blocks (block_number, block_hash, timestamp)
            VALUES (?, ?, ?)
            ON CONFLICT(block_number) DO UPDATE SET
                block_hash = excluded.block_hash,
                timestamp = excluded.timestamp
            """,
            rows,
        )
    return len(rows)


def upsert_swaps(con: sqlite3.Connection, swaps: Iterable[DecodedSwap]) -> int:
    rows = [
        (
            s.block_number,
            s.log_index,
            s.tx_hash,
            s.tx_index,
            s.block_hash,
            s.pool_address,
            s.sender,
            s.recipient,
            s.amount0_raw,
            s.amount1_raw,
            s.sqrt_price_x96,
            s.liquidity_raw,
            s.tick,
            s.amount0_usdc,
            s.amount1_eth,
            s.notional_usdc,
            s.fee_usdc,
            s.taker_side,
            s.exec_price_usdc,
            s.post_price_usdc,
        )
        for s in swaps
    ]
    with con:
        con.executemany(
            """
            INSERT INTO swaps (
                block_number, log_index, tx_hash, tx_index, block_hash, pool_address,
                sender, recipient, amount0_raw, amount1_raw, sqrt_price_x96, liquidity_raw,
                tick, amount0_usdc, amount1_eth, notional_usdc, fee_usdc, taker_side,
                exec_price_usdc, post_price_usdc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(block_number, log_index) DO UPDATE SET
                tx_hash = excluded.tx_hash,
                tx_index = excluded.tx_index,
                block_hash = excluded.block_hash,
                exec_price_usdc = excluded.exec_price_usdc,
                post_price_usdc = excluded.post_price_usdc
            """,
            rows,
        )
    return len(rows)


def upsert_cex_prices(con: sqlite3.Connection, candles: Iterable[CexCandle]) -> int:
    rows = [
        (
            c.symbol,
            c.open_time_ms,
            c.minute_ts,
            c.open_price,
            c.high_price,
            c.low_price,
            c.close_price,
            c.volume,
        )
        for c in candles
    ]
    with con:
        con.executemany(
            """
            INSERT INTO cex_prices (
                symbol, open_time_ms, minute_ts, open_price, high_price,
                low_price, close_price, volume
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol, open_time_ms) DO UPDATE SET
                close_price = excluded.close_price,
                volume = excluded.volume
            """,
            rows,
        )
    return len(rows)


def run_sql_file(con: sqlite3.Connection, sql_path: Path) -> list[dict[str, Any]]:
    query = sql_path.read_text(encoding="utf-8")
    cur = con.execute(query)
    return [dict(row) for row in cur.fetchall()]
