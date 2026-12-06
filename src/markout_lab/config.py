"""Canonical Ethereum mainnet Uniswap v3 pool metadata and protocol constants."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# keccak256("Swap(address,address,int256,int256,uint160,uint128,int24)")
SWAP_TOPIC0 = "0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67"

DEFAULT_RPC_URL = "https://ethereum-rpc.publicnode.com"
DEFAULT_BINANCE_KLINES_URL = "https://data-api.binance.vision/api/v3/klines"
DEFAULT_CEX_SYMBOL = "ETHUSDC"


@dataclass(frozen=True)
class PoolConfig:
    address: str
    label: str
    token0_sym: str
    token1_sym: str
    token0_dec: int
    token1_dec: int
    fee_bps: float


POOLS: tuple[PoolConfig, ...] = (
    PoolConfig(
        address="0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640",
        label="ETH-USDC-5bps",
        token0_sym="USDC",
        token1_sym="WETH",
        token0_dec=6,
        token1_dec=18,
        fee_bps=5.0,
    ),
    PoolConfig(
        address="0x8ad599c3a0ff1de082011efddc58f1908eb6e6d8",
        label="ETH-USDC-30bps",
        token0_sym="USDC",
        token1_sym="WETH",
        token0_dec=6,
        token1_dec=18,
        fee_bps=30.0,
    ),
)

POOLS_BY_ADDRESS: dict[str, PoolConfig] = {p.address.lower(): p for p in POOLS}


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def sql_dir() -> Path:
    return repo_root() / "sql"
