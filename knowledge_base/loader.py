"""Pemuat dan validator basis pengetahuan (knowledge_base/rules.json).

Tanggung jawab modul ini hanya satu: membaca JSON, mengubahnya menjadi objek
bertipe, dan memastikan basis pengetahuan konsisten SEBELUM dipakai mesin
inferensi. Dengan begitu kesalahan data (typo id, bobot di luar rentang,
aturan berputar) ketahuan di awal, bukan menghasilkan diagnosis yang salah.

Pemeriksaan yang dilakukan:
  1. Semua id (gejala, fakta antara, kesimpulan, aturan) unik.
  2. Setiap kondisi aturan mengacu ke gejala atau fakta antara yang ada.
  3. Konsekuensi aturan hanya boleh fakta antara atau kesimpulan (bukan gejala).
  4. Bobot pakar berada pada rentang 0 < cf <= 1.
  5. Tidak ada dua aturan dengan kondisi dan konsekuensi sama (bebas duplikat/konflik).
  6. Setiap kesimpulan dihasilkan minimal satu aturan.
  7. Tidak ada siklus: setiap aturan dapat diberi nomor tahap (stage).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PATH = Path(__file__).with_name("rules.json")


class KnowledgeBaseError(ValueError):
    """Basis pengetahuan tidak valid atau tidak dapat dibaca."""


@dataclass(frozen=True)
class Symptom:
    id: str
    text: str


@dataclass(frozen=True)
class Fact:
    """Fakta antara: hasil penalaran tahap awal yang dipakai aturan lain."""

    id: str
    text: str


@dataclass(frozen=True)
class Conclusion:
    id: str
    name: str
    description: str
    solutions: tuple[str, ...]


@dataclass(frozen=True)
class Rule:
    id: str
    conditions: tuple[str, ...]  # semua harus terpenuhi (operator DAN)
    conclusion: str  # id fakta antara atau kesimpulan
    cf: float  # bobot pakar


@dataclass(frozen=True)
class KnowledgeBase:
    domain: str
    references: tuple[str, ...]
    confidence_scale: tuple[tuple[str, float], ...]
    certainty_labels: tuple[tuple[float, str], ...]  # urut menurun menurut batas bawah
    symptoms: tuple[Symptom, ...]
    facts: tuple[Fact, ...]
    conclusions: tuple[Conclusion, ...]
    rules: tuple[Rule, ...]
    stage_of_rule: dict[str, int] = field(default_factory=dict)

    # ---- pencarian cepat ----
    def symptom_ids(self) -> set[str]:
        return {s.id for s in self.symptoms}

    def conclusion_by_id(self, conclusion_id: str) -> Conclusion:
        return next(c for c in self.conclusions if c.id == conclusion_id)

    def describe(self, item_id: str) -> str:
        """Teks yang mudah dibaca untuk id gejala/fakta antara/kesimpulan."""
        for group in (self.symptoms, self.facts):
            for item in group:
                if item.id == item_id:
                    return item.text
        for conclusion in self.conclusions:
            if conclusion.id == item_id:
                return conclusion.name
        return item_id

    def label_for_cf(self, cf: float) -> str:
        for minimum, label in self.certainty_labels:
            if cf >= minimum:
                return label
        return self.certainty_labels[-1][1]


def _require(data: dict, key: str) -> object:
    if key not in data:
        raise KnowledgeBaseError(f"Kunci '{key}' tidak ditemukan pada basis pengetahuan")
    return data[key]


def _compute_stages(rules: tuple[Rule, ...]) -> dict[str, int]:
    """Tahap aturan = 1 + tahap terdalam dari kondisinya (gejala bertahap 0).

    Aturan tahap 1 hanya memakai gejala. Aturan tahap 2 memakai fakta antara
    hasil tahap 1, dan seterusnya. Siklus (A butuh B, B butuh A) ditolak.
    """
    producers: dict[str, list[Rule]] = {}
    for rule in rules:
        producers.setdefault(rule.conclusion, []).append(rule)

    fact_depth: dict[str, int] = {}
    rule_stage: dict[str, int] = {}
    in_progress: set[str] = set()

    def depth_of_fact(fact_id: str) -> int:
        if fact_id not in producers:
            return 0  # gejala: masukan langsung dari pengguna
        if fact_id in fact_depth:
            return fact_depth[fact_id]
        if fact_id in in_progress:
            raise KnowledgeBaseError(f"Siklus aturan terdeteksi pada '{fact_id}'")
        in_progress.add(fact_id)
        depth = max(stage_of(rule) for rule in producers[fact_id])
        in_progress.discard(fact_id)
        fact_depth[fact_id] = depth
        return depth

    def stage_of(rule: Rule) -> int:
        if rule.id not in rule_stage:
            rule_stage[rule.id] = 1 + max(depth_of_fact(c) for c in rule.conditions)
        return rule_stage[rule.id]

    return {rule.id: stage_of(rule) for rule in rules}


def _validate(kb: KnowledgeBase) -> None:
    all_ids = (
        [s.id for s in kb.symptoms]
        + [f.id for f in kb.facts]
        + [c.id for c in kb.conclusions]
        + [r.id for r in kb.rules]
    )
    duplicates = {i for i in all_ids if all_ids.count(i) > 1}
    if duplicates:
        raise KnowledgeBaseError(f"Id tidak unik: {sorted(duplicates)}")

    inputs = {s.id for s in kb.symptoms}
    derived = {f.id for f in kb.facts} | {c.id for c in kb.conclusions}
    seen_signatures: set[tuple[tuple[str, ...], str]] = set()

    for rule in kb.rules:
        if not rule.conditions:
            raise KnowledgeBaseError(f"{rule.id}: aturan tanpa kondisi")
        for condition in rule.conditions:
            if condition not in inputs | derived:
                raise KnowledgeBaseError(f"{rule.id}: kondisi '{condition}' tidak dikenal")
        if rule.conclusion not in derived:
            raise KnowledgeBaseError(
                f"{rule.id}: konsekuensi '{rule.conclusion}' harus fakta antara atau kesimpulan"
            )
        if not 0 < rule.cf <= 1:
            raise KnowledgeBaseError(f"{rule.id}: bobot cf {rule.cf} di luar rentang (0, 1]")
        signature = (tuple(sorted(rule.conditions)), rule.conclusion)
        if signature in seen_signatures:
            raise KnowledgeBaseError(f"{rule.id}: duplikat aturan dengan kondisi dan konsekuensi sama")
        seen_signatures.add(signature)

    produced = {r.conclusion for r in kb.rules}
    for conclusion in kb.conclusions:
        if conclusion.id not in produced:
            raise KnowledgeBaseError(f"Kesimpulan {conclusion.id} tidak dihasilkan aturan manapun")
    for value in (v for _, v in kb.confidence_scale):
        if not 0 < value <= 1:
            raise KnowledgeBaseError(f"Nilai skala keyakinan {value} di luar rentang (0, 1]")


def load_knowledge_base(path: Path | str = DEFAULT_PATH) -> KnowledgeBase:
    """Baca dan validasi basis pengetahuan; lempar KnowledgeBaseError bila bermasalah."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as exc:
        raise KnowledgeBaseError(f"Berkas basis pengetahuan tidak ditemukan: {path}") from exc
    except json.JSONDecodeError as exc:
        raise KnowledgeBaseError(f"Format JSON salah di {path}: {exc}") from exc

    try:
        meta = _require(data, "metadata")
        rules = tuple(
            Rule(r["id"], tuple(r["if"]), r["then"], float(r["cf"])) for r in _require(data, "rules")
        )
        kb = KnowledgeBase(
            domain=meta["domain"],
            references=tuple(meta["references"]),
            confidence_scale=tuple((s["label"], float(s["value"])) for s in _require(data, "confidence_scale")),
            certainty_labels=tuple(
                sorted(((float(x["min"]), x["label"]) for x in _require(data, "certainty_labels")), reverse=True)
            ),
            symptoms=tuple(Symptom(s["id"], s["text"]) for s in _require(data, "symptoms")),
            facts=tuple(Fact(f["id"], f["text"]) for f in _require(data, "facts")),
            conclusions=tuple(
                Conclusion(c["id"], c["name"], c["description"], tuple(c["solutions"]))
                for c in _require(data, "conclusions")
            ),
            rules=rules,
        )
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, KnowledgeBaseError):
            raise
        raise KnowledgeBaseError(f"Struktur basis pengetahuan tidak lengkap/salah: {exc!r}") from exc

    _validate(kb)
    object.__setattr__(kb, "stage_of_rule", _compute_stages(kb.rules))
    return kb
