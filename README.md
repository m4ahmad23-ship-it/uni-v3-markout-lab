# uni-v3-markout-lab

Uniswap v3 `Swap` event log pipeline, SQLite microstructure markout layer, and verified LP deployment brief for Ethereum mainnet ETH/USDC (5 bps vs 30 bps).

Built to answer a concrete market-making question from raw chain data: **after accounting for adverse selection against CEX reference prices and within-block transaction ordering, how much of headline LP fee revenue actually survives?**

## What it does

1. **Raw EVM log ingestion (`src/markout_lab/ingest.py`, `decoder.py`)**
   - Pulls Uniswap v3 `Swap` logs (`topic0 = 0xc42079f9...fbcca67`) for both Ethereum mainnet ETH/USDC pools (`0x88e6...5640` at 5 bps and `0x8ad5...6D8` at 30 bps) via chunked JSON-RPC `eth_getLogs` with recursive binary-split retry on RPC block-range limits.
   - Decodes ABI-packed indexed topics and the 5-word non-indexed data payload (`int256 amount0`, `int256 amount1`, `uint160 sqrtPriceX96`, `uint128 liquidity`, `int24 tick`) in pure Python with zero web3 dependencies.
   - Computes pool prices from `sqrtPriceX96` using arbitrary-precision `Decimal` arithmetic (`10^(18-6) * 2^192 / sqrtPriceX96^2`) to avoid float64 truncation.
   - Fetches block timestamps via batched `eth_getBlockByNumber` and matching Binance `ETHUSDC` 1-minute reference klines.
2. **Idempotent SQLite store (`sql/schema.sql`, `src/markout_lab/db.py`)**
   - Normalised 4-table schema (`pools`, `blocks`, `swaps`, `cex_prices`) with foreign keys, `CHECK` constraints, and composite indexes on `(pool_address, block_number, log_index)`, `(pool_address, tx_index)`, and `(symbol, minute_ts)`.
   - `swaps` is keyed on `(block_number, log_index)` with `ON CONFLICT DO UPDATE` upserts so re-running any block range never duplicates rows.
3. **Versioned SQL microstructure queries (`sql/01..04_*.sql`)**
   - `01_hourly_volume_fees.sql`: hourly swap counts, USDC volume, and gross LP fee revenue per pool.
   - `02_block_markouts.sql`: volume-weighted LP net markouts at `+1`, `+5`, and `+25` blocks plus implied adverse selection.
   - `03_tx_index_toxic_flow.sql`: adverse-selection split by EVM `transactionIndex` (`top_of_block 0-3`, `mid_block 4-10`, `rest_of_block >10`).
   - `04_cex_lvr_comparison.sql`: head-to-head 5 bps vs 30 bps net LP P&L and toxic volume share measured against Binance `ETHUSDC` at `t0`, `+1m`, and `+5m`.
4. **Verified AI deployment brief (`memo.py`, `verifier.py`)**
   - All math stays inside SQL (`metrics.json`). A brief generator (`--use-llm` with `ANTHROPIC_API_KEY` or `DEEPSEEK_API_KEY`, or deterministic offline mode) writes a one-page LP deployment brief.
   - A zero-LLM verifier (`verifier.py`) parses every numeric claim in the brief and checks it against `metrics.json` within rounding tolerance, failing CI if any number is ungrounded or drifted.
5. **Solidity ABI fixture check (`contracts/`)**
   - Minimal `SwapEmitter.sol` and Foundry test (`SwapEmitter.t.sol`) locking the exact `Swap` event `topic0` signature and ABI layout.

## Markout Sign Convention

In Uniswap v3 `Swap` events, `amount0` and `amount1` are pool balance deltas (`token0 = USDC`, `token1 = WETH`):

- `taker_side = +1` when `amount1 < 0` (taker buys WETH, LP sells WETH).
- `taker_side = -1` when `amount1 > 0` (taker sells WETH, LP buys WETH).
- `exec_price_usdc = |amount0 / 1e6| / |amount1 / 1e18|` already embeds the pool fee paid by the taker.
- `lp_net_markout_bps = -taker_side * (p_future - exec_price_usdc) / exec_price_usdc * 10000`

Positive `lp_net_markout_bps` means the LP kept net profit after the future price move; negative means adverse selection exceeded the fee earned on that swap.

## First Live Mainnet Run

Sample ingested from Ethereum mainnet blocks `26571341` to `26572339` (`2026-12-06 13:00–16:20 UTC`, `1,930` decoded swaps across `753` blocks, `203` Binance `ETHUSDC` 1m candles, 100% CEX-matched; full outputs in `reports/live/`):

| Pool | Swaps | Volume (USDC) | Gross Fees (USDC) | CEX +1m LP Net (bps) | CEX +5m LP Net (bps) | Est. +1m Net LP P&L (USDC) | Toxic Vol Share (+1m) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ETH-USDC-5bps | 1,612 | 9,444,422.43 | 4,722.21 | +2.69 | +5.47 | +2,542.34 | 47.1% |
| ETH-USDC-30bps | 318 | 13,872,456.72 | 41,617.37 | +17.54 | +20.10 | +24,328.33 | 36.0% |

Key observations from this 1,000-block window:

- **Fee retention:** On the 5 bps pool, 47.1% of volume moved against LPs within 60 seconds and adverse selection absorbed nearly half of gross fees (`+2.69 bps` realised vs `5.0 bps` gross). The 30 bps pool retained `+17.54 bps` net (`36.0%` toxic volume share).
- **Within-block ordering (`tx_index`):** On the 5 bps pool, `mid_block (4-10)` was the weakest bucket (`-0.95 bps` vs CEX +1m, `-1.02 bps` at +5 blocks), whereas `rest_of_block (>10)` averaged `+2.41 bps`.
- **Verification gate:** `markout-lab verify` checked all 62 numeric claims in `reports/live/lp_brief.md` against `reports/live/metrics.json` with zero mismatches.
- **Scope limit:** 1,000 blocks (~3.3 hours on a calm Sunday session) is a live sanity run, not a statistically sufficient basis for capital allocation. A real deployment call requires multi-week ingestion across volatile CEX regimes and sub-second CEX trade/orderbook timestamps rather than 1-minute candle closes.

## Quickstart

```bash
# Install editable package + dev tools
python3 -m pip install -e ".[dev]"

# Run tests, lint, strict mypy, and offline fixture pipeline + verification gate
make check
make demo

# Run against live Ethereum mainnet + Binance public data (no API keys required)
make ingest BLOCKS=1000
make analyze
make memo
make verify

# Optional: generate the deployment brief via Claude or DeepSeek API, then verify every number
ANTHROPIC_API_KEY=... PYTHONPATH=src python3 -m markout_lab.cli memo \
  --metrics reports/live/metrics.json --out reports/live/lp_brief.md --use-llm
make verify
```

## Repository Layout

```text
sql/                 Versioned SQLite schema + 4 microstructure SQL queries
src/markout_lab/     Pure-Python EVM decoder, RPC/Binance ingester, SQLite store, memo & verifier
contracts/           Minimal Solidity SwapEmitter + Foundry topic0/ABI check
tests/               Unit, idempotency, SQL microstructure, and verifier hallucination tests
reports/live/        Verified outputs from the live 1,000-block Ethereum mainnet run
.github/workflows/   GitHub Actions CI (ruff, mypy, pytest, offline demo + verify gate)
```
