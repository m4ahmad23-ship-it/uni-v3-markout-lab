"""Unit tests for raw EVM Swap event decoding and exact Decimal Q64.96 math."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import pytest

from markout_lab.config import POOLS, SWAP_TOPIC0
from markout_lab.decoder import (
    decode_indexed_address,
    decode_signed_word,
    decode_swap_log,
    sqrt_price_x96_to_eth_usdc,
)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_logs.json"


def test_decode_signed_word_twos_complement() -> None:
    assert decode_signed_word("0" * 63 + "1") == 1
    assert decode_signed_word("f" * 64) == -1
    # -198080 as 256-bit sign-extended int24
    neg_tick_hex = f"{(1 << 256) - 198080:064x}"
    assert decode_signed_word(neg_tick_hex) == -198080


def test_decode_indexed_address() -> None:
    topic = "0x00000000000000000000000088e6A0c2dDD26FEEb64F039a2c41296FcB3f5640"
    assert decode_indexed_address(topic) == "0x88e6a0c2ddd26feeb64f039a2c41296fcb3f5640"


def test_sqrt_price_x96_exact_decimal_roundtrip() -> None:
    # Target ETH price = 2500.00 USDC => sqrt(10^12 / 2500) * 2^96 = 20000 * 2^96
    sp = int(Decimal("20000") * Decimal(1 << 96))
    price = sqrt_price_x96_to_eth_usdc(sp, token0_dec=6, token1_dec=18)
    assert price == pytest.approx(2500.0, rel=1e-12)


def test_decode_fixture_swaps_and_sign_convention() -> None:
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    first = decode_swap_log(payload["logs"][0])
    assert first.pool_address == POOLS[0].address
    assert first.block_number == 26500000
    assert first.tx_index == 1
    assert first.taker_side == 1  # amount1 < 0 => taker bought ETH
    assert first.amount0_usdc == pytest.approx(25.0 * 2001.0, rel=1e-6)
    assert first.amount1_eth == pytest.approx(-25.0, rel=1e-6)
    assert first.exec_price_usdc == pytest.approx(2001.0, rel=1e-6)
    assert first.post_price_usdc == pytest.approx(2001.5, rel=1e-4)
    assert first.tick == -198080
    assert first.fee_usdc == pytest.approx(25.0 * 2001.0 * 0.0005, rel=1e-6)


def test_decode_rejects_wrong_topic0() -> None:
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    bad = dict(payload["logs"][0])
    bad["topics"] = ["0x" + "0" * 64, bad["topics"][1], bad["topics"][2]]
    assert bad["topics"][0] != SWAP_TOPIC0
    with pytest.raises(ValueError, match="Unexpected topic0"):
        decode_swap_log(bad)
