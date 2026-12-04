"""Antarmuka CLI sistem pakar diagnosis jaringan.

Cara pakai (dari folder proyek):
    python -m app.main                       # mode interaktif
    python -m app.main --list                # daftar gejala
    python -m app.main -s G01=1.0,G03=0.8    # mode non-interaktif (id=keyakinan)
    python -m app.main -s G01,G03 --trace    # tanpa keyakinan -> default "Yakin" (0.8)
    python -m app.main --test                # jalankan skenario uji
Modul ini hanya mengurus masukan/keluaran; semua penalaran ada di paket engine.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

# Agar `python app/main.py` juga bisa dijalankan dari folder proyek.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.self_test import run_all  # noqa: E402
from engine import (  # noqa: E402
    InputError,
    format_diagnoses,
    format_reasons,
    format_trace,
    infer,
)
from knowledge_base import KnowledgeBase, KnowledgeBaseError, load_knowledge_base  # noqa: E402

DEFAULT_CONFIDENCE = 0.8  # "Yakin"


# ---------------------------------------------------------------------------
# Parsing masukan
# ---------------------------------------------------------------------------
def parse_symptom_argument(kb: KnowledgeBase, text: str) -> dict[str, float]:
    """Ubah 'G01=1.0,G03' menjadi {'G01': 1.0, 'G03': 0.8}. Lempar InputError bila salah format."""
    result: dict[str, float] = {}
    for token in (t.strip() for t in text.split(",")):
        if not token:
            continue
        symptom_id, _, raw_value = token.partition("=")
        symptom_id = symptom_id.strip().upper()
        if raw_value.strip() == "":
            value = DEFAULT_CONFIDENCE
        else:
            try:
                value = float(raw_value)
            except ValueError as exc:
                raise InputError(f"Nilai keyakinan '{raw_value}' pada {symptom_id} bukan angka") from exc
        result[symptom_id] = value
    return result  # validasi id dan rentang dilakukan oleh engine.validate_input


def _resolve_choice(kb: KnowledgeBase, token: str) -> str | None:
    """Terima nomor urut ('3') atau id ('G03'); kembalikan id gejala atau None."""
    token = token.strip().upper()
    if token.isdigit():
        index = int(token)
        return kb.symptoms[index - 1].id if 1 <= index <= len(kb.symptoms) else None
    return token if token in kb.symptom_ids() else None


# ---------------------------------------------------------------------------
# Tampilan
# ---------------------------------------------------------------------------
def print_symptoms(kb: KnowledgeBase) -> None:
    print("Daftar gejala:")
    for number, symptom in enumerate(kb.symptoms, start=1):
        print(f"  {number:>2}. [{symptom.id}] {symptom.text}")


def show_result(kb: KnowledgeBase, user_cf: dict[str, float], trace: bool, as_json: bool) -> int:
    try:
        result = infer(kb, user_cf)
    except InputError as exc:
        print(f"Input tidak valid: {exc}", file=sys.stderr)
        return 2
    if as_json:
        payload = {
            "inputs": result.inputs,
            "diagnoses": [asdict(d) for d in result.diagnoses],
            "fired_rules": [asdict(f) for f in result.fired_rules],
            "working_memory": result.working_memory,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    print()
    print(format_diagnoses(kb, result))
    if result.top:
        print()
        print(format_reasons(kb, result))
    if trace:
        print()
        print(format_trace(kb, result))
    return 0


# ---------------------------------------------------------------------------
# Mode interaktif
# ---------------------------------------------------------------------------
def _ask(prompt: str) -> str | None:
    """input() yang aman terhadap Ctrl+D / Ctrl+C; None berarti pengguna berhenti."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def ask_symptoms(kb: KnowledgeBase) -> dict[str, float] | None:
    """Minta gejala dan keyakinan. Ulangi sampai valid; None bila pengguna keluar."""
    print_symptoms(kb)
    while True:
        answer = _ask("\nPilih gejala (nomor atau id, pisahkan koma), 'q' untuk keluar: ")
        if answer is None or answer.strip().lower() in {"q", "keluar"}:
            return None
        if not answer.strip():
            print("Belum ada gejala yang dipilih. Contoh: 1,3,5 atau G01,G03")
            continue
        chosen: list[str] = []
        invalid: list[str] = []
        for token in answer.split(","):
            if not token.strip():
                continue
            symptom_id = _resolve_choice(kb, token)
            if symptom_id is None:
                invalid.append(token.strip())
            elif symptom_id not in chosen:
                chosen.append(symptom_id)
        if invalid:
            print(f"Pilihan tidak valid: {', '.join(invalid)}. Gunakan nomor 1-{len(kb.symptoms)} atau id seperti G01.")
            continue
        if chosen:
            break
        print("Belum ada gejala yang dipilih.")

    labels = list(kb.confidence_scale)
    print("\nSeberapa yakin Anda? " + ", ".join(f"{i}={label}" for i, (label, _) in enumerate(labels, 1)))
    user_cf: dict[str, float] = {}
    for symptom_id in chosen:
        default_index = next(i for i, (_, v) in enumerate(labels, 1) if v == DEFAULT_CONFIDENCE)
        while True:
            reply = _ask(f"  {symptom_id} {kb.describe(symptom_id)[:55]} [1-{len(labels)}, Enter={default_index}]: ")
            if reply is None:
                return None
            reply = reply.strip()
            if reply == "":
                user_cf[symptom_id] = DEFAULT_CONFIDENCE
                break
            if reply.isdigit() and 1 <= int(reply) <= len(labels):
                user_cf[symptom_id] = labels[int(reply) - 1][1]
                break
            print(f"    Masukkan angka 1-{len(labels)} atau tekan Enter.")
    return user_cf


def interactive(kb: KnowledgeBase, trace: bool) -> int:
    print(f"=== Sistem Pakar: {kb.domain} ===")
    print("Hasil bersifat dugaan awal untuk keperluan edukasi, bukan pengganti teknisi jaringan.\n")
    while True:
        user_cf = ask_symptoms(kb)
        if user_cf is None:
            print("Sampai jumpa.")
            return 0
        show_result(kb, user_cf, trace, as_json=False)
        again = _ask("\nDiagnosa kasus lain? (y/n): ")
        if again is None or again.strip().lower() not in {"y", "ya"}:
            print("Sampai jumpa.")
            return 0
        print()


# ---------------------------------------------------------------------------
# Mode uji
# ---------------------------------------------------------------------------
def run_self_test(kb: KnowledgeBase) -> int:
    outcomes = run_all(kb)
    for o in outcomes:
        status = "SESUAI" if o.passed else "TIDAK SESUAI"
        print(f"[{status}] {o.case_id} {o.name}")
        print(f"    input    : {o.input_text}")
        print(f"    harapan  : {o.expected_text}")
        print(f"    aktual   : {o.actual_text}")
    passed = sum(o.passed for o in outcomes)
    print(f"\nHasil: {passed}/{len(outcomes)} skenario sesuai")
    return 0 if passed == len(outcomes) else 1


# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.main",
        description="Sistem pakar diagnosis gangguan jaringan (forward chaining + certainty factor).",
    )
    parser.add_argument("-s", "--symptoms", help="gejala non-interaktif, mis. G01=1.0,G03=0.8")
    parser.add_argument("--list", action="store_true", help="tampilkan daftar gejala lalu keluar")
    parser.add_argument("--trace", action="store_true", help="tampilkan jejak perhitungan langkah demi langkah")
    parser.add_argument("--json", action="store_true", help="keluaran JSON (dengan --symptoms)")
    parser.add_argument("--test", action="store_true", help="jalankan skenario uji tests/test_cases.json")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        kb = load_knowledge_base()
    except KnowledgeBaseError as exc:
        print(f"Basis pengetahuan bermasalah: {exc}", file=sys.stderr)
        return 3

    if args.list:
        print_symptoms(kb)
        return 0
    if args.test:
        return run_self_test(kb)
    if args.symptoms is not None:
        try:
            user_cf = parse_symptom_argument(kb, args.symptoms)
        except InputError as exc:
            print(f"Input tidak valid: {exc}", file=sys.stderr)
            return 2
        return show_result(kb, user_cf, args.trace, args.json)
    return interactive(kb, args.trace)


if __name__ == "__main__":
    sys.exit(main())
