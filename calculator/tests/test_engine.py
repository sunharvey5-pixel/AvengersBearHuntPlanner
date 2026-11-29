#!/usr/bin/env python3
"""计算核心的测试。运行：cd calculator && python3 -m unittest discover -s tests -v   （约 40 秒）"""
import json
import math
import os
import random
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import engine  # noqa: E402
import kingshot_bear_allocator as kba  # noqa: E402

T = kba.TYPES
ALLIANCE = engine.load_alliance()
HEROES = engine.load_heroes()
BY_ID = {h["id"]: h for h in HEROES}


def my_account():
    with open(os.path.join(HERE, "my_account.json"), encoding="utf-8") as f:
        return json.load(f)


def check_rules(tc, raw, res):
    """不论输入是什么，结果都必须满足的规则。"""
    inp = engine.parse_input(raw, ALLIANCE, HEROES)
    seen = set()
    for x in res["marches"]:
        ids = [h["id"] for h in x["heroes"]]
        kinds = [BY_ID[h]["type"] for h in ids]
        tc.assertEqual(len(kinds), len(set(kinds)), f"{x['name']} 有同兵种英雄")
        tc.assertFalse(seen & set(ids), f"{x['name']} 的英雄被重复使用")
        seen |= set(ids)
        tc.assertLessEqual(x["total"], x["limit"])
        tc.assertTrue(all(v >= 0 for v in x["troops"].values()))
        if x["role"] != "self":
            tc.assertLessEqual(x["limit"], ALLIANCE["join_cap"])
            if ids:
                lead = BY_ID[ids[0]]
                tc.assertTrue(lead["s1"]["offensive"] is True and lead["rarity"] != "R", f"{x['name']} 首位不合格：{lead['zh']}")
                tc.assertTrue(x["heroes"][0]["lead"])
        cap = inp["base"] + sum(inp["owned"][h]["cap"] for h in ids)
        tc.assertEqual(x["capacity"], cap)
    for t in T:
        tc.assertLessEqual(res["used"][t], inp["inventory"][t])
        tc.assertEqual(res["used"][t] + res["idle"][t], inp["inventory"][t])
    limits = sum(x["limit"] for x in res["marches"])
    if limits >= sum(inp["inventory"].values()):
        tc.assertEqual(sum(res["idle"].values()), 0, "容量够却有兵闲置")
    lbs = [0 if x["role"] == "self" else min(ALLIANCE["join_min"], x["limit"]) for x in res["marches"]]
    if sum(lbs) <= sum(inp["inventory"].values()):
        for x, lb in zip(res["marches"], lbs):
            tc.assertGreaterEqual(x["total"], lb, f"{x['name']} 低于联盟推荐")


class TestSolver(unittest.TestCase):
    def test_fast_solver_matches_original_and_reproduces_v73(self):
        """快速版和原工具逐位一致；用 V7.3 的阵容重算，得到的就是 bear_config.json 里 fixed 的数。"""
        raw = my_account()
        inp = engine.parse_input(raw, ALLIANCE, HEROES)
        roles = engine.plan_roles(inp, ALLIANCE)
        v73 = [["zoe", "jabel", "marlin"], ["chenko", "saul"], ["yeonwoo", "petra", "howard"],
               ["amane", "fahd", "forrest"], ["amadeus", "hilde", "diana"], [], []]
        cfg, marches, cap, lim, lbs, _, _ = engine.build_model(inp, roles, v73, ALLIANCE)
        lo, hi = kba.bounds(cfg, marches, lim)
        x_old, _ = kba.solve_robust(cfg, marches, lim, lo, hi, lbs=lbs)
        x_new = engine.robust_solve(cfg, marches, lim, lo, hi, lbs=lbs)
        self.assertEqual(max(abs(x_old[i][t] - x_new[i][t]) for i in range(7) for t in T), 0.0)
        plan = kba.round_plan(x_new, cfg, lim, lo, hi, 100, lbs)
        with open(os.path.join(os.path.dirname(ROOT), "bear_config.json"), encoding="utf-8") as f:
            fixed = json.load(f)["fixed"]
        for i in range(7):
            self.assertEqual([plan[i][t] for t in T], fixed[f"X{i}"], f"X{i}")


class TestMyAccount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = my_account()
        cls.res, cls.inp = engine.compute(cls.raw)

    def test_rules(self):
        check_rules(self, self.raw, self.res)

    def test_heroes(self):
        ms = self.res["marches"]
        self.assertEqual([h["id"] for h in ms[0]["heroes"]], ["zoe", "jabel", "marlin"])
        self.assertEqual(ms[1]["heroes"][0]["id"], "amane")      # Lv5 攻击类排在杀伤类前（lead_order）
        self.assertEqual({ms[2]["heroes"][0]["id"], ms[3]["heroes"][0]["id"]}, {"chenko", "yeonwoo"})
        self.assertEqual(ms[4]["heroes"][0]["id"], "amadeus")    # Lv4 杀伤类在 Lv4 敌方受伤类前
        self.assertEqual(ms[5]["heroes"][0]["id"], "petra")
        self.assertEqual(ms[6]["heroes"][0]["id"], "jaeger")

    def test_numbers(self):
        ms = self.res["marches"]
        self.assertEqual(sum(self.res["idle"].values()), 0)
        for x in ms[1:]:
            self.assertGreaterEqual(x["total"], 90000)
            self.assertTrue(all(v % 100 == 0 for v in x["troops"].values()), x["name"])
        self.assertEqual(ms[1]["total"], 100000)
        self.assertEqual([s["zh"][:4] for s in self.res["dispatch"]][0], "每波开始")


def profile(**kw):
    raw = {"lang": "zh", "player": {"name": "测试"}, "inventory": {"inf": 120000, "cav": 110000, "arc": 90000},
           "base_capacity": 70000, "marches": 4, "self_rally": True, "top_access": True,
           "x0": {"inf": "auto", "cav": "auto", "arc": "auto"}, "heroes": {}}
    raw.update(kw)
    return raw


class TestCases(unittest.TestCase):
    def test_x0_does_not_take_needed_leads(self):
        raw = profile(heroes={"chenko": {"s1": 5}, "amane": {"s1": 5}, "yeonwoo": {"s1": 5},
                              "howard": {}, "gordon": {}, "quinn": {}})
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        self.assertEqual([h["id"] for h in res["marches"][0]["heroes"]], ["howard", "gordon", "quinn"])
        self.assertEqual([x["heroes"][0]["id"] for x in res["marches"][1:]], ["amane", "chenko", "yeonwoo"])

    def test_x0_manual_pick_is_respected(self):
        raw = profile(heroes={"chenko": {"s1": 5}, "amane": {"s1": 5}}, x0={"inf": "none", "cav": "chenko", "arc": "auto"})
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        # 琴科是成员指定的，照放；雨音是参加队唯一剩下的首位，「自动」不拿它
        self.assertEqual([h["id"] for h in res["marches"][0]["heroes"]], ["chenko"])
        self.assertEqual(res["marches"][1]["heroes"][0]["id"], "amane")

    def test_blue_and_unverified_heroes_never_lead(self):
        raw = profile(heroes={"seth": {}, "forrest": {}, "edwin": {}, "olive": {}, "hilde": {}, "fahd": {}}, self_rally=False)
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        self.assertTrue(all(not x["heroes"] for x in res["marches"]))
        text = " ".join(n["zh"] for n in res["notes"])
        self.assertIn("没有合适的首位英雄", text)
        self.assertIn("希尔德", text)

    def test_no_top_access_and_no_self(self):
        raw = profile(top_access=False, self_rally=False, marches=5, heroes={"chenko": {"s1": 4}})
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        roles = [x["role"] for x in res["marches"]]
        self.assertNotIn("top", roles)
        self.assertNotIn("self", roles)
        self.assertEqual(roles[0], "second")

    def test_single_self_march(self):
        raw = profile(marches=1, heroes={"zoe": {"s1": 5}})
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        self.assertEqual(res["marches"][0]["role"], "self")

    def test_not_enough_troops_for_recommendation(self):
        raw = profile(inventory={"inf": 60000, "cav": 50000, "arc": 40000}, marches=6)
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        self.assertIn("总兵力不够", " ".join(n["zh"] for n in res["notes"]))

    def test_zero_of_one_type(self):
        raw = profile(inventory={"inf": 0, "cav": 150000, "arc": 150000}, marches=3)
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        self.assertEqual(res["used"]["inf"], 0)

    def test_random_profiles(self):
        rnd = random.Random(2355)
        for k in range(12):
            owned = {}
            for h in HEROES:
                if rnd.random() < 0.5:
                    owned[h["id"]] = {"cap": rnd.choice([11000, 12500, 13190, 13470]), "s1": rnd.randint(1, 5)}
            raw = profile(inventory={t: rnd.randint(0, 300000) for t in T}, base_capacity=rnd.randint(40000, 120000),
                          marches=rnd.randint(1, 8), self_rally=rnd.random() < 0.8, top_access=rnd.random() < 0.6,
                          heroes=owned)
            if sum(raw["inventory"].values()) == 0:
                raw["inventory"]["arc"] = 1000
            with self.subTest(k=k):
                res, _ = engine.compute(raw)
                check_rules(self, raw, res)


class TestInputErrors(unittest.TestCase):
    def bad(self, **kw):
        with self.assertRaises(engine.InputError):
            engine.compute(profile(**kw))

    def test_errors(self):
        self.bad(player={"name": ""})
        self.bad(player={"name": "x" * 33})
        self.bad(player={"name": "a", "gid": "12ab"})
        self.bad(inventory={"inf": -1, "cav": 0, "arc": 0})
        self.bad(inventory={"inf": 0, "cav": 0, "arc": 0})
        self.bad(inventory={"inf": "abc", "cav": 0, "arc": 0})
        self.bad(base_capacity=500)
        self.bad(marches=0)
        self.bad(marches=9)
        self.bad(heroes={"chenko": {}})                  # 进攻类英雄没填首技能等级
        self.bad(heroes={"chenko": {"s1": 6}})
        self.bad(x0={"inf": "zoe", "cav": "auto", "arc": "auto"})  # 没有这名英雄
        self.bad(heroes={"zoe": {"s1": 5}}, x0={"inf": "auto", "cav": "zoe", "arc": "auto"})  # 兵种不对

    def test_unknown_hero_ignored(self):
        res, inp = engine.compute(profile(heroes={"nobody": {"s1": 5}}))
        self.assertEqual(inp["owned"], {})

    def test_stat_errors(self):
        self.bad(stats={"gems": {"inf": [3, 3]}})                              # 宝石要 6 颗
        self.bad(stats={"gems": {"inf": [3, 3, 3, 3, 3, 12]}})                 # 最高 Lv11
        self.bad(stats={"lord": {"cav": "abc"}})
        self.bad(stats={"lord": {"cav": -1}})
        self.bad(stats={"gear": {"arc": {"rarity": "gold", "plus": 3}}})
        self.bad(stats={"gear": {"arc": {"rarity": "legend", "plus": 999}}})
        self.bad(stats={"excl": {"inf": 11}})
        self.bad(stats={"hunt": 12})
        self.bad(stats={"gaze": 8})
        self.bad(stats={"master": "x"})


# ------------------------------------------------------------------ 自开队属性
TABLES = engine.load_tables()
REF = ALLIANCE["stats_reference"]


def ref_stats():
    """管理员本人的属性，全部明确填上。"""
    return {"gear": {t: dict(REF["gear"][t]) for t in T}, "excl": dict(REF["excl"]), "lord": dict(REF["lord"]),
            "gems": {t: list(REF["gems"][t]) for t in T}, "set": REF["set"], "master": REF["master"],
            "hunt": REF["hunt"], "gaze": REF["gaze"]}


class TestStats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, _ = engine.compute(my_account())

    def plans(self, res):
        return [x["troops"] for x in res["marches"]]

    def test_gear_formula_matches_game(self):
        hg = TABLES["hero_gear"]
        for rarity, plus, mastery, want in [("legend", 0, 0, 15.0), ("legend", 7, 0, 17.45), ("legend", 50, 0, 32.5),
                                            ("legend", 60, 1, 39.6), ("legend", 80, 4, 60.2), ("epic", 0, 0, 9.0), ("epic", 50, 0, 19.5)]:
            self.assertAlmostEqual(engine.gear_piece({"rarity": rarity, "plus": plus, "mastery": mastery}, hg), want, places=9)

    def test_reference_matches_battle_report(self):
        """管理员的属性换算回去，和白狮战报「加成详情」（扣掉当时英雄装备、加上现在的）对得上。"""
        refm = engine.reference_model(ALLIANCE, TABLES, BY_ID)
        for t, a in (("inf", 393.9), ("cav", 380.6), ("arc", 405.6)):
            self.assertAlmostEqual(refm["A"][t], a, places=6)
        # 白狮战报杀伤 219.2/199.1/218.1 是带 18% 史诗装备的；换成佐伊/杰贝尔/马林的装备和专属
        for t, report, gear, excl in (("inf", 219.2, 79.2, 24), ("cav", 199.1, 120.4, 10), ("arc", 218.1, 120.4, 36)):
            self.assertAlmostEqual(refm["L"][t], report - 18 + gear + excl, places=6)
        self.assertEqual(refm["rally"], 10.0)  # 马林 +6 → 无敌舰队 Lv3

    def test_blank_or_same_as_admin_is_exactly_v73(self):
        for stats in ({}, ref_stats()):
            raw = my_account()
            raw["stats"] = stats
            res, _ = engine.compute(raw)
            self.assertEqual(res["sim"]["S"][0], [1.0, 1.0, 1.0])
            self.assertEqual(self.plans(res), self.plans(self.base))

    def test_explicit_ones_are_bit_identical(self):
        raw = my_account()
        inp = engine.parse_input(raw, ALLIANCE, HEROES)
        roles = engine.plan_roles(inp, ALLIANCE)
        team = engine.assign_heroes(inp, roles, ALLIANCE, HEROES)
        cfg, marches, cap, lim, lbs, _, _ = engine.build_model(inp, roles, team, ALLIANCE)
        lo, hi = kba.bounds(cfg, marches, lim)
        a = engine.robust_solve(cfg, marches, lim, lo, hi, lbs=lbs, iters=60, min_iters=0)
        b = engine.robust_solve(cfg, marches, lim, lo, hi, lbs=lbs, iters=60, min_iters=0,
                                S=[{t: 1.0 for t in T} for _ in marches])
        self.assertEqual(a, b)

    def test_weaker_rally_gets_fewer_troops(self):
        raw = my_account()
        raw["stats"] = {"gems": {t: [1] * 6 for t in T}, "lord": {t: 30 for t in T}, "excl": {"arc": 0}, "gaze": 0}
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        S = res["sim"]["S"][0]
        self.assertTrue(all(s < 1 for s in S))
        self.assertTrue(all(s == 1.0 for row in res["sim"]["S"][1:] for s in row))  # 参加别人的车不受影响
        self.assertLess(res["marches"][0]["total"], self.base["marches"][0]["total"])

    def test_stronger_rally_gets_more_troops(self):
        raw = my_account()
        st = ref_stats()
        st["gems"] = {t: [8] * 6 for t in T}
        st["excl"] = {"inf": 10, "cav": 10, "arc": 10}
        raw["stats"] = st
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        self.assertTrue(all(s > 1 for s in res["sim"]["S"][0]))
        self.assertGreater(res["marches"][0]["total"], self.base["marches"][0]["total"])

    def test_hunting_instinct_only_scales(self):
        raw = my_account()
        raw["stats"] = {"hunt": 11}
        res, _ = engine.compute(raw)
        self.assertEqual(res["sim"]["S"][0], [1.0, 1.0, 1.0])
        self.assertAlmostEqual(res["sim"]["P"], 1.30)
        self.assertEqual(self.plans(res), self.plans(self.base))

    def test_no_self_rally_note(self):
        raw = profile(self_rally=False, stats={"gems": {"inf": [5] * 6}}, heroes={"chenko": {"s1": 4}})
        res, _ = engine.compute(raw)
        self.assertEqual(res["sim"]["self"], -1)
        self.assertIn("只算了狩猎本能", " ".join(n["zh"] for n in res["notes"]))

    def test_exclusive_of_unverified_or_missing_hero(self):
        # 自开队没放盾兵英雄，却填了盾兵专属 → 提示没算进去
        raw = profile(heroes={"chenko": {"s1": 4}, "saul": {}}, x0={"inf": "none", "cav": "auto", "arc": "saul"},
                      stats={"excl": {"inf": 5, "arc": 4}})
        res, _ = engine.compute(raw)
        text = " ".join(n["zh"] for n in res["notes"])
        self.assertIn("自开队没有盾兵英雄", text)
        self.assertIn("萨洛的专属装备数值还没在游戏里核对", text)
        self.assertTrue(res["sim"]["x0"]["excl_ref"]["arc"])

    def test_fast_mode_close_to_full(self):
        raw = my_account()
        full, _ = engine.compute(raw)
        fast, _ = engine.compute(raw, fast=True)
        check_rules(self, raw, fast)
        sim = full["sim"]
        models = [tuple(k) for k in sim["models"]]
        scen = [(p, W, j) for p, W, j in sim["scen"]]
        S = [dict(zip(T, row)) for row in sim["S"]]
        vf = engine.plan_value([x["troops"] for x in full["marches"]], models, scen, S)
        vq = engine.plan_value([x["troops"] for x in fast["marches"]], models, scen, S)
        self.assertLess(abs(math.exp(vq - vf) - 1), 0.001)

    def test_polish_fixes_rounding_loss_in_top_rally(self):
        """取整把最强车弄成 99,800 的情况：微调后补满 100,000，而且整体不会变差。"""
        raw = my_account()
        raw["stats"] = {"gear": {"arc": {"rarity": "epic", "plus": 50}}, "excl": {"arc": 3}, "lord": {"arc": 34},
                        "gems": {"arc": [2, 2, 2, 2, 2, 0]}, "hunt": 5}
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        self.assertEqual(res["marches"][1]["total"], 100000)


class TestJsModel(unittest.TestCase):
    """网页 static/model.js 的公式要和 engine.py 一致。"""

    def test_js_matches_python(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("没有 node")
        res, inp = engine.compute(my_account())
        sim = res["sim"]
        slot = {t: (sim["slot"][t] or {}).get("id") for t in T}
        effs = [sim["eff"]]
        rnd = random.Random(11)
        for _ in range(25):
            e = json.loads(json.dumps(sim["eff"]))
            for t in T:
                e["gear"][t] = []
                for _ in range(2):  # 头盔、鞋子分开
                    pc = {"rarity": rnd.choice(["none", "epic", "legend"]), "plus": rnd.randint(0, 100), "mastery": rnd.randint(0, 6)}
                    if pc["rarity"] != "legend":
                        pc["mastery"] = 0
                    e["gear"][t].append(pc)
                e["excl"][t] = rnd.choice([None, rnd.randint(0, 10)])
                e["lord"][t] = round(rnd.uniform(0, 90), 2)
                e["gems"][t] = [rnd.randint(0, 11) for _ in range(6)]
            e["set"], e["master"] = rnd.choice([0, 4.5, 5]), round(rnd.uniform(0, 20), 2)
            e["hunt"], e["gaze"] = rnd.randint(0, 11), rnd.randint(0, 7)
            effs.append(e)
        want = [engine.stats_from_eff(e, slot, ALLIANCE, TABLES, BY_ID) for e in effs]
        plan = [[x["troops"][t] for t in T] for x in res["marches"]]
        script = ("const BM = require(process.argv[1]); const inp = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                  "const out = inp.effs.map((e) => BM.stats(e, inp.sim));"
                  "const d = BM.dvals(inp.sim, inp.plan, inp.sim.S);"
                  "console.log(JSON.stringify({out, d, r: BM.ratio(inp.sim, d, d, 1, 1)}));")
        p = subprocess.run([node, "-e", script, os.path.join(ROOT, "static", "model.js")],
                           input=json.dumps({"effs": effs, "sim": sim, "plan": plan}), capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        got = json.loads(p.stdout)
        for w, g in zip(want, got["out"]):
            for t in T:
                self.assertAlmostEqual(g["S"][t], w["S"][t], places=12)
            self.assertAlmostEqual(g["P"], w["P"], places=12)
        self.assertEqual(got["r"], 1)
        # 每个情景的伤害与 Python 一致
        models = [tuple(k) for k in sim["models"]]
        S = [dict(zip(T, row)) for row in sim["S"]]
        troops = [x["troops"] for x in res["marches"]]
        per = [[sum(k[1 + T.index(t)] * S[i][t] * max(troops[i][t], 0) ** k[0] for t in T) for i in range(len(troops))] for k in models]
        for (p_, W, j), d in zip(sim["scen"], got["d"]):
            self.assertAlmostEqual(d / sum(W[i] * per[j][i] for i in range(len(troops))), 1.0, places=12)


class TestReplan(unittest.TestCase):
    """网页拖动时在浏览器里重新分兵（static/model.js 的 estimate / curve）：要和服务器重新算的结果一致。
    以前网页只往空位加兵，容量满时多练兵显示「没有收益」，服务器重算却会用强的兵换下弱的（审计问题 1）。"""

    SCRIPT = (
        "const BM = require(process.argv[1]); const inp = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
        "const s0 = inp.sim, d0 = BM.dvals(s0, inp.plan, s0.S);"
        "const A = BM.anchor(s0, d0, { sim: s0, plan: inp.plan, inv: s0.inventory, S0: s0.S, P0: s0.P });"
        "const out = { at: 100 * BM.estimate(A, s0.inventory, s0.S, s0.P).r, cases: [], curves: {} };"
        "for (const c of inp.cases) {"
        "  const Sm = c.eff ? BM.sMatrix(s0, BM.stats(c.eff, s0).S) : s0.S, P = c.eff ? BM.stats(c.eff, s0).P : s0.P;"
        "  out.cases.push({ page: 100 * BM.estimate(A, c.inv, Sm, P).r,"
        "                   server: 100 * BM.ratio(s0, BM.dvals(c.sim, c.plan, c.sim.S), d0, c.sim.P, s0.P) }); }"
        "for (const t of BM.TYPES) { const xs = []; for (let x = 0; x <= s0.inventory[t] + 120000; x += 5000) xs.push(x);"
        "  out.curves[t] = { xs, ys: BM.curve(A, s0.inventory, s0.S, s0.P, t, xs),"
        "                    lbs: xs.map((x) => BM.limits(s0, Object.assign({}, s0.inventory, { [t]: x })).lbs ? 1 : 0) }; }"
        "console.log(JSON.stringify(out));")

    def run_cases(self, raw, changes, base=None):
        node = shutil.which("node")
        if not node:
            self.skipTest("没有 node")
        base = base or engine.compute(raw)[0]
        cases = []
        for ch in changes:
            rr = json.loads(json.dumps(raw))
            for t, d in (ch.get("inv") or {}).items():
                rr["inventory"][t] = max(0, rr["inventory"][t] + d)
            for t, v in (ch.get("set") or {}).items():
                rr["inventory"][t] = v
            if "stats" in ch:
                rr["stats"] = ch["stats"]
            res, _ = engine.compute(rr)
            cases.append({"inv": res["sim"]["inventory"], "sim": res["sim"], "eff": res["sim"]["eff"] if "stats" in ch else None,
                          "plan": [[x["troops"][t] for t in T] for x in res["marches"]]})
        plan = [[x["troops"][t] for t in T] for x in base["marches"]]
        p = subprocess.run([node, "-e", self.SCRIPT, os.path.join(ROOT, "static", "model.js")],
                           input=json.dumps({"sim": base["sim"], "plan": plan, "cases": cases}),
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        return base, json.loads(p.stdout)

    def check_close(self, out, changes, tol=0.15):
        for ch, c in zip(changes, out["cases"]):
            self.assertLess(abs(c["page"] - c["server"]), tol, f"{ch}: 网页 {c['page']:.3f}，服务器 {c['server']:.3f}")

    def check_curves(self, raw, base, out):
        """同一套规则下，某种兵越多、重新分兵后的伤害不会变少。总兵力刚够每队都放到推荐人数时，服务器开始按推荐下限分兵，
        伤害会往下跳（联盟规则，不是算错）：这些点要和服务器重算的结果一致，网页在这里把曲线断开并说明。"""
        self.assertEqual(out["at"], 100)  # 推荐方案那一点正好 = 100（直接用服务器的方案）
        jumps = []
        for t in T:
            c = out["curves"][t]
            xs, ys, lbs = c["xs"], c["ys"], c["lbs"]
            self.assertLess(ys[0], 100)
            for k in range(1, len(xs)):
                if lbs[k] == lbs[k - 1]:
                    self.assertGreaterEqual(ys[k], ys[k - 1] - 0.02, f"{t} 曲线在 {xs[k - 1]}→{xs[k]}：兵多了伤害反而少")
                else:
                    jumps += [(t, xs[k - 1], ys[k - 1]), (t, xs[k], ys[k])]
        if jumps:
            _, chk = self.run_cases(raw, [{"set": {t: x}} for t, x, _ in jumps], base)
            for (t, x, y), c in zip(jumps, chk["cases"]):
                self.assertLess(abs(y - c["server"]), 0.15, f"{t}={x}：曲线 {y:.3f}，服务器 {c['server']:.3f}")
        return jumps

    def test_full_capacity(self):
        """6 队装不下全部兵：多练弓兵会换下闲置不了的弱兵，伤害要涨；多练盾兵（本来就闲置）不涨。"""
        raw = my_account()
        raw["marches"] = 6
        changes = [{"inv": {"arc": 10000}}, {"inv": {"arc": 30000}}, {"inv": {"cav": 10000}},
                   {"inv": {"inf": 10000}}, {"inv": {"arc": -30000}}]
        base, out = self.run_cases(raw, changes)
        self.assertGreater(sum(base["idle"].values()), 0)
        self.check_close(out, changes)
        self.assertGreater(out["cases"][0]["page"], 100.5)                 # 以前这里是 100（显示没收益）
        self.assertLess(abs(out["cases"][3]["page"] - 100), 0.05)            # 盾兵本来就闲置：确实没收益
        jumps = self.check_curves(raw, base, out)
        self.assertIn("inf", [j[0] for j in jumps])                          # 盾兵少到 2 万多时不按推荐下限算
        arc = out["curves"]["arc"]
        x0 = base["sim"]["inventory"]["arc"]
        beyond = [y for x, y in zip(arc["xs"], arc["ys"]) if x > x0 + 20000]
        self.assertGreater(beyond[0], 100.5)                                 # 弓兵曲线在现有兵数之后不是平的

    def test_room_left(self):
        raw = my_account()  # 7 队：还有空位
        changes = [{"inv": {"inf": -30000}}, {"inv": {"cav": 10000}}, {"inv": {"arc": 30000}},
                   {"stats": {"gems": {"arc": [9] * 6}, "hunt": "8"}}]
        base, out = self.run_cases(raw, changes)
        self.check_close(out, changes)
        self.check_curves(raw, base, out)


class TestMinimums(unittest.TestCase):
    """每队至少要放的兵（推荐下限、最低盾兵）凑不够时要提示（审计问题 3）。"""

    def test_self_rally_minimum_counts(self):
        raw = my_account()
        raw["inventory"], raw["marches"] = {"inf": 30000, "cav": 30000, "arc": 30000}, 2
        res, _ = engine.compute(raw)  # 自开队要留 5,000 盾兵，参加队到不了 90,000
        self.assertTrue(any("推荐的人数" in n["zh"] for n in res["notes"]))

    def test_enough_troops_keeps_minimum(self):
        raw = my_account()
        raw["inventory"], raw["marches"] = {"inf": 40000, "cav": 30000, "arc": 30000}, 2
        res, _ = engine.compute(raw)
        self.assertFalse(any("推荐的人数" in n["zh"] for n in res["notes"]))
        self.assertGreaterEqual(res["marches"][1]["total"], 90000)


class TestGearPieces(unittest.TestCase):
    """头盔、鞋子分开填（审计问题 6：以前要填两件的平均，60.5 这样的数会被拒）。"""
    SLOT = {"inf": "zoe", "cav": "jabel", "arc": "marlin"}

    def S(self, gear):
        st = engine.parse_stats({"gear": {"arc": gear}}, TABLES)
        eff = engine.fill_stats(st, ALLIANCE["stats_reference"])
        return engine.stats_from_eff(eff, self.SLOT, ALLIANCE, TABLES, BY_ID)["S"]["arc"]

    def test_two_pieces(self):
        st = engine.parse_stats({"gear": {"arc": [{"rarity": "legend", "plus": 60, "mastery": 3},
                                                  {"rarity": "legend", "plus": "61", "mastery": "3"}]}}, TABLES)
        self.assertEqual([p["plus"] for p in st["gear"]["arc"]], [60, 61])
        lo = self.S([{"rarity": "legend", "plus": 60, "mastery": 3}] * 2)
        mid = self.S([{"rarity": "legend", "plus": 60, "mastery": 3}, {"rarity": "legend", "plus": 61, "mastery": 3}])
        hi = self.S([{"rarity": "legend", "plus": 61, "mastery": 3}] * 2)
        self.assertLess(lo, mid)
        self.assertLess(mid, hi)

    def test_old_format_means_two_same_pieces(self):
        a = engine.parse_stats({"gear": {"arc": {"rarity": "epic", "plus": 50}}}, TABLES)
        b = engine.parse_stats({"gear": {"arc": [{"rarity": "epic", "plus": 50}, {"rarity": "epic", "plus": 50}]}}, TABLES)
        self.assertEqual(a["gear"]["arc"], b["gear"]["arc"])

    def test_blank_piece_uses_admin_value(self):
        ref = ALLIANCE["stats_reference"]["gear"]["arc"]
        self.assertEqual(self.S([None, {"rarity": ref["rarity"], "plus": ref["plus"], "mastery": ref["mastery"]}]), 1.0)

    def test_bad_pieces(self):
        for gear in ([{"rarity": "legend", "plus": "60.5"}, None], [{"rarity": "gold"}, None], [None, None, None]):
            with self.assertRaises(engine.InputError):
                engine.parse_stats({"gear": {"arc": gear}}, TABLES)


if __name__ == "__main__":
    unittest.main()
