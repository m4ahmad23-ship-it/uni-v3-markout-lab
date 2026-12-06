"""Command-line interface for uni-v3-markout-lab."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from markout_lab.analyze import write_analysis_outputs
from markout_lab.config import DEFAULT_RPC_URL, POOLS, repo_root
from markout_lab.db import (
    BlockRow,
    CexCandle,
    connect,
    init_db,
    upsert_blocks,
    upsert_cex_prices,
    upsert_swaps,
)
from markout_lab.decoder import decode_swap_log
from markout_lab.ingest import ingest_window
from markout_lab.memo import generate_memo
from markout_lab.verifier import verify_memo_files


def load_fixture_into_db(fixture_path: Path, db_path: Path) -> tuple[int, int, int]:
    payload = json.loads(fixture_path.read_text(encoding="utf-8"))
    blocks = [
        BlockRow(
            block_number=int(b["block_number"]),
            block_hash=str(b["block_hash"]),
            timestamp=int(b["timestamp"]),
        )
        for b in payload["blocks"]
    ]
    swaps = [decode_swap_log(raw) for raw in payload["logs"]]
    candles = [
        CexCandle(
            symbol=str(c["symbol"]),
            open_time_ms=int(c["open_time_ms"]),
            minute_ts=int(c["minute_ts"]),
            open_price=float(c["open_price"]),
            high_price=float(c["high_price"]),
            low_price=float(c["low_price"]),
            close_price=float(c["close_price"]),
            volume=float(c["volume"]),
        )
        for c in payload["cex_prices"]
    ]
    con = connect(db_path)
    try:
        init_db(con, POOLS)
        nb = upsert_blocks(con, blocks)
        ns = upsert_swaps(con, swaps)
        nc = upsert_cex_prices(con, candles)
    finally:
        con.close()
    return nb, ns, nc


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="markout-lab", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    p_ing = sub.add_parser("ingest", help="Ingest live Ethereum Swap logs and Binance 1m klines.")
    p_ing.add_argument("--rpc", default=DEFAULT_RPC_URL)
    p_ing.add_argument("--db", type=Path, default=Path("data/markouts.db"))
    p_ing.add_argument("--blocks", type=int, default=600)
    p_ing.add_argument("--from-block", type=int, default=None)
    p_ing.add_argument("--to-block", type=int, default=None)
    p_ing.add_argument("--skip-cex", action="store_true")

    p_an = sub.add_parser("analyze", help="Run SQL microstructure queries and write reports.")
    p_an.add_argument("--db", type=Path, default=Path("data/markouts.db"))
    p_an.add_argument("--out", type=Path, default=Path("reports/live"))

    p_memo = sub.add_parser("memo", help="Generate Corporate Development LP deployment brief.")
    p_memo.add_argument("--metrics", type=Path, required=True)
    p_memo.add_argument("--out", type=Path, required=True)
    p_memo.add_argument("--use-llm", action="store_true")

    p_ver = sub.add_parser("verify", help="Verify every number in LP brief against metrics.json.")
    p_ver.add_argument("--metrics", type=Path, required=True)
    p_ver.add_argument("--memo", type=Path, required=True)

    p_demo = sub.add_parser("demo-fixture", help="Run offline deterministic fixture pipeline.")
    p_demo.add_argument("--db", type=Path, default=Path("data/fixture.db"))
    p_demo.add_argument("--out", type=Path, default=Path("reports/fixture"))

    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "ingest":
        summary = ingest_window(
            db_path=args.db,
            rpc_url=args.rpc,
            from_block=args.from_block,
            to_block=args.to_block,
            blocks=args.blocks,
            skip_cex=args.skip_cex,
        )
        print(
            f"Ingested blocks {summary.from_block}..{summary.to_block}: "
            f"{summary.swaps_loaded} swaps, {summary.blocks_loaded} blocks, "
            f"{summary.cex_candles_loaded} CEX 1m candles -> {args.db}"
        )
        return 0

    if args.cmd == "analyze":
        report = write_analysis_outputs(args.db, args.out)
        print(
            f"Wrote analysis for {report['metadata'].get('total_swaps')} swaps -> {args.out}"
        )
        return 0

    if args.cmd == "memo":
        generate_memo(args.metrics, args.out, use_llm=args.use_llm)
        print(f"Wrote LP deployment brief -> {args.out}")
        return 0

    if args.cmd == "verify":
        res = verify_memo_files(args.metrics, args.memo)
        if res.passed:
            print(f"VERIFIED: {res.checked_count} numeric claims matched metrics.json.")
            return 0
        print(
            f"FAILED: {len(res.unmatched)} unmatched numbers in {args.memo}: "
            f"{', '.join(res.unmatched)}",
            file=sys.stderr,
        )
        return 1

    if args.cmd == "demo-fixture":
        fixture_path = repo_root() / "tests" / "fixtures" / "sample_logs.json"
        nb, ns, nc = load_fixture_into_db(fixture_path, args.db)
        write_analysis_outputs(args.db, args.out)
        generate_memo(args.out / "metrics.json", args.out / "lp_brief.md", use_llm=False)
        print(
            f"Fixture run complete ({ns} swaps, {nb} blocks, {nc} CEX candles) -> {args.out}"
        )
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
