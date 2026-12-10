#!/usr/bin/env python3
"""Server end-to-end tests using a temporary data directory: calculate, simulate, and inspect administrator data."""
import concurrent.futures
import csv
import io
import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import server  # noqa: E402


class TestServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        server.DATA = cls.tmp.name
        server.DB_PATH = os.path.join(cls.tmp.name, "bear.db")
        server.TOKEN_PATH = os.path.join(cls.tmp.name, "admin_token.txt")
        server.init_db()
        server.ADMIN_TOKEN = server.load_token()
        server.POOL = concurrent.futures.ThreadPoolExecutor(2)
        server.SLOTS = threading.BoundedSemaphore(4)
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        with open(os.path.join(HERE, "fixtures", "sample_profile.json"), encoding="utf-8") as f:
            cls.raw = json.load(f)
        cls.raw["player"] = {"name": "测试-服务器", "gid": "123"}
        cls.raw["stats"] = {"gems": {"arc": [4, 4, 4, 4, 4, 4]}, "hunt": "6",
                            "gear_hp": {"inf": [{"rarity": "legend", "plus": "70", "mastery": "2"}, {"rarity": "epic", "plus": "40"}]}}

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        server.POOL.shutdown()
        cls.tmp.cleanup()

    def setUp(self):
        server.FRATE = server.RateLimiter(6, 600)  # Give each test independent feedback/calculation rate limits.
        server.RATE = server.RateLimiter(server.RATE_MAX, server.RATE_WINDOW)
        server.PIN_FAILS.clear()
        server.RRATE = server.RateLimiter(50, 600)  # The recall limit itself is tested explicitly.

    def call_raw(self, path, data, admin=False):
        headers = {"Content-Type": "application/json"}
        if admin:
            headers["X-Admin-Token"] = server.ADMIN_TOKEN
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", headers=headers, data=data)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def small(self, name, gid, pin=None):
        """Use a smaller three-march request for speed."""
        raw = json.loads(json.dumps(self.raw))
        raw["marches"] = 3
        raw["player"] = {"name": name, "gid": gid}
        if pin is not None:
            raw["player"]["pin"] = pin
        return raw

    def remove(self, pred):
        st, summ = self.call("/api/admin/summary", admin=True)
        for mb in summ["members"]:
            if pred(mb):
                self.call("/api/admin/delete", {"id": mb["id"], "whole_member": True}, admin=True)

    def call(self, path, body=None, admin=False, ctype="application/json"):
        headers = {"Content-Type": ctype}
        if admin:
            headers["X-Admin-Token"] = server.ADMIN_TOKEN
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", headers=headers,
                                     data=None if body is None else json.dumps(body).encode("utf-8"))
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if r.headers.get_content_type() == "application/json" else raw)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def count(self, table):
        con = sqlite3.connect(server.DB_PATH)
        try:
            return con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        finally:
            con.close()

    def test_flow(self):
        st, meta = self.call("/api/meta")
        self.assertEqual(st, 200)
        allowed = {"amane", "chenko", "yeonwoo", "amadeus", "marlin", "hilde"}   # Marlin and Hilde since 2026-12-10.
        self.assertEqual({h["id"] for h in meta["heroes"] if h["can_lead"]}, allowed)
        self.assertIn("stats", meta)
        self.assertEqual(meta["version"], server.VERSION)
        self.assertEqual(sorted(h["id"] for h in meta["heroes"] if h["excl"]), ["helga", "jabel", "marlin", "zoe"])

        st, d = self.call("/api/plan", self.raw)
        self.assertEqual(st, 200)
        self.assertIn("sim", d["result"])
        self.assertEqual((self.count("submissions"), self.count("marches")), (1, 7))

        w = json.loads(json.dumps(self.raw))
        w["inventory"]["inf"] = 260000
        st, d2 = self.call("/api/whatif", w)
        self.assertEqual(st, 200)
        self.assertTrue(d2["result"]["fast"])
        for result in (d["result"], d2["result"]):
            joins = [x for x in result["marches"] if x["role"] != "self"]
            # The sample's own rally uses Marlin, so the other five leads head joining marches and only X6 goes without heroes.
            self.assertEqual({x["heroes"][0]["id"] for x in joins if x["heroes"]}, allowed - {"marlin"})
            self.assertEqual([x["name"] for x in joins if not x["heroes"]], ["X6"])
        self.assertEqual((self.count("submissions"), self.count("marches")), (1, 7), "试算不能存进数据库")

        st, bad = self.call("/api/whatif", dict(w, stats={"gems": {"inf": [1]}}))
        self.assertEqual(st, 400)
        self.assertIn("宝石", bad["error"]["zh"])

        self.assertEqual(self.call("/api/admin/summary")[0], 401)
        st, summ = self.call("/api/admin/summary", admin=True)
        self.assertEqual(st, 200)
        mb = summ["members"][0]
        self.assertEqual(mb["stats"]["gems"]["arc"], [4] * 6)
        self.assertIsNone(mb["stats"]["gems"]["inf"])
        self.assertEqual(mb["stats"]["gear_hp"]["inf"], [{"rarity": "legend", "plus": 70, "mastery": 2}, {"rarity": "epic", "plus": 40, "mastery": 0}])
        self.assertIsNone(mb["stats"]["gear_hp"]["cav"])
        self.assertTrue(mb["x0_stats"]["has_self"])
        self.assertGreater(mb["x0_stats"]["S"]["arc"], 1.0)
        self.assertEqual(len(mb["plan"]), 7)

        st, csv_bytes = self.call("/api/admin/export.csv", admin=True)
        text = csv_bytes.decode("utf-8-sig")
        self.assertIn("Own-rally factor Archers", text.splitlines()[0])
        exported = list(csv.reader(io.StringIO(text)))
        self.assertTrue(all(label.isascii() for label in exported[0]))
        self.assertIn("Your own rally", exported[1][-7])
        self.assertIn("Zoe", exported[1][-7])
        self.assertNotIn("自己开车", exported[1][-7])
        self.assertIn("4 4 4 4 4 4", text)
        head = exported[0]
        self.assertEqual(head.index("Armor & gloves Infantry"), head.index("Hero gear Archers") + 1)
        self.assertEqual(exported[1][head.index("Armor & gloves Infantry")], "Armor Legendary+70 Mastery 2; Gloves Epic+40")
        self.assertEqual(exported[1][head.index("Armor & gloves Cavalry")], "—")

        con = sqlite3.connect(server.DB_PATH)
        rows = con.execute("SELECT march, role_zh, inf + cav + arc, total FROM latest_marches ORDER BY idx").fetchall()
        stored = json.loads(con.execute("SELECT result FROM submissions").fetchone()[0])
        con.close()
        self.assertEqual(rows[0][:2], ("X0", "自己开车"))
        self.assertTrue(all(r[2] == r[3] for r in rows))
        self.assertNotIn("sim", stored)  # Browser simulation data is not persisted.

        st, out = self.call("/api/admin/delete", {"id": mb["id"], "whole_member": True}, admin=True)
        self.assertEqual(out["deleted"], 1)
        self.assertEqual((self.count("submissions"), self.count("marches")), (0, 0))


    def test_feedback(self):
        before = self.count("feedback")
        st, out = self.call("/api/feedback", {"name": " 测试\u0007成员 ", "kind": "bug", "lang": "zh",
                                              "text": "  X2 的兵数好像不对\r\n\r\n\r\n\r\n请看看\u200b  "})
        self.assertEqual((st, out), (200, {"ok": True}))
        self.assertEqual(self.count("feedback"), before + 1)
        self.assertEqual(self.call("/api/admin/feedback")[0], 401)
        st, fb = self.call("/api/admin/feedback", admin=True)
        self.assertEqual(st, 200)
        it = fb["items"][0]
        self.assertEqual((it["name"], it["kind"], it["text"], it["done"]), ("测试成员", "bug", "X2 的兵数好像不对\n\n请看看", False))
        self.assertGreaterEqual(fb["open"], 1)
        st, out = self.call("/api/admin/feedback", {"id": it["id"], "action": "done"}, admin=True)
        self.assertEqual((st, out["changed"]), (200, 1))
        st, fb = self.call("/api/admin/feedback", admin=True)
        self.assertTrue(next(x for x in fb["items"] if x["id"] == it["id"])["done"])
        self.assertEqual(self.call("/api/admin/feedback", {"id": it["id"], "action": "nope"}, admin=True)[0], 400)
        self.assertEqual(self.call("/api/admin/feedback", {"id": it["id"], "action": "delete"})[0], 401)
        st, out = self.call("/api/admin/feedback", {"id": it["id"], "action": "delete"}, admin=True)
        self.assertEqual(out["changed"], 1)
        self.assertEqual(self.count("feedback"), before)

    def test_feedback_validation(self):
        st, out = self.call("/api/feedback", {"text": " a "})
        self.assertEqual(st, 400)
        self.assertIn("2 个字", out["error"]["zh"])
        st, out = self.call("/api/feedback", {"text": "长" * 1001})
        self.assertEqual(st, 400)
        self.assertIn("1000", out["error"]["zh"])
        self.assertEqual(self.call("/api/feedback", ["not", "a", "dict"])[0], 400)
        self.assertEqual(self.call("/api/feedback", {"text": ["不是", "文字"]})[0], 400)
        st, _ = self.call("/api/feedback", {"text": "类型和名字格式不对也能存", "kind": ["idea"], "name": {"x": 1}})
        self.assertEqual(st, 200)
        st, fb = self.call("/api/admin/feedback", admin=True)
        it = next(x for x in fb["items"] if x["text"] == "类型和名字格式不对也能存")
        self.assertEqual((it["kind"], it["name"]), ("other", ""))
        self.call("/api/admin/feedback", {"id": it["id"], "action": "delete"}, admin=True)
        st, _ = self.call("/api/feedback", {"text": "没有类型也能存", "kind": "<script>"})
        self.assertEqual(st, 200)
        st, fb = self.call("/api/admin/feedback", admin=True)
        it = next(x for x in fb["items"] if x["text"] == "没有类型也能存")
        self.assertEqual((it["kind"], it["name"]), ("other", ""))
        self.call("/api/admin/feedback", {"id": it["id"], "action": "delete"}, admin=True)

    def test_feedback_rate_limit(self):
        ids = []
        for i in range(6):
            self.assertEqual(self.call("/api/feedback", {"text": f"第 {i} 条意见"})[0], 200)
        st, out = self.call("/api/feedback", {"text": "第 7 条意见"})
        self.assertEqual(st, 429)
        self.assertIn("频繁", out["error"]["zh"])
        st, fb = self.call("/api/admin/feedback", admin=True)
        ids = [x["id"] for x in fb["items"] if x["text"].endswith("条意见")]
        self.assertEqual(len(ids), 6)
        for i in ids:
            self.call("/api/admin/feedback", {"id": i, "action": "delete"}, admin=True)

    def test_json_only(self):
        """Reject non-JSON cross-site form submissions."""
        for path in ("/api/feedback", "/api/plan", "/api/whatif"):
            st, out = self.call(path, {"text": "跨站提交"}, ctype="text/plain")
            self.assertEqual(st, 415, path)
            self.assertIn("计算器页面", out["error"]["zh"])
        self.assertEqual(self.call("/api/feedback", {"text": "带 charset 也可以"}, ctype="application/json; charset=utf-8")[0], 200)
        st, fb = self.call("/api/admin/feedback", admin=True)
        for x in fb["items"]:
            if x["text"] == "带 charset 也可以":
                self.call("/api/admin/feedback", {"id": x["id"], "action": "delete"}, admin=True)


class TestServerAudit(TestServer):
    """Regression coverage for audit issues 4, 5, and 7, reusing the temporary-server fixture."""

    def test_flow(self):  # Do not rerun inherited test cases.
        pass

    test_feedback = test_feedback_validation = test_feedback_rate_limit = test_json_only = test_flow

    def test_robust_requests(self):
        """Non-object JSON bodies must return a clear 400 response rather than disconnecting (audit issue 7)."""
        for path, admin in (("/api/plan", False), ("/api/whatif", False), ("/api/feedback", False),
                            ("/api/admin/delete", True), ("/api/admin/feedback", True), ("/api/admin/pin", True)):
            for body in (b"null", b"[1, 2]", b"7", b'"x"'):
                st, out = self.call_raw(path, body, admin)
                self.assertEqual(st, 400, (path, body))
                self.assertIn("zh", out["error"])

    def test_joining_cap_input(self):
        """The joining cap travels with the request and is saved with the plan: missing = alliance default, blank = no cap."""
        cases = (("上限-缺省", ..., 79000, "79000"), ("上限-不限", None, None, "No cap"),
                 ("上限-空白", "", None, "No cap"), ("上限-十万", "100,000", 100000, "100000"))
        for name, cap, want, _ in cases:
            raw = self.small(name, "")
            if cap is not ...:
                raw["join_cap"] = cap
            st, d = self.call("/api/plan", raw)
            self.assertEqual((st, d["saved"], d["result"]["join_cap"]), (200, True, want), name)
            for x in d["result"]["marches"]:
                if x["role"] != "self":
                    self.assertEqual(x["limit"], x["capacity"] if want is None else min(x["capacity"], want), name)
        raw = self.small("上限-试算", "")
        raw["join_cap"] = None
        st, d = self.call("/api/whatif", raw)
        self.assertEqual((st, d["result"]["join_cap"]), (200, None))
        st, d = self.call("/api/plan", dict(self.small("上限-错", ""), join_cap=5000))
        self.assertEqual(st, 400)
        self.assertIn("10,000", d["error"]["zh"])

        con = sqlite3.connect(server.DB_PATH)
        con.row_factory = sqlite3.Row
        rows = {r["name"]: r for r in con.execute("SELECT *, 'n' || name AS k FROM submissions WHERE name LIKE '上限-%'")}
        limits = con.execute("""SELECT m.cap_limit, m.capacity FROM marches m JOIN submissions s ON s.id = m.submission_id
                                WHERE s.name = '上限-不限' AND m.role <> 'self'""").fetchall()
        con.close()
        self.assertEqual(set(rows), {name for name, *_ in cases})
        for name, _, want, _ in cases:
            self.assertEqual(json.loads(rows[name]["input"])["join_cap"], want, name)
        self.assertTrue(limits and all(lim == cap for lim, cap in limits))
        self.assertEqual(server.member_summary(rows["上限-不限"], {})["join_cap"], None)
        older = dict(rows["上限-缺省"])
        old_input = json.loads(older["input"])
        del old_input["join_cap"]
        older["input"] = json.dumps(old_input)
        self.assertEqual(server.member_summary(older, {})["join_cap"], "default")   # Saved before the field existed.

        st, csv_bytes = self.call("/api/admin/export.csv", admin=True)
        table = list(csv.reader(io.StringIO(csv_bytes.decode("utf-8-sig"))))
        col = table[0].index("Joining cap")
        self.assertEqual(table[0][col - 1], "Marches")
        cells = {r[1]: r[col] for r in table[1:]}
        for name, _, _, cell in cases:
            self.assertEqual(cells[name], cell, name)
        self.remove(lambda mb: mb["name"].startswith("上限-"))

    def test_spreadsheet_formula(self):
        """A name such as =1+1 must be exported as escaped spreadsheet text (audit issue 4)."""
        for name in ("=1+1", "+cmd", "-2+3", "@SUM(A1)"):
            st, d = self.call("/api/plan", self.small(name, ""))
            self.assertEqual((st, d["saved"]), (200, True))
        st, csv_bytes = self.call("/api/admin/export.csv", admin=True)
        names = [r[1] for r in list(csv.reader(io.StringIO(csv_bytes.decode("utf-8-sig"))))[1:]]
        for name in ("=1+1", "+cmd", "-2+3", "@SUM(A1)"):
            self.assertIn("'" + name, names)
            self.assertNotIn(name, names)
        self.remove(lambda mb: mb["name"] in ("=1+1", "+cmd", "-2+3", "@SUM(A1)"))

    def test_save_code(self):
        """A configured save code prevents impersonated profile updates while still showing a plan (audit issue 5)."""
        st, d = self.call("/api/plan", self.small("口令测试", "777001", "kq79xz"))
        self.assertEqual((st, d["saved"], d["pin_set"]), (200, True, True))
        n0 = self.count("submissions")
        st, d = self.call("/api/plan", self.small("冒名", "777001"))
        self.assertEqual((st, d["saved"]), (200, False))
        self.assertIn("没有保存", d["save_msg"]["zh"])
        self.assertEqual(len(d["result"]["marches"]), 3)
        st, d = self.call("/api/plan", self.small("冒名", "777001", "wrong9"))
        self.assertEqual(d["saved"], False)
        self.assertIn("口令不对", d["save_msg"]["zh"])
        self.assertEqual(self.call("/api/plan", self.small("冒名", "777001", "a b"))[0], 400)
        self.assertEqual(self.count("submissions"), n0)
        st, d = self.call("/api/plan", self.small("口令测试", "777001", " ｋｑ７９ｘｚ "))  # Accept full-width characters and surrounding spaces.
        self.assertEqual((d["saved"], d["pin_set"]), (True, False))
        self.assertEqual(self.count("submissions"), n0 + 1)
        con = sqlite3.connect(server.DB_PATH)
        dump = "\n".join(con.iterdump())
        con.close()
        self.assertNotIn("kq79xz", dump)  # Never persist the plaintext code.
        st, summ = self.call("/api/admin/summary", admin=True)
        mb = next(m for m in summ["members"] if m["gid"] == "777001")
        self.assertTrue(mb["has_pin"])
        self.assertEqual(self.call("/api/admin/pin", {"id": mb["id"]})[0], 401)
        st, out = self.call("/api/admin/pin", {"id": mb["id"]}, admin=True)
        self.assertEqual(out["changed"], 1)
        st, d = self.call("/api/plan", self.small("口令测试", "777001"))
        self.assertTrue(d["saved"])
        self.remove(lambda m: m["gid"] == "777001")

    def test_save_code_lockout(self):
        self.call("/api/plan", self.small("锁定测试", "777002", "good77"))
        for _ in range(server.PIN_FAIL_MAX):
            self.assertIn("口令不对", self.call("/api/plan", self.small("锁定测试", "777002", "bad777"))[1]["save_msg"]["zh"])
        d = self.call("/api/plan", self.small("锁定测试", "777002", "good77"))[1]
        self.assertEqual(d["saved"], False)
        self.assertIn("太多次", d["save_msg"]["zh"])
        self.remove(lambda m: m["gid"] == "777002")

    def recall(self, name, gid, pin):
        return self.call("/api/recall", {"player": {"name": name, "gid": gid, "pin": pin}, "lang": "zh"})

    def test_recall(self):
        """Loading last data returns the latest input saved with the save code, and nothing without it."""
        st, d = self.recall("记忆测试", "", "mem123")
        self.assertEqual((st, "还没设提交口令" in d["error"]["zh"]), (403, True))
        st, d = self.call("/api/plan", self.small("记忆测试", "", "mem123"))
        self.assertTrue(d["saved"] and d["pin_set"])
        later = self.small("记忆测试", "", "mem123")
        later["inventory"]["inf"] = 123456
        later["stats"]["gear_hp"]["cav"] = [None, {"rarity": "epic", "plus": "12"}]
        self.assertTrue(self.call("/api/plan", later)[1]["saved"])
        st, d = self.recall(" 记忆测试 ", "", " ｍｅｍ１２３ ")   # Same normalization as saving.
        self.assertEqual(st, 200)
        got = d["input"]
        self.assertEqual(set(got), {"name", "gid", "inventory", "base", "marches", "self_rally", "top_access", "owned", "x0", "stats"})
        self.assertEqual((got["name"], got["inventory"]["inf"], got["marches"]), ("记忆测试", 123456, 3))
        self.assertEqual(got["stats"]["gear_hp"]["inf"], [{"rarity": "legend", "plus": 70, "mastery": 2}, {"rarity": "epic", "plus": 40, "mastery": 0}])
        self.assertEqual(got["stats"]["gear_hp"]["cav"], [None, {"rarity": "epic", "plus": 12, "mastery": 0}])
        self.assertEqual(got["stats"]["gems"]["arc"], [4] * 6)
        self.assertTrue(got["owned"])
        self.assertIsInstance(d["saved_ms"], int)
        self.assertNotIn("mem123", json.dumps(d, ensure_ascii=False))
        # A wrong code returns only the error and counts toward the lockout shared with saving.
        st, d = self.recall("记忆测试", "", "mem124")
        self.assertEqual((st, set(d)), (403, {"error"}))
        self.assertIn("口令不对", d["error"]["zh"])
        self.assertEqual(len(server.PIN_FAILS[server.member_key("记忆测试", "")]), 1)
        for bad in ({"player": {"name": "记忆测试"}}, {"player": {"name": "", "gid": "", "pin": "mem123"}},
                    {"player": {"gid": "12a", "pin": "mem123"}}, {"player": {"name": "名" * 33, "pin": "mem123"}},
                    {"player": "x"}, ["x"]):
            with self.subTest(bad=bad):
                self.assertEqual(self.call("/api/recall", bad)[0], 400)
        self.remove(lambda m: m["name"] == "记忆测试")

    def test_recall_scope_and_limits(self):
        # Rows saved before the code was set were not protected by it, so they are never returned.
        self.assertTrue(self.call("/api/plan", self.small("旧资料测试", "777003"))[1]["saved"])
        with server.db() as con, con:
            con.execute("UPDATE submissions SET ts = '2000-01-01 00:00:00' WHERE gid = '777003'")
        self.assertEqual(server.check_pin(server.member_key("旧资料测试", "777003"), "old777"), "set")
        st, d = self.recall("", "777003", "old777")
        self.assertEqual((st, "还没存过" in d["error"]["zh"]), (404, True))
        # The same name without the ID is a different member and has no code.
        self.assertEqual(self.recall("旧资料测试", "", "old777")[0], 403)
        for _ in range(server.PIN_FAIL_MAX):
            self.assertEqual(self.recall("", "777003", "bad777")[0], 403)
        st, d = self.recall("", "777003", "old777")
        self.assertEqual((st, "太多次" in d["error"]["zh"]), (429, True))
        self.assertIn("太多次", self.call("/api/plan", self.small("旧资料测试", "777003", "old777"))[1]["save_msg"]["zh"])
        server.PIN_FAILS.clear()
        server.RRATE = server.RateLimiter(1, 600)
        self.assertEqual(self.recall("", "777003", "old777")[0], 404)
        st, d = self.recall("", "777003", "old777")
        self.assertEqual((st, "读取太频繁" in d["error"]["zh"]), (429, True))
        self.remove(lambda m: m["gid"] == "777003")

    def test_identity_flags(self):
        """Flag duplicate names and alternate names without changing ID/name identity semantics (audit issue 5)."""
        for name, gid in (("同名甲", ""), ("同名甲", "880001"), ("改名前", "880002"), ("改名后", "880002")):
            self.assertTrue(self.call("/api/plan", self.small(name, gid))[1]["saved"])
        st, summ = self.call("/api/admin/summary", admin=True)
        by = {(m["name"], m["gid"]): m for m in summ["members"]}
        self.assertEqual(by[("同名甲", "")]["same_name"], 1)
        self.assertEqual(by[("同名甲", "880001")]["same_name"], 1)
        self.assertEqual(by[("改名后", "880002")]["other_names"], ["改名前"])
        self.assertNotIn(("改名前", "880002"), by)
        self.remove(lambda m: m["gid"] in ("880001", "880002") or (m["name"] == "同名甲" and not m["gid"]))


if __name__ == "__main__":
    unittest.main()
