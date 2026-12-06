"""Integration tests for idempotent SQLite loading and all 4 SQL microstructure queries."""

from __future__ import annotations

from pathlib import Path

from markout_lab.analyze import run_all_analyses
from markout_lab.cli import load_fixture_into_db
from markout_lab.db import connect

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_logs.json"


def test_idempotent_reload_does_not_duplicate_rows(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    load_fixture_into_db(FIXTURE_PATH, db_path)
    load_fixture_into_db(FIXTURE_PATH, db_path)  # reload exact same data

    con = connect(db_path)
    try:
        swap_count = con.execute("SELECT COUNT(*) FROM swaps").fetchone()[0]
        block_count = con.execute("SELECT COUNT(*) FROM blocks").fetchone()[0]
        cex_count = con.execute("SELECT COUNT(*) FROM cex_prices").fetchone()[0]
    finally:
        con.close()

    assert swap_count == 21
    assert block_count == 65
    assert cex_count == 18


def test_sql_analyses_produce_expected_microstructure_signals(tmp_path: Path) -> None:
    db_path = tmp_path / "markouts.db"
    load_fixture_into_db(FIXTURE_PATH, db_path)
    report = run_all_analyses(db_path)

    assert report["metadata"]["total_swaps"] == 21
    assert len(report["hourly_volume_fees"]) == 2
    assert len(report["block_markouts"]) == 2
    assert len(report["cex_lvr_comparison"]) == 2

    cex_by_pool = {r["pool_label"]: r for r in report["cex_lvr_comparison"]}
    # In the fixture, 5bps absorbs toxic top-of-block arbs (negative LP markout),
    # while 30bps captures retail fee spread (positive LP markout).
    assert cex_by_pool["ETH-USDC-5bps"]["vw_lp_net_1m_bps"] < 0
    assert cex_by_pool["ETH-USDC-30bps"]["vw_lp_net_1m_bps"] > 0
    assert (
        cex_by_pool["ETH-USDC-30bps"]["vw_lp_net_1m_bps"]
        > cex_by_pool["ETH-USDC-5bps"]["vw_lp_net_1m_bps"]
    )

    # Top-of-block (tx_index 0-3) flow on 5bps should be strictly more toxic than rest-of-block.
    slot_map = {
        (r["pool_label"], r["block_slot"]): r for r in report["tx_index_toxic_flow"]
    }
    tob_5 = slot_map[("ETH-USDC-5bps", "top_of_block (0-3)")]
    rob_5 = slot_map[("ETH-USDC-5bps", "rest_of_block (>10)")]
    assert tob_5["vw_lp_net_cex_1m_bps"] < rob_5["vw_lp_net_cex_1m_bps"]
