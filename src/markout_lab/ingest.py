"""Chunked Ethereum JSON-RPC Swap log fetcher and Binance CEX reference kline loader."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from markout_lab.config import (
    DEFAULT_BINANCE_KLINES_URL,
    DEFAULT_CEX_SYMBOL,
    DEFAULT_RPC_URL,
    POOLS,
    SWAP_TOPIC0,
    PoolConfig,
)
from markout_lab.db import (
    BlockRow,
    CexCandle,
    connect,
    init_db,
    upsert_blocks,
    upsert_cex_prices,
    upsert_swaps,
)
from markout_lab.decoder import DecodedSwap, decode_swap_log


class RpcError(RuntimeError):
    """Raised when an Ethereum JSON-RPC endpoint returns an error payload."""


@dataclass(frozen=True)
class IngestSummary:
    from_block: int
    to_block: int
    swaps_loaded: int
    blocks_loaded: int
    cex_candles_loaded: int


def rpc_call(
    rpc_url: str,
    payload: dict[str, Any] | list[dict[str, Any]],
    timeout: float = 20.0,
) -> Any:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        rpc_url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "uni-v3-markout-lab/0.1"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_head_block(rpc_url: str) -> int:
    res = rpc_call(rpc_url, {"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []})
    if "error" in res:
        raise RpcError(str(res["error"]))
    return int(res["result"], 16)


def fetch_logs_range(
    rpc_url: str,
    addresses: list[str],
    from_block: int,
    to_block: int,
    chunk_size: int = 200,
) -> list[dict[str, Any]]:
    """Fetch Swap logs across [from_block, to_block] with automatic binary-split retry."""
    collected: list[dict[str, Any]] = []
    cursor = from_block
    while cursor <= to_block:
        end = min(cursor + chunk_size - 1, to_block)
        collected.extend(_fetch_chunk_recursive(rpc_url, addresses, cursor, end))
        cursor = end + 1
    return collected


def _fetch_chunk_recursive(
    rpc_url: str,
    addresses: list[str],
    start: int,
    end: int,
) -> list[dict[str, Any]]:
    req = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "eth_getLogs",
        "params": [
            {
                "address": addresses,
                "fromBlock": hex(start),
                "toBlock": hex(end),
                "topics": [SWAP_TOPIC0],
            }
        ],
    }
    try:
        res = rpc_call(rpc_url, req)
        if "error" in res:
            raise RpcError(str(res["error"]))
        result = res.get("result")
        if not isinstance(result, list):
            raise RpcError(f"Unexpected eth_getLogs response: {res}")
        return result
    except (RpcError, urllib.error.URLError, TimeoutError):
        if start >= end:
            raise
        mid = (start + end) // 2
        time.sleep(0.15)
        left = _fetch_chunk_recursive(rpc_url, addresses, start, mid)
        right = _fetch_chunk_recursive(rpc_url, addresses, mid + 1, end)
        return left + right


def fetch_blocks_batch(
    rpc_url: str,
    block_numbers: list[int],
    batch_size: int = 50,
) -> list[BlockRow]:
    """Fetch block hashes and timestamps using batched JSON-RPC eth_getBlockByNumber."""
    unique_blocks = sorted(set(block_numbers))
    rows: list[BlockRow] = []
    for i in range(0, len(unique_blocks), batch_size):
        batch = unique_blocks[i : i + batch_size]
        payload = [
            {
                "jsonrpc": "2.0",
                "id": idx,
                "method": "eth_getBlockByNumber",
                "params": [hex(bn), False],
            }
            for idx, bn in enumerate(batch, start=1)
        ]
        res = rpc_call(rpc_url, payload)
        items = res if isinstance(res, list) else [res]
        for item in items:
            blk = item.get("result")
            if not blk:
                continue
            rows.append(
                BlockRow(
                    block_number=int(blk["number"], 16),
                    block_hash=str(blk["hash"]).lower(),
                    timestamp=int(blk["timestamp"], 16),
                )
            )
    return rows


def fetch_binance_klines(
    start_ts_sec: int,
    end_ts_sec: int,
    symbol: str = DEFAULT_CEX_SYMBOL,
    base_url: str = DEFAULT_BINANCE_KLINES_URL,
) -> list[CexCandle]:
    """Fetch 1-minute CEX reference candles covering [start_ts_sec, end_ts_sec]."""
    candles: list[CexCandle] = []
    cursor_ms = (start_ts_sec - 120) * 1000
    end_ms = (end_ts_sec + 600) * 1000
    while cursor_ms <= end_ms:
        params = urllib.parse.urlencode(
            {
                "symbol": symbol,
                "interval": "1m",
                "startTime": cursor_ms,
                "endTime": end_ms,
                "limit": 1000,
            }
        )
        req = urllib.request.Request(
            f"{base_url}?{params}",
            headers={"User-Agent": "uni-v3-markout-lab/0.1"},
        )
        with urllib.request.urlopen(req, timeout=20.0) as resp:
            batch = json.loads(resp.read().decode("utf-8"))
        if not batch:
            break
        for row in batch:
            open_ms = int(row[0])
            candles.append(
                CexCandle(
                    symbol=symbol,
                    open_time_ms=open_ms,
                    minute_ts=(open_ms // 1000 // 60) * 60,
                    open_price=float(row[1]),
                    high_price=float(row[2]),
                    low_price=float(row[3]),
                    close_price=float(row[4]),
                    volume=float(row[5]),
                )
            )
        last_open = int(batch[-1][0])
        if last_open <= cursor_ms or len(batch) < 1000:
            break
        cursor_ms = last_open + 60_000
    return candles


def ingest_window(
    db_path: Path,
    rpc_url: str = DEFAULT_RPC_URL,
    from_block: int | None = None,
    to_block: int | None = None,
    blocks: int = 600,
    pools: tuple[PoolConfig, ...] = POOLS,
    skip_cex: bool = False,
) -> IngestSummary:
    """Ingest Uniswap v3 Swap logs, block headers, and CEX reference candles into SQLite."""
    head = to_block if to_block is not None else get_head_block(rpc_url) - 2
    start = from_block if from_block is not None else max(head - blocks + 1, 1)

    raw_logs = fetch_logs_range(rpc_url, [p.address for p in pools], start, head)
    decoded: list[DecodedSwap] = []
    for raw in raw_logs:
        if raw.get("removed"):
            continue
        try:
            decoded.append(decode_swap_log(raw))
        except ValueError:
            continue

    block_nums = [s.block_number for s in decoded]
    block_rows = fetch_blocks_batch(rpc_url, block_nums) if block_nums else []

    cex_candles: list[CexCandle] = []
    if not skip_cex and block_rows:
        min_ts = min(b.timestamp for b in block_rows)
        max_ts = max(b.timestamp for b in block_rows)
        cex_candles = fetch_binance_klines(min_ts, max_ts)

    con = connect(db_path)
    try:
        init_db(con, pools)
        n_blocks = upsert_blocks(con, block_rows)
        n_swaps = upsert_swaps(con, decoded)
        n_cex = upsert_cex_prices(con, cex_candles)
    finally:
        con.close()

    return IngestSummary(
        from_block=start,
        to_block=head,
        swaps_loaded=n_swaps,
        blocks_loaded=n_blocks,
        cex_candles_loaded=n_cex,
    )
