"""Regression cases for localized numbers and inactive rally fields."""
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import engine
import number_input


class TestNumberInput(unittest.TestCase):
    def js(self, function, cases):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is needed to compare browser and server parsing")
        script = "const N=require('./static/numbers.js');const a=JSON.parse(require('fs').readFileSync(0,'utf8'));"
        script += "console.log(JSON.stringify(a.map(args=>N[process.argv[1]](...args))));"
        output = subprocess.run([node, "-e", script, function], cwd=ROOT,
                                input=json.dumps(cases), text=True, capture_output=True, check=True)
        return json.loads(output.stdout)

    def test_decimal_separators_and_sums(self):
        cases = [["8,1", lang] for lang in engine.SUPPORTED_LANGUAGES]
        cases += [["8.1", lang] for lang in engine.SUPPORTED_LANGUAGES]
        cases += [["34+34", "zh"], ["34,5+34,5", "de"], ["３４＋３４", "zh"],
                  ["8,1%", "ru"], ["1.234,5", "de"], ["1,234.5", "en"],
                  ["1\u202f234,5", "ru"], ["1,234", "en"], ["1,234", "de"],
                  [8.1, "de"], ["", "id"], [None, "zh"]]
        expected = [8.1] * (2 * len(engine.SUPPORTED_LANGUAGES)) + [68, 69, 68, 8.1, 1234.5, 1234.5, 1234.5, 1234, 1.234, 8.1, "", ""]
        self.assertEqual(self.js("sum", cases), expected)
        self.assertEqual([number_input.sum_number(value, lang) for value, lang in cases], expected)

    def test_invalid_numbers_are_not_silently_reinterpreted(self):
        values = ["1,23,4", "1..2", "12 34", "8,1,2", "1+", "1++2", "abc", "Infinity", "NaN", "1e3", "8%1", "9" * 309, "9" * 306, True, [], {}]
        cases = [[value, "de"] for value in values]
        self.assertEqual(self.js("sum", cases), [None] * len(values))
        for value in values:
            with self.subTest(value=value), self.assertRaises(ValueError):
                number_input.sum_number(value, "de")
        with self.assertRaises(ValueError):
            number_input.sum_number(10**1000)

    def test_integer_grouping_preserves_identifiers_and_rejects_fractions(self):
        values = ["86,000", "86.000", "86 000", "86\u00a0000", "１，０００", "000123", "1,000,000", "1.000.000", "1,5", "1.5", "12 34", "1,23", True]
        expected = ["86000", "86000", "86000", "86000", "1000", "000123", "1000000", "1000000", None, None, None, None, None]
        self.assertEqual(self.js("integer", [[value] for value in values]), expected)
        self.assertEqual([number_input.integer(value) for value in values], expected)

    def test_browser_formatted_counts_round_trip(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is needed for Intl formatting")
        langs = ['zh-CN', 'en-US', 'es-ES', 'id-ID', 'de-DE', 'ru-RU', 'ja-JP', 'ko-KR', 'pt-BR', 'ar-u-nu-latn', 'ar-EG-u-nu-arab']
        code = "const N=require('./static/numbers.js');const out=[];for(const lang of " + json.dumps(langs) + ")for(const n of [0,1000,86000,214678,5000000])out.push(N.integer(n.toLocaleString(lang)));console.log(JSON.stringify(out));"
        out = subprocess.run([node, "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(out.stdout), [str(n) for n in [0, 1000, 86000, 214678, 5000000]] * len(langs))

    def test_arabic_digits_and_portuguese_decimals(self):
        cases = [["١٢٦٬٤١٠", "ar"], ["۸۶۰۰۰", "ar"], ["٨٫١٪", "ar"], ["٣٤+٣٤", "ar"], ["126،410", "ar"], ["8.1", "ar"],
                 ["8,1", "pt"], ["1.234,5", "pt"], ["126.410", "pt"], ["8,1%", "pt"]]
        expected = [126410, 86000, 8.1, 68, 126410, 8.1, 8.1, 1234.5, 126410, 8.1]
        self.assertEqual(self.js("sum", cases), expected)
        self.assertEqual([number_input.sum_number(value, lang) for value, lang in cases], expected)
        self.assertEqual(self.js("integer", [["١٢٦٬٤١٠"], ["٨٫١"]]), ["126410", None])
        self.assertEqual([number_input.integer("١٢٦٬٤١٠"), number_input.integer("٨٫١")], ["126410", None])

    def test_cross_runtime_fraction_examples(self):
        rng = random.Random(1129)
        cases = []
        for _ in range(100):
            value = f"{rng.randrange(300)}.{rng.randrange(1000):03}"
            lang = rng.choice(engine.SUPPORTED_LANGUAGES)
            if lang in ("es", "id", "de", "ru", "pt"):
                value = value.replace(".", ",")
            cases.append([value, lang])
        js = self.js("sum", cases)
        for (value, lang), result in zip(cases, js):
            self.assertAlmostEqual(number_input.sum_number(value, lang), result, places=8)

    def test_request_percentage_keeps_canonical_json_numbers(self):
        alliance, heroes = engine.load_alliance(), engine.load_heroes()
        raw = {"player": {"name": "Localized input"}, "inventory": {"inf": "120.000"},
               "base_capacity": "86.000", "marches": 1, "heroes": {}, "self_rally": True, "lang": "de"}
        for value in ("8,1", "8.1", 8.1):
            inp = engine.parse_input(dict(raw, stats={"lord": {"inf": value}}), alliance, heroes)
            self.assertEqual(inp["stats"]["lord"]["inf"], 8.1)
            self.assertEqual(inp["inventory"]["inf"], 120000)
            self.assertEqual(inp["base"], 86000)
        for value in (1e308, -1e308, "9" * 309):
            with self.subTest(value=value), self.assertRaises(engine.InputError):
                engine.parse_input(dict(raw, stats={"lord": {"inf": value}}), alliance, heroes)

    def test_inactive_rally_fields_are_ignored_but_hunt_is_validated(self):
        raw = {"player": {"name": "Inactive stats"}, "inventory": {"inf": 120000},
               "base_capacity": 86000, "marches": 1, "self_rally": False, "heroes": {},
               "x0": {"inf": "not-owned"},
               "stats": {"lord": {"inf": 999999}, "gear": {"inf": ["bad"]},
                         "master": "bad", "set": 999, "gaze": 99, "hunt": 3}}
        a, h = engine.load_alliance(), engine.load_heroes()
        inp = engine.parse_input(raw, a, h)
        self.assertTrue(inp["ignored_self_stats"])
        self.assertEqual(inp["x0"]["inf"], "auto")
        self.assertEqual(inp["stats"]["hunt"], 3)
        self.assertIsNone(inp["stats"]["lord"]["inf"])
        self.assertIsNone(inp["stats"]["gear"]["inf"])
        self.assertIsNone(inp["stats"]["master"])
        with self.assertRaises(engine.InputError):
            engine.parse_input(dict(raw, stats={"hunt": 99}), a, h)
        with self.assertRaises(engine.InputError):
            engine.parse_input(dict(raw, self_rally=True), a, h)


if __name__ == "__main__":
    unittest.main()
