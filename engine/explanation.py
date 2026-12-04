"""Fasilitas penjelasan (explanation facility).

Mengubah InferenceResult menjadi teks yang menjawab tiga pertanyaan pengguna:
  - APA kesimpulannya dan seberapa yakin sistem?          -> format_diagnoses
  - MENGAPA kesimpulan itu? (fakta terpenuhi, aturan aktif) -> format_reasons
  - BAGAIMANA angkanya dihitung?                           -> format_trace
Modul ini tidak menghitung apa pun; ia hanya menyajikan catatan dari mesin inferensi.
"""

from __future__ import annotations

from knowledge_base import KnowledgeBase

from .inference_engine import FiredRule, InferenceResult

NO_CONCLUSION_MESSAGE = (
    "Belum ada kesimpulan yang dapat ditarik dari gejala tersebut. "
    "Tambahkan gejala lain yang Anda alami (mis. kondisi lampu modem atau hasil ping) lalu coba lagi."
)


def _name(kb: KnowledgeBase, item_id: str) -> str:
    return f"{item_id} {kb.describe(item_id)}"


def format_diagnoses(kb: KnowledgeBase, result: InferenceResult) -> str:
    """Peringkat semua kesimpulan beserta CF dan tingkat keyakinan verbalnya."""
    if not result.top:
        return NO_CONCLUSION_MESSAGE
    lines = ["Hasil diagnosis (urut dari paling mungkin):"]
    for d in result.diagnoses:
        lines.append(f"  {d.rank}. {d.name}  |  CF = {d.cf:.4f} ({d.cf * 100:.1f}%)  |  {d.label}")
    top = result.top
    if top.cf < 0.4:
        lines.append("  Catatan: keyakinan masih rendah. Tambahkan gejala lain atau naikkan keyakinan gejala.")
    conclusion = kb.conclusion_by_id(top.conclusion_id)
    lines += ["", f"Penjelasan: {conclusion.description}", "Solusi yang disarankan:"]
    lines += [f"  - {step}" for step in conclusion.solutions]
    return "\n".join(lines)


def _supporting_rules(result: InferenceResult, target: str) -> list[FiredRule]:
    """Aturan aktif yang mendukung `target`, termasuk rantai fakta antara di belakangnya."""
    needed = {target}
    support: list[FiredRule] = []
    for fired in reversed(result.fired_rules):  # mundur dari kesimpulan ke gejala
        if fired.conclusion in needed:
            support.append(fired)
            needed.update(fired.conditions)
    return list(reversed(support))


def format_reasons(kb: KnowledgeBase, result: InferenceResult) -> str:
    """Fakta terpenuhi dan aturan aktif yang mendukung kesimpulan teratas."""
    top = result.top
    if not top:
        return ""
    support = _supporting_rules(result, top.conclusion_id)
    symptoms_used = sorted({c for f in support for c in f.conditions if c in result.inputs})
    lines = [f"Mengapa \"{top.name}\"?", "  Fakta terpenuhi (gejala yang Anda laporkan):"]
    for symptom_id in symptoms_used:
        lines.append(f"    - {_name(kb, symptom_id)} (keyakinan {result.inputs[symptom_id]:.1f})")
    derived = sorted({f.conclusion for f in support if f.conclusion != top.conclusion_id})
    if derived:
        lines.append("  Fakta antara yang disimpulkan sistem:")
        for fact_id in derived:
            lines.append(f"    - {_name(kb, fact_id)} (CF {result.working_memory[fact_id]:.4f})")
    lines.append("  Aturan aktif:")
    for f in support:
        conditions = " DAN ".join(f.conditions)
        lines.append(f"    - {f.rule_id} (tahap {f.stage}): JIKA {conditions} MAKA {f.conclusion}  [bobot pakar {f.cf_expert:.2f}]")
    return "\n".join(lines)


def format_trace(kb: KnowledgeBase, result: InferenceResult) -> str:
    """Jejak perhitungan lengkap semua aturan aktif, tahap demi tahap."""
    if not result.fired_rules:
        return "Tidak ada aturan yang aktif."
    lines = ["Jejak inferensi (forward chaining + CF):"]
    for stage in sorted({f.stage for f in result.fired_rules}):
        lines.append(f"  Tahap {stage}")
        for f in (x for x in result.fired_rules if x.stage == stage):
            cond = " DAN ".join(f"{c}({cf:.4f})" for c, cf in zip(f.conditions, f.condition_cfs))
            lines.append(
                f"    {f.rule_id}: JIKA {cond} MAKA {f.conclusion}\n"
                f"        CF aturan = min({', '.join(f'{c:.4f}' for c in f.condition_cfs)}) x {f.cf_expert:.2f}"
                f" = {f.cf_premise:.4f} x {f.cf_expert:.2f} = {f.cf_rule:.4f}"
            )
            if f.cf_before > 0:
                lines.append(
                    f"        Gabung: {f.cf_before:.4f} + {f.cf_rule:.4f} x (1 - {f.cf_before:.4f})"
                    f" = {f.cf_after:.4f}  -> {f.conclusion}"
                )
            else:
                lines.append(f"        -> {f.conclusion} = {f.cf_after:.4f}")
    return "\n".join(lines)
