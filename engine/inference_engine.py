"""Mesin inferensi: Forward Chaining + Certainty Factor (CF).

Forward chaining (data-driven)
    Penalaran bergerak maju dari fakta (gejala) ke kesimpulan. Aturan dijalankan
    per tahap: aturan yang hanya memakai gejala (tahap 1) lebih dulu, lalu aturan
    yang memakai fakta antara hasil tahap sebelumnya (tahap 2). Nomor tahap
    dihitung otomatis oleh knowledge_base.loader sehingga hasil tidak bergantung
    pada urutan penulisan aturan.

Certainty Factor (Shortliffe & Buchanan, 1975), hanya bukti positif:
    CF premis (kondisi DAN)  = min(CF semua kondisi)
    CF aturan                = CF premis x CF pakar
    CF gabungan (kesimpulan  = CF_lama + CF_baru x (1 - CF_lama)
    sama dari aturan beda)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from knowledge_base import KnowledgeBase


class InputError(ValueError):
    """Masukan pengguna tidak valid (kosong, id tidak dikenal, atau CF di luar rentang)."""


@dataclass(frozen=True)
class FiredRule:
    """Catatan satu aturan yang aktif, untuk fasilitas penjelasan."""

    rule_id: str
    stage: int
    conditions: tuple[str, ...]
    condition_cfs: tuple[float, ...]
    cf_premise: float  # min dari CF kondisi
    cf_expert: float  # bobot pakar
    cf_rule: float  # cf_premise x cf_expert
    conclusion: str
    cf_before: float  # CF konsekuensi sebelum aturan ini (0 bila baru)
    cf_after: float  # CF konsekuensi setelah digabung


@dataclass(frozen=True)
class Diagnosis:
    rank: int
    conclusion_id: str
    name: str
    cf: float
    label: str


@dataclass
class InferenceResult:
    inputs: dict[str, float]
    working_memory: dict[str, float]
    fired_rules: list[FiredRule] = field(default_factory=list)
    diagnoses: list[Diagnosis] = field(default_factory=list)

    @property
    def top(self) -> Diagnosis | None:
        return self.diagnoses[0] if self.diagnoses else None


# ---------------------------------------------------------------------------
# Fungsi dasar CF
# ---------------------------------------------------------------------------
def combine_cf(cf_old: float, cf_new: float) -> float:
    """Gabungkan dua CF positif untuk kesimpulan yang sama (komutatif, maksimum 1)."""
    return cf_old + cf_new * (1.0 - cf_old)


def validate_input(kb: KnowledgeBase, user_cf: dict[str, float]) -> dict[str, float]:
    """Periksa masukan dan kembalikan hanya gejala yang dialami (CF > 0).

    Raises:
        InputError: bila kosong, id tidak dikenal, bukan angka, atau di luar 0..1.
    """
    if not user_cf:
        raise InputError("Belum ada gejala yang dipilih.")
    known = kb.symptom_ids()
    cleaned: dict[str, float] = {}
    for symptom_id, value in user_cf.items():
        if symptom_id not in known:
            raise InputError(f"Gejala tidak dikenal: {symptom_id!r}")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InputError(f"Nilai keyakinan {symptom_id} harus berupa angka, bukan {value!r}")
        if not 0.0 <= value <= 1.0:
            raise InputError(f"Nilai keyakinan {symptom_id} harus antara 0 dan 1, bukan {value}")
        if value > 0:
            cleaned[symptom_id] = float(value)
    if not cleaned:
        raise InputError("Semua gejala bernilai 0; pilih minimal satu gejala yang benar-benar dialami.")
    return cleaned


# ---------------------------------------------------------------------------
# Inferensi
# ---------------------------------------------------------------------------
def infer(kb: KnowledgeBase, user_cf: dict[str, float]) -> InferenceResult:
    """Jalankan forward chaining + CF.

    Args:
        kb: basis pengetahuan yang sudah divalidasi.
        user_cf: {id_gejala: keyakinan pengguna 0..1}.

    Returns:
        InferenceResult. Bila tidak ada kesimpulan yang dapat ditarik, `diagnoses`
        kosong (bukan error): pemanggil menampilkan pesan "belum cukup bukti".
    """
    working_memory = validate_input(kb, user_cf)
    inputs = dict(working_memory)
    fired: list[FiredRule] = []

    last_stage = max(kb.stage_of_rule.values(), default=0)
    for stage in range(1, last_stage + 1):
        for rule in (r for r in kb.rules if kb.stage_of_rule[r.id] == stage):
            # Aturan aktif hanya bila SEMUA kondisinya sudah ada di working memory.
            if not all(c in working_memory for c in rule.conditions):
                continue
            condition_cfs = tuple(working_memory[c] for c in rule.conditions)
            cf_premise = min(condition_cfs)  # operator DAN -> minimum
            cf_rule = cf_premise * rule.cf  # kalikan dengan bobot pakar
            cf_before = working_memory.get(rule.conclusion, 0.0)
            # Bukti baru untuk konsekuensi yang sama digabung, bukan ditimpa.
            cf_after = combine_cf(cf_before, cf_rule) if cf_before > 0 else cf_rule
            working_memory[rule.conclusion] = cf_after
            fired.append(
                FiredRule(
                    rule_id=rule.id,
                    stage=stage,
                    conditions=rule.conditions,
                    condition_cfs=condition_cfs,
                    cf_premise=cf_premise,
                    cf_expert=rule.cf,
                    cf_rule=cf_rule,
                    conclusion=rule.conclusion,
                    cf_before=cf_before,
                    cf_after=cf_after,
                )
            )

    scored = [
        (c, working_memory[c.id]) for c in kb.conclusions if working_memory.get(c.id, 0.0) > 0
    ]
    scored.sort(key=lambda pair: pair[1], reverse=True)
    diagnoses = [
        Diagnosis(rank, c.id, c.name, cf, kb.label_for_cf(cf))
        for rank, (c, cf) in enumerate(scored, start=1)
    ]
    return InferenceResult(inputs, working_memory, fired, diagnoses)
