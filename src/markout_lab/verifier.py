"""Zero-LLM deterministic numeric verifier gate for generated LP deployment memos.

Extracts every numeric literal from the markdown memo (excluding known structural labels
like pool fee names '5 bps', '30 bps', horizon tags '+1m', '+5b', 'v3', and tx_index slot
labels '0-3', '4-10', '>10') and checks that every quantitative claim matches an actual
value in metrics.json within strict rounding tolerance.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Matches standalone signed/unsigned integers or decimals (optionally followed by %).
NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_./-])[+-]?\d+(?:,\d{3})*(?:\.\d+)?%?(?![A-Za-z0-9_./])")

# Structural tokens that are labels/horizons rather than computed output claims.
STRUCTURAL_PATTERNS = (
    re.compile(r"\bv3\b", re.IGNORECASE),
    re.compile(r"\bETH-USDC-(?:5|30)bps\b"),
    re.compile(r"\b(?:5|30)\s*bps\b"),
    re.compile(r"\(\s*0-3\s*\)|\(\s*4-10\s*\)|\(\s*>\s*10\s*\)"),
    re.compile(r"[+-](?:1|5|25)(?:b|m)\b"),
    re.compile(r"\(\+1,\s*\+5,\s*\+25\s+Blocks\)", re.IGNORECASE),
    re.compile(r"\+(?:1|5|25)\s+(?:block|blocks)\b", re.IGNORECASE),
    re.compile(r"\b1m\s+candles\b"),
)


@dataclass(frozen=True)
class VerificationResult:
    passed: bool
    checked_count: int
    unmatched: tuple[str, ...]


def _collect_allowed_numbers(obj: Any, acc: set[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        acc.add(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_allowed_numbers(v, acc)
    elif isinstance(obj, list):
        for item in obj:
            _collect_allowed_numbers(item, acc)


def _strip_structural_tokens(text: str) -> str:
    cleaned = text
    for pat in STRUCTURAL_PATTERNS:
        cleaned = pat.sub(" ", cleaned)
    return cleaned


def verify_memo_text(
    memo_text: str,
    metrics: dict[str, Any],
    tolerance: float = 0.015,
) -> VerificationResult:
    allowed: set[float] = set()
    _collect_allowed_numbers(metrics, allowed)

    cleaned = _strip_structural_tokens(memo_text)
    tokens = NUMBER_RE.findall(cleaned)
    unmatched: list[str] = []

    for tok in tokens:
        raw_num = tok.rstrip("%").replace(",", "")
        try:
            val = float(raw_num)
        except ValueError:
            continue
        if not any(abs(val - ref) <= tolerance for ref in allowed):
            unmatched.append(tok)

    return VerificationResult(
        passed=len(unmatched) == 0,
        checked_count=len(tokens),
        unmatched=tuple(unmatched),
    )


def verify_memo_files(metrics_path: Path, memo_path: Path) -> VerificationResult:
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    memo_text = memo_path.read_text(encoding="utf-8")
    return verify_memo_text(memo_text, metrics)
