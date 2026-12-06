"""Corporate Development LP deployment memo generator.

All numbers are computed strictly by SQL (metrics.json) before memo generation.
When ANTHROPIC_API_KEY or DEEPSEEK_API_KEY is present and --use-llm is passed, calls the
model to draft the brief; otherwise generates a deterministic structured memo offline.
Every output is intended to pass through verifier.py before publication.
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path
from typing import Any


def _call_anthropic(prompt: str, api_key: str) -> str:
    body = json.dumps(
        {
            "model": "claude-3-5-haiku-latest",
            "max_tokens": 900,
            "temperature": 0.0,
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30.0) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["content"][0]["text"])


def _call_deepseek(prompt: str, api_key: str) -> str:
    body = json.dumps(
        {
            "model": "deepseek-chat",
            "temperature": 0.0,
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.deepseek.com/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30.0) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"])


def build_deterministic_memo(metrics: dict[str, Any]) -> str:
    meta = metrics.get("metadata", {})
    cex_rows: list[dict[str, Any]] = metrics.get("cex_lvr_comparison", [])
    block_rows: list[dict[str, Any]] = metrics.get("block_markouts", [])
    slot_rows: list[dict[str, Any]] = metrics.get("tx_index_toxic_flow", [])

    ranked = sorted(
        cex_rows,
        key=lambda r: float(r["vw_lp_net_1m_bps"])
        if r.get("vw_lp_net_1m_bps") is not None
        else -1e9,
        reverse=True,
    )
    winner = ranked[0] if ranked else None

    lines = [
        "# Liquidity Deployment Brief: Uniswap v3 ETH/USDC (5 bps vs 30 bps)",
        "",
        "## Executive Verdict",
    ]
    if winner is not None:
        verdict = (
            "PASS (passive LP)"
            if (winner.get("vw_lp_net_1m_bps") or 0) <= 0
            else "SELECTIVE DEPLOYMENT"
        )
        lines.append(
            f"Across blocks {meta.get('min_block')} to {meta.get('max_block')} "
            f"({meta.get('total_swaps')} decoded swaps, {meta.get('cex_candles')} CEX candles), "
            f"the higher-performing fee tier on CEX-referenced +1m LP net markout is "
            f"{winner['pool_label']} at {winner['vw_lp_net_1m_bps']} bps "
            f"(estimated net LP P&L {winner['est_net_lp_pnl_1m_usdc']} USDC on "
            f"{winner['total_volume_usdc']} USDC volume). Recommendation: {verdict}."
        )
    else:
        lines.append("Insufficient matched CEX data to issue a pool deployment verdict.")

    lines.extend(["", "## Pool-Level Fee Revenue vs CEX-Referenced Markouts"])
    for r in cex_rows:
        lines.append(
            f"- {r['pool_label']} ({r['fee_bps']} bps fee): {r['total_swaps']} swaps, "
            f"{r['total_volume_usdc']} USDC volume, {r['gross_fee_usdc']} USDC gross fees, "
            f"CEX +1m LP net markout {r['vw_lp_net_1m_bps']} bps "
            f"(+5m: {r['vw_lp_net_5m_bps']} bps), "
            f"estimated +1m net LP P&L {r['est_net_lp_pnl_1m_usdc']} USDC, "
            f"toxic volume share {r['toxic_volume_share_1m_pct']}%."
        )

    lines.extend(["", "## DEX Block-Horizon Markouts (+1, +5, +25 Blocks)"])
    for r in block_rows:
        lines.append(
            f"- {r['pool_label']}: +1 block {r['vw_lp_net_1b_bps']} bps, "
            f"+5 blocks {r['vw_lp_net_5b_bps']} bps, "
            f"+25 blocks {r['vw_lp_net_25b_bps']} bps "
            f"(implied +25b adverse selection {r['vw_adverse_selection_25b_bps']} bps)."
        )

    lines.extend(["", "## Top-of-Block MEV vs Rest-of-Block Flow (tx_index)"])
    for r in slot_rows:
        lines.append(
            f"- {r['pool_label']} | {r['block_slot']}: {r['swap_count']} swaps "
            f"({r['volume_share_pct']}% of pool volume, {r['volume_usdc']} USDC), "
            f"+5b LP net markout {r['vw_lp_net_5b_bps']} bps, "
            f"CEX +1m LP net markout {r['vw_lp_net_cex_1m_bps']} bps."
        )

    worst_slot = min(
        (r for r in slot_rows if r.get("vw_lp_net_cex_1m_bps") is not None),
        key=lambda r: float(r["vw_lp_net_cex_1m_bps"]),
        default=None,
    )
    takeaway = (
        "Headline gross fee revenue overstates realised LP returns once adverse selection is "
        "measured against CEX reference prices; any active quoting or range-management "
        "decision should evaluate multi-week windows across volatile CEX regimes rather than "
        "extrapolating from a single short block range."
    )
    if worst_slot is not None:
        takeaway = (
            f"In this sample, the weakest flow bucket on CEX +1m markout is "
            f"{worst_slot['pool_label']} | {worst_slot['block_slot']} at "
            f"{worst_slot['vw_lp_net_cex_1m_bps']} bps. " + takeaway
        )

    lines.extend(
        [
            "",
            "## Desk Takeaway",
            takeaway,
            "",
        ]
    )
    return "\n".join(lines)


def generate_memo(metrics_path: Path, out_path: Path, use_llm: bool = False) -> str:
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    if use_llm:
        prompt = (
            "You are a Corporate Development quant analyst writing a concise 200-word "
            "Uniswap v3 LP deployment brief strictly from the verified SQL metrics JSON below. "
            "Rules: ONLY cite numbers that appear verbatim in the JSON (do not invent or "
            "recompute new numbers, dates, or percentages). Keep the tone plain and analytical.\n\n"
            + json.dumps(metrics, indent=2)
        )
        anth = os.environ.get("ANTHROPIC_API_KEY")
        ds = os.environ.get("DEEPSEEK_API_KEY")
        if anth:
            text = _call_anthropic(prompt, anth)
        elif ds:
            text = _call_deepseek(prompt, ds)
        else:
            text = build_deterministic_memo(metrics)
    else:
        text = build_deterministic_memo(metrics)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(text.rstrip() + "\n", encoding="utf-8")
    return text
