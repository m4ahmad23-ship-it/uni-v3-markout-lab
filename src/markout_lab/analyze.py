"""Runs versioned SQL microstructure analyses and exports structured JSON + Markdown."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from markout_lab.config import sql_dir
from markout_lab.db import connect, run_sql_file

ANALYSIS_QUERIES: tuple[tuple[str, str], ...] = (
    ("hourly_volume_fees", "01_hourly_volume_fees.sql"),
    ("block_markouts", "02_block_markouts.sql"),
    ("tx_index_toxic_flow", "03_tx_index_toxic_flow.sql"),
    ("cex_lvr_comparison", "04_cex_lvr_comparison.sql"),
)


def run_all_analyses(db_path: Path) -> dict[str, Any]:
    con = connect(db_path)
    try:
        meta_row = con.execute(
            """
            SELECT
                COUNT(*) AS total_swaps,
                MIN(s.block_number) AS min_block,
                MAX(s.block_number) AS max_block,
                MIN(b.timestamp) AS min_timestamp,
                MAX(b.timestamp) AS max_timestamp,
                (SELECT COUNT(*) FROM cex_prices) AS cex_candles
            FROM swaps s
            JOIN blocks b ON b.block_number = s.block_number
            """
        ).fetchone()
        metadata = dict(meta_row) if meta_row is not None else {}

        results: dict[str, Any] = {"metadata": metadata}
        sdir = sql_dir()
        for key, filename in ANALYSIS_QUERIES:
            results[key] = run_sql_file(con, sdir / filename)
        return results
    finally:
        con.close()


def format_markdown_table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return "_No rows._"
    cols = list(rows[0].keys())
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    body = [
        "| " + " | ".join("" if r[c] is None else str(r[c]) for c in cols) + " |"
        for r in rows
    ]
    return "\n".join([header, sep, *body])


def write_analysis_outputs(db_path: Path, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    report = run_all_analyses(db_path)
    (out_dir / "metrics.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md_parts = [
        "# Uniswap v3 Microstructure Analysis Report",
        "",
        f"- Block range: `{report['metadata'].get('min_block')}` to "
        f"`{report['metadata'].get('max_block')}`",
        f"- Total decoded swaps: `{report['metadata'].get('total_swaps')}`",
        f"- CEX reference 1m candles: `{report['metadata'].get('cex_candles')}`",
        "",
        "## CEX-Referenced LVR & Net LP P&L (5 bps vs 30 bps)",
        format_markdown_table(report["cex_lvr_comparison"]),
        "",
        "## Block-Horizon LP Markouts (+1, +5, +25 Blocks)",
        format_markdown_table(report["block_markouts"]),
        "",
        "## Toxic-Flow Stratification by EVM tx_index",
        format_markdown_table(report["tx_index_toxic_flow"]),
        "",
        "## Hourly Volume & Gross Fee Revenue",
        format_markdown_table(report["hourly_volume_fees"]),
        "",
    ]
    (out_dir / "summary.md").write_text("\n".join(md_parts), encoding="utf-8")
    return report
