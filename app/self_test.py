"""Menjalankan skenario uji (tests/test_cases.json) terhadap mesin inferensi.

Dipakai bersama oleh CLI (`python -m app.main --test`) dan unit test, sehingga
tabel hasil di README dan hasil unit test berasal dari sumber yang sama.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from engine import InputError, infer
from knowledge_base import KnowledgeBase

DEFAULT_CASES_PATH = Path(__file__).resolve().parent.parent / "tests" / "test_cases.json"


@dataclass(frozen=True)
class CaseOutcome:
    case_id: str
    name: str
    input_text: str
    expected_text: str
    actual_text: str
    passed: bool


def load_cases(path: Path | str = DEFAULT_CASES_PATH) -> tuple[float, list[dict]]:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return float(data["tolerance"]), data["cases"]


def _format_input(user_cf: dict[str, float]) -> str:
    return ", ".join(f"{k}={v:g}" for k, v in user_cf.items()) if user_cf else "(kosong)"


def _expected_text(kb: KnowledgeBase, expected: dict) -> str:
    if expected.get("error"):
        return "Pesan error (tidak crash)"
    if expected.get("no_conclusion"):
        return "Tidak ada kesimpulan"
    text = f"{kb.conclusion_by_id(expected['top']).name}, CF {expected['cf']:.4f}"
    for cid, cf in expected.get("others", {}).items():
        text += f"; {cid} {cf:.4f}"
    return text


def run_case(kb: KnowledgeBase, case: dict, tolerance: float) -> CaseOutcome:
    expected = case["expected"]
    base = dict(
        case_id=case["id"],
        name=case["name"],
        input_text=_format_input(case["input"]),
        expected_text=_expected_text(kb, expected),
    )
    try:
        result = infer(kb, case["input"])
    except InputError as exc:
        return CaseOutcome(**base, actual_text=f"Error: {exc}", passed=bool(expected.get("error")))

    if expected.get("error"):
        return CaseOutcome(**base, actual_text="Tidak error (seharusnya error)", passed=False)

    top = result.top
    if top is None:
        return CaseOutcome(**base, actual_text="Tidak ada kesimpulan", passed=bool(expected.get("no_conclusion")))

    actual = f"{top.name}, CF {top.cf:.4f}"
    by_id = {d.conclusion_id: d.cf for d in result.diagnoses}
    for cid in expected.get("others", {}):
        actual += f"; {cid} {by_id.get(cid, 0.0):.4f}"
    passed = (
        not expected.get("no_conclusion")
        and top.conclusion_id == expected["top"]
        and abs(top.cf - expected["cf"]) <= tolerance
        and all(abs(by_id.get(cid, 0.0) - cf) <= tolerance for cid, cf in expected.get("others", {}).items())
    )
    return CaseOutcome(**base, actual_text=actual, passed=passed)


def run_all(kb: KnowledgeBase, path: Path | str = DEFAULT_CASES_PATH) -> list[CaseOutcome]:
    tolerance, cases = load_cases(path)
    return [run_case(kb, case, tolerance) for case in cases]
