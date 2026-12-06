"""Pure-Python raw EVM Uniswap v3 Swap event log decoder.

Decodes ABI-encoded topics and 5-word non-indexed data payload directly without external
web3 dependencies, and converts Q64.96 sqrtPriceX96 using exact arbitrary-precision Decimal
arithmetic to avoid float64 truncation.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, getcontext
from typing import Any

from markout_lab.config import POOLS_BY_ADDRESS, SWAP_TOPIC0, PoolConfig

# High precision for 2^192 / sqrtPriceX96^2 exact fixed-point math
getcontext().prec = 60

Q192 = Decimal(1 << 192)


@dataclass(frozen=True)
class DecodedSwap:
    block_number: int
    log_index: int
    tx_hash: str
    tx_index: int
    block_hash: str
    pool_address: str
    sender: str
    recipient: str
    amount0_raw: str
    amount1_raw: str
    sqrt_price_x96: str
    liquidity_raw: str
    tick: int
    amount0_usdc: float
    amount1_eth: float
    notional_usdc: float
    fee_usdc: float
    taker_side: int
    exec_price_usdc: float
    post_price_usdc: float


def decode_signed_word(word_hex: str, bits: int = 256) -> int:
    """Decode a 32-byte (64 hex chars) two's-complement signed integer."""
    val = int(word_hex, 16)
    sign_bit = 1 << (bits - 1)
    if val >= sign_bit:
        val -= 1 << bits
    return val


def decode_indexed_address(topic_hex: str) -> str:
    """Extract lowercase 20-byte address from a 32-byte indexed topic."""
    clean = topic_hex.lower().removeprefix("0x").zfill(64)
    return "0x" + clean[-40:]


def sqrt_price_x96_to_eth_usdc(
    sqrt_price_x96: int,
    token0_dec: int = 6,
    token1_dec: int = 18,
) -> float:
    """Convert Uniswap v3 sqrtPriceX96 (USDC=token0, WETH=token1) to USDC per 1 WETH.

    sqrtPriceX96 = sqrt(amount1_raw / amount0_raw) * 2^96
    amount1_raw / amount0_raw = (WETH * 10^18) / (USDC * 10^6) = (WETH / USDC) * 10^12
    Therefore USDC / WETH = 10^(token1_dec - token0_dec) * 2^192 / sqrtPriceX96^2.
    """
    if sqrt_price_x96 <= 0:
        raise ValueError(f"sqrtPriceX96 must be positive, got {sqrt_price_x96}")
    sp = Decimal(sqrt_price_x96)
    scale = Decimal(10) ** (token1_dec - token0_dec)
    price = (scale * Q192) / (sp * sp)
    return float(price)


def _hex_to_int(value: str | int) -> int:
    if isinstance(value, int):
        return value
    return int(value, 16) if value.startswith("0x") else int(value)


def decode_swap_log(raw_log: dict[str, Any], pool: PoolConfig | None = None) -> DecodedSwap:
    """Decode a raw JSON-RPC eth_getLogs item for a Uniswap v3 Swap event."""
    topics = raw_log.get("topics") or []
    if len(topics) != 3:
        raise ValueError(f"Expected 3 Swap topics, got {len(topics)}")
    if topics[0].lower() != SWAP_TOPIC0:
        raise ValueError(f"Unexpected topic0 {topics[0]}")

    pool_addr = str(raw_log["address"]).lower()
    cfg = pool or POOLS_BY_ADDRESS.get(pool_addr)
    if cfg is None:
        raise ValueError(f"Unknown pool address {pool_addr}")

    data_hex = str(raw_log["data"]).lower().removeprefix("0x")
    if len(data_hex) != 320:
        raise ValueError(f"Expected 5 ABI words (320 hex chars), got {len(data_hex)}")

    words = [data_hex[i : i + 64] for i in range(0, 320, 64)]
    amount0_i = decode_signed_word(words[0], bits=256)
    amount1_i = decode_signed_word(words[1], bits=256)
    sqrt_price_x96_i = int(words[2], 16)
    liquidity_i = int(words[3], 16)
    # In Solidity ABI, int24 is sign-extended to 256 bits inside the 32-byte word.
    tick_i = decode_signed_word(words[4], bits=256)
    if not (-(1 << 23) <= tick_i < (1 << 23)):
        raise ValueError(f"Decoded tick out of int24 range: {tick_i}")

    if amount0_i == 0 or amount1_i == 0:
        raise ValueError("Zero-amount swap cannot produce an execution price")

    amount0_dec = Decimal(amount0_i) / (Decimal(10) ** cfg.token0_dec)
    amount1_dec = Decimal(amount1_i) / (Decimal(10) ** cfg.token1_dec)
    notional = abs(amount0_dec)
    eth_abs = abs(amount1_dec)

    # Uniswap v3 Swap sign convention:
    #   amount1 < 0 => pool sends WETH to taker => taker BOUGHT ETH (+1)
    #   amount1 > 0 => pool receives WETH from taker => taker SOLD ETH (-1)
    taker_side = 1 if amount1_i < 0 else -1
    exec_price = float(notional / eth_abs)
    post_price = sqrt_price_x96_to_eth_usdc(sqrt_price_x96_i, cfg.token0_dec, cfg.token1_dec)
    fee_usdc = float(notional * Decimal(str(cfg.fee_bps)) / Decimal(10000))

    return DecodedSwap(
        block_number=_hex_to_int(raw_log["blockNumber"]),
        log_index=_hex_to_int(raw_log["logIndex"]),
        tx_hash=str(raw_log["transactionHash"]).lower(),
        tx_index=_hex_to_int(raw_log["transactionIndex"]),
        block_hash=str(raw_log["blockHash"]).lower(),
        pool_address=pool_addr,
        sender=decode_indexed_address(topics[1]),
        recipient=decode_indexed_address(topics[2]),
        amount0_raw=str(amount0_i),
        amount1_raw=str(amount1_i),
        sqrt_price_x96=str(sqrt_price_x96_i),
        liquidity_raw=str(liquidity_i),
        tick=tick_i,
        amount0_usdc=float(amount0_dec),
        amount1_eth=float(amount1_dec),
        notional_usdc=float(notional),
        fee_usdc=fee_usdc,
        taker_side=taker_side,
        exec_price_usdc=exec_price,
        post_price_usdc=post_price,
    )
