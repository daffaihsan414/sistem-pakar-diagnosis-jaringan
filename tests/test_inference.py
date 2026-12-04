"""Unit test. Jalankan dari folder proyek: python -m unittest discover -s tests -v"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import parse_symptom_argument  # noqa: E402
from app.self_test import load_cases, run_case  # noqa: E402
from engine import (  # noqa: E402
    InputError,
    combine_cf,
    format_diagnoses,
    format_reasons,
    format_trace,
    infer,
)
from knowledge_base import KnowledgeBaseError, load_knowledge_base  # noqa: E402
from knowledge_base.loader import DEFAULT_PATH  # noqa: E402

KB = load_knowledge_base()


class TestKnowledgeBase(unittest.TestCase):
    def test_ukuran_basis_pengetahuan(self):
        self.assertEqual(len(KB.symptoms), 15)
        self.assertEqual(len(KB.facts), 4)
        self.assertEqual(len(KB.conclusions), 8)
        self.assertEqual(len(KB.rules), 27)

    def test_tahap_aturan(self):
        stages = KB.stage_of_rule
        self.assertEqual(stages["R01"], 1)
        self.assertEqual(stages["R18"], 2)
        for rule in KB.rules:
            for condition in rule.conditions:
                if condition.startswith("F"):
                    self.assertGreater(stages[rule.id], 1, rule.id)

    def _load_modified(self, mutate):
        data = json.loads(DEFAULT_PATH.read_text(encoding="utf-8"))
        mutate(data)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "kb.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            return load_knowledge_base(path)

    def test_validator_menolak_kondisi_tidak_dikenal(self):
        with self.assertRaises(KnowledgeBaseError):
            self._load_modified(lambda d: d["rules"][0].update({"if": ["G99"]}))

    def test_validator_menolak_bobot_di_luar_rentang(self):
        with self.assertRaises(KnowledgeBaseError):
            self._load_modified(lambda d: d["rules"][0].update({"cf": 1.5}))

    def test_validator_menolak_aturan_duplikat(self):
        with self.assertRaises(KnowledgeBaseError):
            self._load_modified(lambda d: d["rules"].append({"id": "R99", "if": ["G01"], "then": "F01", "cf": 0.5}))

    def test_validator_menolak_siklus(self):
        def add_cycle(d):
            d["rules"].append({"id": "R98", "if": ["F02"], "then": "F03", "cf": 0.5})
            d["rules"].append({"id": "R99", "if": ["F03"], "then": "F02", "cf": 0.5})

        with self.assertRaises(KnowledgeBaseError):
            self._load_modified(add_cycle)

    def test_berkas_tidak_ada(self):
        with self.assertRaises(KnowledgeBaseError):
            load_knowledge_base("/tidak/ada/kb.json")


class TestCertaintyFactor(unittest.TestCase):
    def test_gabungan(self):
        self.assertAlmostEqual(combine_cf(0.5, 0.5), 0.75)
        self.assertAlmostEqual(combine_cf(0.48, 0.36), 0.6672)

    def test_gabungan_komutatif_dan_maksimum_satu(self):
        self.assertAlmostEqual(combine_cf(0.3, 0.6), combine_cf(0.6, 0.3))
        self.assertLessEqual(combine_cf(0.99, 0.99), 1.0)

    def test_label(self):
        self.assertEqual(KB.label_for_cf(0.9), "Sangat tinggi")
        self.assertEqual(KB.label_for_cf(0.36), "Rendah")
        self.assertTrue(KB.label_for_cf(0.1).startswith("Sangat rendah"))


class TestInference(unittest.TestCase):
    def test_urutan_tahap(self):
        fired = [f.rule_id for f in infer(KB, {"G04": 1.0, "G01": 1.0}).fired_rules]
        self.assertLess(fired.index("R01"), fired.index("R18"))

    def test_aturan_tidak_aktif_bila_kondisi_kurang(self):
        fired = {f.rule_id for f in infer(KB, {"G05": 1.0}).fired_rules}
        self.assertEqual(fired, {"R02"})

    def test_tanpa_kesimpulan_bukan_error(self):
        result = infer(KB, {"G05": 1.0})
        self.assertIsNone(result.top)
        self.assertIn("Belum ada kesimpulan", format_diagnoses(KB, result))

    def test_urutan_masukan_tidak_memengaruhi_hasil(self):
        a = infer(KB, {"G01": 1.0, "G03": 0.8, "G14": 0.6})
        b = infer(KB, {"G14": 0.6, "G03": 0.8, "G01": 1.0})
        self.assertEqual([(d.conclusion_id, round(d.cf, 9)) for d in a.diagnoses],
                         [(d.conclusion_id, round(d.cf, 9)) for d in b.diagnoses])

    def test_cf_tidak_melebihi_satu_untuk_semua_gejala(self):
        result = infer(KB, {s.id: 1.0 for s in KB.symptoms})
        for d in result.diagnoses:
            self.assertLessEqual(d.cf, 1.0)

    def test_gejala_cf_nol_diabaikan(self):
        result = infer(KB, {"G01": 0.0, "G10": 0.8})
        self.assertNotIn("G01", result.inputs)

    def test_penjelasan_memuat_fakta_dan_aturan(self):
        result = infer(KB, {"G12": 1.0, "G06": 0.8})
        reasons = format_reasons(KB, result)
        self.assertIn("G12", reasons)
        self.assertIn("R21", reasons)
        self.assertIn("F03", reasons)
        self.assertIn("Gabung:", format_trace(KB, result))


class TestValidasiInput(unittest.TestCase):
    def test_kosong(self):
        with self.assertRaises(InputError):
            infer(KB, {})

    def test_semua_nol(self):
        with self.assertRaises(InputError):
            infer(KB, {"G01": 0.0})

    def test_id_tidak_dikenal(self):
        with self.assertRaises(InputError):
            infer(KB, {"G99": 1.0})

    def test_di_luar_rentang(self):
        for bad in (1.5, -0.1):
            with self.assertRaises(InputError):
                infer(KB, {"G01": bad})

    def test_bukan_angka(self):
        with self.assertRaises(InputError):
            infer(KB, {"G01": "tinggi"})
        with self.assertRaises(InputError):
            infer(KB, {"G01": True})


class TestParserCLI(unittest.TestCase):
    def test_parser(self):
        self.assertEqual(parse_symptom_argument(KB, "G01=1.0, g03"), {"G01": 1.0, "G03": 0.8})

    def test_parser_nilai_bukan_angka(self):
        with self.assertRaises(InputError):
            parse_symptom_argument(KB, "G01=abc")


class TestSkenario(unittest.TestCase):
    def test_semua_skenario_sesuai_hitungan_manual(self):
        tolerance, cases = load_cases()
        self.assertGreaterEqual(len(cases), 10)
        for case in cases:
            with self.subTest(case["id"]):
                outcome = run_case(KB, case, tolerance)
                self.assertTrue(outcome.passed, f"{outcome.case_id}: {outcome.actual_text}")


if __name__ == "__main__":
    unittest.main()
