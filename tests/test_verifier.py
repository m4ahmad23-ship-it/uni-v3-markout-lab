"""Tests for the zero-LLM deterministic numeric verifier gate."""

from __future__ import annotations

from pathlib import Path

from markout_lab.analyze import write_analysis_outputs
from markout_lab.cli import load_fixture_into_db
from markout_lab.memo import generate_memo
from markout_lab.verifier import verify_memo_files, verify_memo_text

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_logs.json"


def test_verifier_passes_grounded_memo_and_catches_hallucination(tmp_path: Path) -> None:
    db_path = tmp_path / "fixture.db"
    out_dir = tmp_path / "out"
    load_fixture_into_db(FIXTURE_PATH, db_path)
    metrics = write_analysis_outputs(db_path, out_dir)
    memo_path = out_dir / "lp_brief.md"
    memo_text = generate_memo(out_dir / "metrics.json", memo_path, use_llm=False)

    good = verify_memo_files(out_dir / "metrics.json", memo_path)
    assert good.passed is True
    assert good.checked_count >= 20
    assert good.unmatched == ()

    # Inject a single ungrounded/hallucinated number and assert the gate catches it.
    hallucinated = memo_text + "\nProjected annualised Sharpe ratio is 4.72 across all venues.\n"
    bad = verify_memo_text(hallucinated, metrics)
    assert bad.passed is False
    assert "4.72" in bad.unmatched
