"""Language coverage, safe interpolation, and persisted language codes."""
import ast
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import engine
import server


class TestLanguages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node = shutil.which("node")

    def js(self, source, payload=None):
        if not self.node:
            self.skipTest("Node.js is needed for frontend language tests")
        prefix = "const I=require('./static/i18n.js'); const input=JSON.parse(require('fs').readFileSync(0,'utf8'));\n"
        p = subprocess.run([self.node, "-e", prefix + source], cwd=ROOT,
                           input=json.dumps(payload), text=True, capture_output=True, check=True)
        return json.loads(p.stdout)

    def test_ui_catalog_keys_and_parameters(self):
        result = self.js("""
const fs=require('fs'), vm=require('vm');
const base={}, shape=[];
for(const file of ['app','arena','home']) {
  const src=fs.readFileSync('./static/'+file+'.js','utf8');
  const raw=src.slice(src.indexOf('const T = ')+10,src.indexOf('\\n\\n  const I18N'));
  const T=vm.runInNewContext('('+raw.replace(/;\\s*$/,'')+')');
  if(Object.keys(T.zh).sort().join()!==Object.keys(T.en).sort().join()) shape.push(file+': zh and en keys differ');
  Object.assign(base,T.en);
}
const params=s=>Array.from(s.matchAll(/\\{([^}]+)\\}/g),m=>m[1]).sort().join(',');
const failures=shape;
for(const code of require('./static/locales.js').codes) for(const [key,text] of Object.entries(base)) {
  if(!I.ui[code][key]) failures.push(code+': missing '+key);
  else if(params(text)!==params(I.ui[code][key])) failures.push(code+': parameters '+key);
}
for(const [code,messages] of Object.entries(I.messages)) for(const [key,text] of Object.entries(messages)) {
  if(params(key)!==params(text)) failures.push(code+': message parameters '+key);
}
console.log(JSON.stringify(failures));
""")
        self.assertEqual(result, [])

    def test_every_backend_message_has_translations(self):
        keys = set()
        for file in ("engine.py", "server.py"):
            for node in ast.walk(ast.parse((ROOT / file).read_text())):
                if not isinstance(node, ast.Call) or len(node.args) < 2:
                    continue
                is_message = ((isinstance(node.func, ast.Name) and node.func.id in ("m", "warn"))
                              or (isinstance(node.func, ast.Attribute) and node.func.attr == "m"))
                if not is_message:
                    continue
                if isinstance(node.args[1], ast.Constant):
                    keys.add(node.args[1].value)
                elif isinstance(node.args[1], ast.JoinedStr):
                    key = next((kw.value.value for kw in node.keywords if kw.arg == "key"), None)
                    self.assertIsNotNone(key, f"{file}:{node.lineno} is missing stable message metadata")
                    keys.add(key)
        result = self.js("console.log(JSON.stringify(input.flatMap(key=>Object.keys(I.messages).filter(code=>!I.messages[code][key]).map(code=>code+': '+key))));", sorted(keys))
        self.assertEqual(result, [])

    def test_interpolation_and_legacy_results(self):
        messages = [
            engine.m("保留中文", "X0 can only carry 86,000, below the alliance's recommended 90,000; it is filled to capacity.",
                     key="{p0} can only carry {p1}, below the alliance's recommended {p2}; it is filled to capacity.",
                     args={"p0": "X0", "p1": "86,000", "p2": "90,000"}),
            engine.m("佐伊", "Zoe first skill level must be between 1 and 5",
                     key="{p0} must be between {p1} and {p2}",
                     args={"p0": "Zoe first skill level", "p1": "1", "p2": "5"}),
            {"zh": "旧提示", "en": "Keep X1 for the strongest rally and join as soon as it opens. If it's away, send X2 instead."},
            {"zh": "旧提示", "en": "Regular rally (join early)"},
            engine.m("人名", "Please choose Wrong token's first skill level",
                     key="Please choose {p0}'s first skill level", args={"p0": "Wrong token"}),
        ]
        output = self.js("console.log(JSON.stringify(Object.fromEntries(I.supported.filter(code=>!['zh','zh-Hant','en'].includes(code)).map(code=>[code,input.map(m=>I.message(m,code))]))));", messages)
        self.assertEqual(sorted(output), sorted(set(engine.SUPPORTED_LANGUAGES) - {"zh", "zh-Hant", "en"}))
        for code, rows in output.items():
            with self.subTest(language=code):
                for source, translated in zip(messages, rows):
                    self.assertNotEqual(translated, source["en"])
                    if code == "ja":  # Japanese uses kanji too: require kana and no Chinese source text instead.
                        self.assertRegex(translated, r"[\u3040-\u30ff]")
                        self.assertNotIn(source["zh"], translated)
                    else:
                        self.assertNotRegex(translated, r"[\u4e00-\u9fff]")
                    self.assertNotRegex(translated, r"\{p\d+\}")
                self.assertIn("86,000", rows[0])
                self.assertIn("90,000", rows[0])
                self.assertIn("Zoe", rows[1])
                self.assertIn("X2", rows[2])
                self.assertIn("Wrong token", rows[4], "A hero/leader name must not be translated as a message")
        self.assertEqual(self.js("console.log(JSON.stringify(I.message(input,'zh')));", messages[0]), "保留中文")
        self.assertEqual(self.js("console.log(JSON.stringify(I.message(input,'en')));", messages[0]), messages[0]["en"])
        # Traditional Chinese converts the Simplified text locally; names and numbers pass through unchanged.
        self.assertEqual(self.js("console.log(JSON.stringify(input.map(m=>I.message(m,'zh-Hant'))));", messages),
                         ["保留中文", "佐伊", "舊提示", "舊提示", "人名"])

    def test_browser_language_detection(self):
        result = self.js("console.log(JSON.stringify(input.map(list=>I.detect(list))));", [
            ["es-MX"], ["id-ID"], ["de-AT"], ["ru-RU"], ["zh-Hant"], ["fr-FR", "de-DE"], ["fr-FR"], ["in-ID"], [],
            ["ja-JP"], ["ko-KR"], ["pt-BR"], ["pt-PT"], ["ar-SA"], ["ar"], ["fr-FR", "ar-EG"],
            ["zh-TW"], ["zh-HK"], ["zh_Hant_MO"], ["zh-CN"], ["zh"], ["zh-SG"], ["zh-Hans-HK"], ["fr-FR", "zh-TW"]])
        self.assertEqual(result, ["es", "id", "de", "ru", "zh-Hant", "de", "en", "id", "en", "ja", "ko", "pt", "pt", "ar", "ar", "ar",
                                  "zh-Hant", "zh-Hant", "zh-Hant", "zh", "zh", "zh", "zh", "zh-Hant"])

    def test_only_arabic_reads_right_to_left(self):
        result = self.js("console.log(JSON.stringify(I.supported.filter(code=>I.rtl(code))));", None)
        self.assertEqual(result, ["ar"])
        self.assertEqual(self.js("console.log(JSON.stringify(Object.keys(I.names)));", None), list(engine.SUPPORTED_LANGUAGES))
        for page in ("index.html", "bear.html", "arena.html"):
            html = (ROOT / "static" / page).read_text(encoding="utf-8")
            self.assertEqual([code for code in engine.SUPPORTED_LANGUAGES if f'<option value="{code}" lang="{code}"' in html],
                             list(engine.SUPPORTED_LANGUAGES), page)

    def test_indonesian_does_not_use_hero_internal_id(self):
        result = self.js("console.log(JSON.stringify(I.supported.map(code=>I.heroName(input,code))));",
                         {"id": "zoe", "zh": "佐伊", "en": "Zoe"})
        self.assertEqual(result, ["佐伊" if code in ("zh", "zh-Hant") else "Zoe" for code in engine.SUPPORTED_LANGUAGES])
        self.assertEqual(self.js("console.log(JSON.stringify(I.heroName(input,'zh-Hant')));", {"id": "hilde", "zh": "希尔德", "en": "Hilde"}), "希爾德")

    def test_request_languages_and_meta(self):
        raw = {"player": {"name": "Language test"}, "inventory": {"inf": 10000},
               "base_capacity": 86000, "marches": 1, "heroes": {}}
        a, h = engine.load_alliance(), engine.load_heroes()
        for code in engine.SUPPORTED_LANGUAGES:
            self.assertEqual(engine.parse_input(dict(raw, lang=code), a, h)["lang"], code)
        self.assertEqual(engine.language("de-DE"), "de")
        self.assertEqual(engine.language("unsupported"), "zh")
        for value, code in (("zh-TW", "zh-Hant"), ("zh_HK", "zh-Hant"), ("zh-Hant-MO", "zh-Hant"), ("zh-Hant", "zh-Hant"),
                            ("zh-CN", "zh"), ("zh-Hans-HK", "zh"), ("zh", "zh"), (None, "zh")):
            self.assertEqual(engine.language(value), code, value)
        self.assertEqual(server.meta()["languages"], list(engine.SUPPORTED_LANGUAGES))

    def test_traditional_chinese_text(self):
        """zh-Hant converts the Simplified page and server text; every Chinese character in that text must be reviewed."""
        han = re.compile(r"[\u3400-\u9fff]")
        texts = self.js("""
const fs=require('fs'), vm=require('vm');
console.log(JSON.stringify(['app','arena','home'].flatMap(file=>{
  const src=fs.readFileSync('./static/'+file+'.js','utf8');
  const raw=src.slice(src.indexOf('const T = ')+10,src.indexOf('\\n\\n  const I18N'));
  return Object.values(vm.runInNewContext('('+raw.replace(/;\\s*$/,'')+')').zh);
})));
""") + ["语言"]  # app.js sets T.zh.language at startup.
        for file in ("engine.py", "server.py"):
            texts += [n.value for n in ast.walk(ast.parse((ROOT / file).read_text(encoding="utf-8")))
                      if isinstance(n, ast.Constant) and isinstance(n.value, str) and han.search(n.value)]

        def strings(o):
            if isinstance(o, str):
                yield o
            for v in (o.values() if isinstance(o, dict) else o if isinstance(o, list) else ()):
                yield from strings(v)
        for file in ("alliance.json", "heroes.json"):
            texts += [s for s in strings(json.loads((ROOT / file).read_text(encoding="utf-8"))) if han.search(s)]
        self.assertGreater(len(texts), 400)
        tables = self.js("console.log(JSON.stringify(I.hantTables));")
        chars, same = tables["chars"], tables["same"]
        simplified = set(chars[0::2])
        self.assertEqual(len(chars) % 2, 0)
        self.assertEqual(len(simplified), len(chars) // 2, "a Simplified character is listed twice")
        self.assertFalse(simplified & set(same), "a character is both converted and unchanged")
        unreviewed = sorted({c for s in texts for c in s if han.match(c)} - simplified - set(same))
        self.assertEqual(unreviewed, [], "review these characters, then add them to HANT_CHARS or HANT_SAME in static/i18n.js")
        converted = self.js("console.log(JSON.stringify(input.map(s=>I.toHant(s))));", texts)
        for source, out in zip(texts, converted):
            self.assertEqual(re.findall(r"\{[^}]*\}", source), re.findall(r"\{[^}]*\}", out), source)
            self.assertFalse(simplified & set(out), f"Simplified character left in: {out}")
        samples = {
            "出征容量": "出征容量", "复制方案": "複製方案", "恢复原方案": "恢復原方案", "游戏里显示": "遊戲裡顯示",
            "数据格式不对，请刷新页面再试。": "資料格式不對，請重新整理頁面再試。", "以游戏里显示的为准": "以遊戲裡顯示的為準",
            "苦修：攻击 +15%、防御 +10%（满级）": "苦修：攻擊 +15%、防禦 +10%（滿級）", "不可预测：40% 概率伤害 +50%": "不可預測：40% 機率傷害 +50%",
            "批量设置首技能": "批次設定首技能", "请直接联系管理员。": "請直接聯絡管理員。", "其余自动": "其餘自動", "希尔德": "希爾德",
            "马林": "馬林", "杰贝尔": "傑貝爾", "X1 · Lv5 · 86,000": "X1 · Lv5 · 86,000",
        }
        self.assertEqual(self.js("console.log(JSON.stringify(Object.keys(input).map(s=>I.toHant(s))));", samples), list(samples.values()))

    def test_feedback_keeps_language(self):
        old_data, old_path = server.DATA, server.DB_PATH
        with tempfile.TemporaryDirectory(prefix="bear-i18n-test-") as tmp:
            try:
                server.DATA = tmp
                server.DB_PATH = os.path.join(tmp, "bear.db")
                server.init_db()
                for code in engine.SUPPORTED_LANGUAGES:
                    status, _ = server.save_feedback({"text": "Language test", "lang": code})
                    self.assertEqual(status, 200)
                with sqlite3.connect(server.DB_PATH) as db:
                    langs = [row[0] for row in db.execute("SELECT lang FROM feedback ORDER BY id")]
                self.assertEqual(langs, list(engine.SUPPORTED_LANGUAGES))
            finally:
                server.DATA, server.DB_PATH = old_data, old_path


if __name__ == "__main__":
    unittest.main()
