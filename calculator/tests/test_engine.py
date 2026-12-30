#!/usr/bin/env python3
"""Calculation-engine tests. Run from calculator: python3 -m unittest discover -s tests -v."""
import itertools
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
import allocator  # noqa: E402

T = allocator.TYPES
ALLIANCE = engine.load_alliance()
HEROES = engine.load_heroes()
BY_ID = {h["id"]: h for h in HEROES}
# Production (V8): expected-damage objective without a joining minimum. The V7.3 settings (robust objective and the
# alliance's former 90,000 recommendation) stay selectable and keep their regression tests; MIN90 checks the minimum under V8.
ALLIANCE_V73 = dict(ALLIANCE, objective="robust", join_cap=100000, join_min=90000)  # V7.3 was planned under the old 100,000 joining cap.
# Scenarios written for scarce troops under the 95,000 cap (2026-12-02); at 79,000 every march is full and they no longer apply.
ALLIANCE_95K = dict(ALLIANCE, join_cap=95000)
ALLIANCE_MIN90 = dict(ALLIANCE, join_cap=95000, join_min=90000)  # The optional joining minimum was specified under the 95,000 cap; 90,000 cannot sit under the 79,000 cap.


def sample_profile():
    with open(os.path.join(HERE, "fixtures", "sample_profile.json"), encoding="utf-8") as f:
        return json.load(f)


def check_rules(tc, raw, res, alliance=ALLIANCE):
    """Assert rules that every valid result must satisfy, regardless of input profile."""
    inp = engine.parse_input(raw, alliance, HEROES)
    if "join_cap" not in raw:   # Requests without the field keep the alliance default.
        tc.assertEqual(inp["join_cap"], alliance["join_cap"])
    tc.assertEqual(res["join_cap"], inp["join_cap"])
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
            # The member's joining cap (the alliance default when the request has none); no cap = march capacity.
            if inp["join_cap"] is None:
                tc.assertEqual(x["limit"], x["capacity"], x["name"])
            else:
                tc.assertLessEqual(x["limit"], inp["join_cap"])
            if ids:
                tc.assertIn(ids[0], set(alliance["joining_leads"]), x["name"])   # TestJoiningLeads pins the list itself.
                tc.assertTrue(x["heroes"][0]["lead"])
        cap = inp["base"] + sum(inp["owned"][h]["cap"] for h in ids)
        tc.assertEqual(x["capacity"], cap)
    for t in T:
        tc.assertLessEqual(res["used"][t], inp["inventory"][t])
        tc.assertEqual(res["used"][t] + res["idle"][t], inp["inventory"][t])
    limits = sum(x["limit"] for x in res["marches"])
    if limits >= sum(inp["inventory"].values()):
        tc.assertEqual(sum(res["idle"].values()), 0, "容量够却有兵闲置")
    lbs = [0 if x["role"] == "self" else min(alliance["join_min"], x["limit"]) for x in res["marches"]]
    reserve = min(alliance["min_inf_per_march"], inp["inventory"]["inf"] // len(lbs))
    if sum(max(lb, min(x["limit"], reserve)) for x, lb in zip(res["marches"], lbs)) <= sum(inp["inventory"].values()):
        for x, lb in zip(res["marches"], lbs):
            tc.assertGreaterEqual(x["total"], lb, f"{x['name']} 低于联盟推荐")


class TestSolver(unittest.TestCase):
    def test_fast_solver_matches_original_and_reproduces_v73(self):
        """Match the reference solver bit for bit and reproduce the V7.3 frozen reference allocation in fixtures/reference_plan.json.
        The fixture was planned with the damage-model probabilities in use until 2026-12-10, so this test plans with them."""
        raw = sample_profile()
        inp = engine.parse_input(raw, ALLIANCE_V73, HEROES)
        roles = engine.plan_roles(inp, ALLIANCE_V73)
        v73 = [["zoe", "jabel", "marlin"], ["chenko", "saul"], ["yeonwoo", "petra", "howard"],
               ["amane", "fahd", "forrest"], ["amadeus", "hilde", "diana"], [], []]
        current = allocator.DEFAULT_DAMAGE_MODELS
        allocator.DEFAULT_DAMAGE_MODELS = allocator.damage_models(allocator.MODEL_PROBS_2026_11)
        try:
            cfg, marches, cap, lim, lbs, _, _ = engine.build_model(inp, roles, v73, ALLIANCE_V73)
        finally:
            allocator.DEFAULT_DAMAGE_MODELS = current
        self.assertEqual([md["prob"] for md in cfg["scenarios"]["models"]], list(allocator.MODEL_PROBS_2026_11))
        lo, hi = allocator.bounds(cfg, marches, lim)
        x_old, _ = allocator.solve_robust(cfg, marches, lim, lo, hi, lbs=lbs)
        x_new = engine.robust_solve(cfg, marches, lim, lo, hi, lbs=lbs)
        self.assertEqual(max(abs(x_old[i][t] - x_new[i][t]) for i in range(7) for t in T), 0.0)
        plan = allocator.round_plan(x_new, cfg, lim, lo, hi, 100, lbs)
        with open(os.path.join(HERE, "fixtures", "reference_plan.json"), encoding="utf-8") as f:
            fixed = json.load(f)["plan"]
        for i in range(7):
            self.assertEqual([plan[i][t] for t in T], fixed[f"X{i}"], f"X{i}")

    def test_damage_model_probabilities(self):
        """Administrator-approved 2026-12-11 from the 2026-12-10 battle reports (see allocator.DEFAULT_DAMAGE_MODELS)."""
        got = {md["name"]: md["prob"] for md in allocator.DEFAULT_DAMAGE_MODELS}
        self.assertEqual(got, {"sqrt default k": 0.80, "sqrt Archer-dominant": 0.05,
                               "linear default k": 0.15, "linear Archer-dominant": 0.0})
        self.assertAlmostEqual(sum(got.values()), 1.0, places=12)
        self.assertAlmostEqual(sum(allocator.MODEL_PROBS_2026_11), 1.0, places=12)
        res, _ = engine.compute(sample_profile())  # The plan and the browser model use these probabilities.
        sim = res["sim"]
        for md in allocator.DEFAULT_DAMAGE_MODELS:
            key = [md["alpha"]] + [md["k"][t] for t in T]
            j = sim["models"].index(key)
            self.assertAlmostEqual(sum(p for p, _, jj in sim["scen"] if jj == j), md["prob"], places=12, msg=md["name"])


class TestMyAccount(unittest.TestCase):
    """The reference account under the 95,000 cap it was specified with (all troops fit). Production 79,000: TestProduction79."""
    AL = ALLIANCE_95K

    @classmethod
    def setUpClass(cls):
        cls.raw = sample_profile()
        cls.res, cls.inp = engine.compute(cls.raw, alliance=cls.AL)

    def test_rules(self):
        check_rules(self, self.raw, self.res, self.AL)

    def test_heroes(self):
        ms = self.res["marches"]
        self.assertEqual([h["id"] for h in ms[0]["heroes"]], ["zoe", "jabel", "marlin"])
        self.assertEqual(ms[1]["heroes"][0]["id"], "amane")      # Lv5 attack precedes lethality under lead_order.
        self.assertEqual({ms[2]["heroes"][0]["id"], ms[3]["heroes"][0]["id"]}, {"chenko", "yeonwoo"})
        self.assertEqual(ms[4]["heroes"][0]["id"], "amadeus")
        self.assertEqual(ms[5]["heroes"][0]["id"], "hilde")       # Lead since 2026-12-10; Lv1, so the last lead.
        march = ms[6]                                             # Marlin stays in the own rally, so no lead is left for X6.
        self.assertEqual(march["heroes"], [])
        self.assertEqual(march["capacity"], self.inp["base"])
        self.assertLess(march["total"], self.inp["base"])  # No joining minimum: troop-only marches are not filled to 86,000.
        note = next(n["zh"] for n in self.res["notes"] if "只派士兵" in n["zh"])
        self.assertIn("X6", note)
        self.assertNotIn("X5", note)

    def test_numbers(self):
        """V8 rules: the own rally is limited only by march capacity; joining marches carry at most join_cap; no minimum."""
        ms = self.res["marches"]
        self.assertEqual(sum(self.res["idle"].values()), 0)
        self.assertEqual(ms[0]["limit"], ms[0]["capacity"])
        self.assertGreater(ms[0]["limit"], self.AL["join_cap"])
        self.assertEqual(ms[0]["total"], ms[0]["limit"])  # 126,410: the own rally takes troops beyond the joining cap.
        self.assertEqual(ms[1]["total"], self.AL["join_cap"])
        for x in ms[1:]:
            self.assertLessEqual(x["total"], self.AL["join_cap"])
        uneven = [x["name"] for x in ms[1:] if any(v % 100 for v in x["troops"].values())]
        self.assertLessEqual(len(uneven), 1, uneven)  # Sub-100 remainders: own rally first, then a single march.
        self.assertEqual([s["zh"][:4] for s in self.res["dispatch"]][0], "每波开始")

    def test_expected_damage_optimal_and_above_v73(self):
        sim = self.res["sim"]
        self.assertEqual(sim["objective"], "expected")
        terms = allocator.expected_terms([tuple(k) for k in sim["models"]], [tuple(x) for x in sim["scen"]],
                                         [dict(zip(T, row)) for row in sim["S"]])
        roles = engine.plan_roles(self.inp, self.AL)
        team = [[h["id"] for h in x["heroes"]] for x in self.res["marches"]]
        cfg, marches, _, lim, lbs, _, _ = engine.build_model(self.inp, roles, team, self.AL)
        lo, hi = allocator.bounds(cfg, marches, lim)
        fine = allocator.solve_expected(cfg["inventory"], lim, lo, hi, terms, 1, lbs, 0)  # Exact optimum at 1-troop steps.
        ev = allocator.expected_value([dict(x["troops"]) for x in self.res["marches"]], terms)
        best = allocator.expected_value(fine, terms)
        self.assertLessEqual(ev, best * (1 + 1e-12))
        self.assertGreater(ev, best * (1 - 1e-6))  # The 100-troop plan loses less than one millionth.
        # Compare with the V7.3 method under the same joining cap, so only the planning method differs.
        old, _ = engine.compute(self.raw, alliance=dict(ALLIANCE_V73, join_cap=self.AL["join_cap"]))
        self.assertEqual(old["sim"]["objective"], "robust")
        v73 = allocator.expected_value([dict(x["troops"]) for x in old["marches"]], terms)
        self.assertGreater(ev / v73, 1.002)  # About +0.22% at the 95,000 cap (+0.27% at the old 100,000 cap).


class TestProduction79(unittest.TestCase):
    """Production cap from 2026-12-08: joining marches carry at most 79,000 (below the 86,000 troop-only capacity)."""

    @classmethod
    def setUpClass(cls):
        cls.raw = sample_profile()
        cls.res, cls.inp = engine.compute(cls.raw)

    def test_rules(self):
        check_rules(self, self.raw, self.res)

    def test_joining_red_line_79000(self):
        """Every joining march carries at most 79,000; only the own rally X0 may exceed it."""
        self.assertEqual(ALLIANCE["join_cap"], 79000)
        ms = self.res["marches"]
        self.assertEqual(ms[0]["role"], "self")
        self.assertEqual(ms[0]["total"], ms[0]["capacity"])  # 126,410
        for x in ms[1:]:
            self.assertLessEqual(x["limit"], 79000, x["name"])
            self.assertEqual(x["total"], 79000, x["name"])  # Troops exceed capacity, so every joining march is full.
            self.assertEqual(sum(x["troops"].values()), 79000, x["name"])
            self.assertFalse(any(v % 100 for v in x["troops"].values()), x["name"])  # Whole grains only.

    def test_only_infantry_left_home(self):
        """With every march full, Cavalry and Archers are all sent; only Infantry stays home, and a note says so."""
        idle = self.res["idle"]
        self.assertGreater(idle["inf"], 0)
        self.assertEqual(idle["cav"], 0)
        self.assertEqual(idle["arc"], 0)
        self.assertTrue(any("派不出去" in n["zh"] for n in self.res["notes"]))

    def test_expected_damage_optimal_and_not_below_v73(self):
        sim = self.res["sim"]
        terms = allocator.expected_terms([tuple(k) for k in sim["models"]], [tuple(x) for x in sim["scen"]],
                                         [dict(zip(T, row)) for row in sim["S"]])
        roles = engine.plan_roles(self.inp, ALLIANCE)
        team = [[h["id"] for h in x["heroes"]] for x in self.res["marches"]]
        cfg, marches, _, lim, lbs, _, _ = engine.build_model(self.inp, roles, team, ALLIANCE)
        lo, hi = allocator.bounds(cfg, marches, lim)
        fine = allocator.solve_expected(cfg["inventory"], lim, lo, hi, terms, 1, lbs, 0)
        ev = allocator.expected_value([dict(x["troops"]) for x in self.res["marches"]], terms)
        best = allocator.expected_value(fine, terms)
        self.assertLessEqual(ev, best * (1 + 1e-12))
        self.assertGreater(ev, best * (1 - 1e-6))  # The 100-troop plan loses less than one millionth.
        old, _ = engine.compute(self.raw, alliance=dict(ALLIANCE_V73, join_cap=ALLIANCE["join_cap"]))
        v73 = allocator.expected_value([dict(x["troops"]) for x in old["marches"]], terms)
        self.assertGreater(ev / v73, 1.0005)  # About +0.09% at 79,000: with every march full, only the mix can differ.


class TestJoinCapInput(unittest.TestCase):
    """The joining cap is a member input since 2026-12-10, so one page serves both bear traps: BT2 keeps the alliance's 79,000,
    BT1 has no cap. A request without the field keeps the alliance default; blank means no cap (joining marches are then
    limited only by march capacity); a number caps every joining march. The own rally is never capped."""
    BASE, HERO = 86000, 13470

    @classmethod
    def setUpClass(cls):
        cls.raw = sample_profile()
        cls.runs = {}
        for label, cap in (("missing", ...), ("79000", 79000), ("none", None), ("blank", ""), ("80000", 80000),
                           ("100000", "100,000"), ("200000", 200000)):
            raw = cls.raw if cap is ... else dict(cls.raw, join_cap=cap)
            cls.runs[label] = (raw,) + engine.compute(raw)

    def plan(self, label):
        return [(x["name"], [h["id"] for h in x["heroes"]], x["limit"], x["troops"]) for x in self.runs[label][1]["marches"]]

    def test_every_variant_keeps_the_rules(self):
        for label, (raw, res, inp) in self.runs.items():
            with self.subTest(cap=label):
                check_rules(self, raw, res)

    def test_missing_field_keeps_alliance_default(self):
        """Older pages send no join_cap: they still get BT2's 79,000 plan, identical to sending 79,000."""
        self.assertNotIn("join_cap", self.raw)
        self.assertEqual(self.runs["missing"][2]["join_cap"], ALLIANCE["join_cap"])
        self.assertEqual(self.runs["missing"][1]["join_cap"], 79000)
        self.assertEqual(self.plan("missing"), self.plan("79000"))

    def test_blank_means_no_cap(self):
        for label in ("none", "blank"):
            with self.subTest(cap=label):
                res, inp = self.runs[label][1:]
                self.assertIsNone(inp["join_cap"])
                self.assertIsNone(res["join_cap"])
                for x in res["marches"][1:]:
                    self.assertEqual(x["limit"], x["capacity"], x["name"])
                    # Led marches take two capacity fillers; marches without an approved lead stay heroless.
                    want = self.BASE + 3 * self.HERO if x["heroes"] else self.BASE
                    self.assertEqual(x["capacity"], want, x["name"])
                    self.assertTrue(x["heroes"] == [] or len(x["heroes"]) == 3, x["name"])
                self.assertEqual(sum(res["idle"].values()), 0)   # 804,050 capacity holds all 645,799 troops.
                self.assertTrue(any("不限人数" in n["zh"] for n in res["tips"]))
        self.assertEqual(self.plan("none"), self.plan("blank"))

    def test_cap_above_every_capacity_equals_no_cap(self):
        self.assertEqual(self.runs["200000"][1]["join_cap"], 200000)
        self.assertEqual(self.plan("200000"), self.plan("none"))

    def test_custom_caps(self):
        """80,000 is below one lead's capacity (99,470), so no fillers; 100,000 needs one filler (112,940) and caps there."""
        for label, cap, heroes in (("80000", 80000, 1), ("100000", 100000, 2)):
            with self.subTest(cap=label):
                res, inp = self.runs[label][1:]
                self.assertEqual((inp["join_cap"], res["join_cap"]), (cap, cap))
                for x in res["marches"][1:]:
                    self.assertEqual(x["limit"], min(x["capacity"], cap), x["name"])
                    if x["heroes"]:
                        self.assertEqual(len(x["heroes"]), heroes, x["name"])
                tip = next(n for n in res["tips"] if "参加别人的集结每队最多" in n["zh"])
                self.assertIn(f"{cap:,}", tip["zh"])
                self.assertEqual(tip["_i18n"]["args"]["p0"], f"{cap:,}")
        self.assertEqual(self.runs["missing"][1]["marches"][0]["total"], 126410)
        for label in self.runs:   # The own rally is never capped.
            self.assertEqual(self.runs[label][1]["marches"][0]["limit"], self.runs[label][1]["marches"][0]["capacity"])

    def test_relaxing_the_cap_never_lowers_expected_damage(self):
        sim = self.runs["none"][1]["sim"]
        terms = allocator.expected_terms([tuple(k) for k in sim["models"]], [tuple(x) for x in sim["scen"]],
                                         [dict(zip(T, row)) for row in sim["S"]])
        ev = {label: allocator.expected_value([dict(x["troops"]) for x in self.runs[label][1]["marches"]], terms)
              for label in ("79000", "80000", "100000", "none")}
        self.assertLessEqual(ev["79000"], ev["80000"] * (1 + 1e-12))
        self.assertLessEqual(ev["80000"], ev["100000"] * (1 + 1e-12))
        self.assertLessEqual(ev["100000"], ev["none"] * (1 + 1e-12))
        self.assertGreater(ev["none"] / ev["79000"], 1.10)   # About +13% for this profile when BT1 lifts the cap.

    def test_no_cap_plan_is_optimal_on_the_fine_grid(self):
        raw, res, inp = self.runs["none"]
        sim = res["sim"]
        terms = allocator.expected_terms([tuple(k) for k in sim["models"]], [tuple(x) for x in sim["scen"]],
                                         [dict(zip(T, row)) for row in sim["S"]])
        roles = engine.plan_roles(inp, ALLIANCE)
        team = [[h["id"] for h in x["heroes"]] for x in res["marches"]]
        cfg, marches, _, lim, lbs, _, _ = engine.build_model(inp, roles, team, ALLIANCE)
        self.assertEqual(lim, [x["capacity"] for x in res["marches"]])
        lo, hi = allocator.bounds(cfg, marches, lim)
        fine = allocator.solve_expected(cfg["inventory"], lim, lo, hi, terms, 1, lbs, 0)
        got = allocator.expected_value([dict(x["troops"]) for x in res["marches"]], terms)
        best = allocator.expected_value(fine, terms)
        self.assertLessEqual(got, best * (1 + 1e-12))
        # Joining marches stay in whole hundreds: a full one stops at 126,400 of 126,410, about 0.002% below the 1-troop optimum.
        self.assertGreater(got, best * (1 - 5e-5))
        uneven = [x["name"] for x in res["marches"][1:] if any(v % 100 for v in x["troops"].values())]
        self.assertLessEqual(len(uneven), 1, uneven)   # Remainders below 100 go to the own rally, else to one march.

    def test_no_cap_without_own_rally(self):
        raw = dict(self.raw, join_cap=None, self_rally=False)
        res, inp = engine.compute(raw)
        check_rules(self, raw, res)
        self.assertTrue(all(x["role"] != "self" for x in res["marches"]))
        self.assertTrue(all(x["limit"] == x["capacity"] for x in res["marches"]))

    def test_bad_caps(self):
        for cap in (0, 5000, 9999, 1_000_001, -1, "abc", "80k", 12.5, True):
            with self.subTest(cap=cap), self.assertRaises(engine.InputError):
                engine.compute(dict(self.raw, join_cap=cap))
        for cap in (10_000, 1_000_000):
            self.assertEqual(engine.compute(dict(self.raw, join_cap=cap))[1]["join_cap"], cap)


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
        # Honor the manual Chenko choice; Auto preserves Amane as the only remaining joining leader.
        self.assertEqual([h["id"] for h in res["marches"][0]["heroes"]], ["chenko"])
        self.assertEqual(res["marches"][1]["heroes"][0]["id"], "amane")

    def test_offensive_heroes_outside_the_alliance_list(self):
        # A recalled level or ownership of an offensive hero cannot unlock a lead slot.
        raw = profile(self_rally=False, heroes={"petra": {"s1": 5}, "jaeger": {"s1": 5}, "zoe": {}})
        res, inp = engine.compute(raw)
        self.assertEqual(inp["owned"]["petra"]["s1"], 5)
        for march in res["marches"]:
            self.assertEqual(march["heroes"], [])
            self.assertEqual(march["limit"], raw["base_capacity"])
            self.assertGreater(march["total"], 0)

        # A non-lead hero may still fill a secondary slot behind a legal, lower-level lead.
        raw.update(marches=2, heroes={"petra": {"s1": 5}, "jaeger": {"s1": 5}, "amadeus": {"s1": 1}})
        res, _ = engine.compute(raw, alliance=ALLIANCE_95K)  # Needs room above one hero's 83,470; 79,000 is already full with one.
        self.assertEqual(res["marches"][0]["heroes"][0]["id"], "amadeus")
        self.assertGreater(len(res["marches"][0]["heroes"]), 1)
        self.assertEqual(res["marches"][1]["heroes"], [])

    def test_blue_and_unlisted_heroes_never_lead(self):
        # Petra's first skill is offensive, but only the alliance list may lead (Hilde joined that list on 2026-12-10).
        raw = profile(heroes={"seth": {}, "forrest": {}, "edwin": {}, "olive": {}, "petra": {"s1": 1}, "fahd": {}},
                      self_rally=False)
        res, inp = engine.compute(raw)
        check_rules(self, raw, res)
        self.assertEqual(inp["owned"]["petra"]["s1"], 1)
        self.assertTrue(all(not x["heroes"] for x in res["marches"]))
        text = " ".join(n["zh"] for n in res["notes"])
        self.assertIn("没有可用的联盟指定首位", text)
        self.assertNotIn("还没核实", text)

    def test_every_first_skill_checked_in_game(self):
        # The member form tags heroes with an unverified first skill; the catalog must not contain any.
        for h in HEROES:
            self.assertTrue(h["s1"]["verified"], h["id"])
            self.assertIn(h["s1"]["offensive"], (True, False), h["id"])
        self.assertEqual(sorted(h["id"] for h in HEROES if engine.can_lead(h, ALLIANCE)),
                         sorted(ALLIANCE["joining_leads"]))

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
        res, _ = engine.compute(raw, alliance=ALLIANCE_MIN90)
        check_rules(self, raw, res, ALLIANCE_MIN90)
        self.assertIn("总兵力不够", " ".join(n["zh"] for n in res["notes"]))
        res, _ = engine.compute(raw)  # V8 default: no recommendation, so nothing to relax or warn about.
        check_rules(self, raw, res)
        self.assertNotIn("总兵力不够", " ".join(n["zh"] for n in res["notes"]))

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
        self.bad(heroes={"chenko": {}})                  # An offensive leader is missing its first-skill level.
        self.bad(heroes={"chenko": {"s1": 6}})
        self.bad(x0={"inf": "zoe", "cav": "auto", "arc": "auto"})  # Hero not owned.
        self.bad(heroes={"zoe": {"s1": 5}}, x0={"inf": "auto", "cav": "zoe", "arc": "auto"})  # Incorrect troop type.

    def test_unknown_hero_ignored(self):
        res, inp = engine.compute(profile(heroes={"nobody": {"s1": 5}}))
        self.assertEqual(inp["owned"], {})

    def test_stat_errors(self):
        self.bad(stats={"gems": {"inf": [3, 3]}})                              # Six gems are required.
        self.bad(stats={"gems": {"inf": [3, 3, 3, 3, 3, 12]}})                 # Maximum level is 11.
        self.bad(stats={"lord": {"cav": "abc"}})
        self.bad(stats={"lord": {"cav": -1}})
        self.bad(stats={"gear": {"arc": {"rarity": "gold", "plus": 3}}})
        self.bad(stats={"gear": {"arc": {"rarity": "legend", "plus": 999}}})
        self.bad(stats={"excl": {"inf": 11}})
        self.bad(stats={"hunt": 12})
        self.bad(stats={"gaze": 8})
        self.bad(stats={"master": "x"})


# ------------------------------------------------------------------ Own-rally stats
TABLES = engine.load_tables()
REF = ALLIANCE["stats_reference"]


def ref_stats():
    """Explicitly supply every administrator reference stat."""
    return {"gear": {t: dict(REF["gear"][t]) for t in T}, "excl": dict(REF["excl"]), "lord": dict(REF["lord"]),
            "gems": {t: list(REF["gems"][t]) for t in T}, "set": REF["set"], "master": REF["master"],
            "hunt": REF["hunt"], "gaze": REF["gaze"]}


class TestStats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, _ = engine.compute(sample_profile())

    def plans(self, res):
        return [x["troops"] for x in res["marches"]]

    def test_gear_formula_matches_game(self):
        hg = TABLES["hero_gear"]
        for rarity, plus, mastery, want in [("legend", 0, 0, 15.0), ("legend", 7, 0, 17.45), ("legend", 50, 0, 32.5),
                                            ("legend", 60, 1, 39.6), ("legend", 80, 4, 60.2), ("epic", 0, 0, 9.0), ("epic", 50, 0, 19.5)]:
            self.assertAlmostEqual(engine.gear_piece({"rarity": rarity, "plus": plus, "mastery": mastery}, hg), want, places=9)

    def test_exclusive_gear_raises_the_rally_skill_on_even_levels(self):
        """Owner, 2026-12-30: levels 2, 4, 6, 8, 10 raise the Expedition skill used in a rally; odd levels raise the arena skill."""
        tab = TABLES["exclusive"]["rally_lethality"]
        eff = json.loads(json.dumps(self.base["sim"]["eff"]))
        slot = {"inf": "helga", "cav": None, "arc": "marlin"}
        got = []
        for n in range(11):
            eff["excl"] = {"inf": n, "cav": n, "arc": n}
            got.append(engine.contrib(eff, slot, TABLES, BY_ID))
        for hero_type in ("inf", "arc"):
            rate = BY_ID[slot[hero_type]]["exclusive"]["rate"]
            self.assertEqual([c["rally"][hero_type] for c in got], [tab[n // 2] for n in range(11)])
            self.assertEqual([c["excl"][hero_type] for c in got], [rate * n for n in range(11)])  # Every level adds lethality.
        self.assertEqual(tab[0], 0)
        self.assertTrue(all(n is None or n % 2 == 0 for n in REF["excl"].values()), "even reference levels keep the reference plan")

    def test_reference_matches_battle_report(self):
        """Convert reference stats consistently with the battle report after replacing its original hero gear."""
        refm = engine.reference_model(ALLIANCE, TABLES, BY_ID)
        for t, a in (("inf", 393.9), ("cav", 380.6), ("arc", 405.6)):
            self.assertAlmostEqual(refm["A"][t], a, places=6)
        # Reference lethality 219.2/199.1/218.1 used 18% epic gear; substitute Zoe/Jabel/Marlin gear and exclusives.
        for t, report, gear, excl in (("inf", 219.2, 79.2, 24), ("cav", 199.1, 120.4, 10), ("arc", 218.1, 120.4, 36)):
            self.assertAlmostEqual(refm["L"][t], report - 18 + gear + excl, places=6)
        self.assertEqual(refm["rally"], 10.0)  # Marlin +6 maps to exclusive skill level 3.

    def test_blank_or_same_as_admin_is_exactly_v73(self):
        for stats in ({}, ref_stats()):
            raw = sample_profile()
            raw["stats"] = stats
            res, _ = engine.compute(raw)
            self.assertEqual(res["sim"]["S"][0], [1.0, 1.0, 1.0])
            self.assertEqual(self.plans(res), self.plans(self.base))

    def test_explicit_ones_are_bit_identical(self):
        raw = sample_profile()
        inp = engine.parse_input(raw, ALLIANCE, HEROES)
        roles = engine.plan_roles(inp, ALLIANCE)
        team = engine.assign_heroes(inp, roles, ALLIANCE, HEROES)
        cfg, marches, cap, lim, lbs, _, _ = engine.build_model(inp, roles, team, ALLIANCE)
        lo, hi = allocator.bounds(cfg, marches, lim)
        a = engine.robust_solve(cfg, marches, lim, lo, hi, lbs=lbs, iters=60, min_iters=0)
        b = engine.robust_solve(cfg, marches, lim, lo, hi, lbs=lbs, iters=60, min_iters=0,
                                S=[{t: 1.0 for t in T} for _ in marches])
        self.assertEqual(a, b)

    def test_weaker_rally_gets_fewer_troops(self):
        raw = sample_profile()
        raw["stats"] = {"gems": {t: [1] * 6 for t in T}, "lord": {t: 30 for t in T}, "excl": {"arc": 0}, "gaze": 0}
        res, _ = engine.compute(raw, alliance=ALLIANCE_95K)
        check_rules(self, raw, res, ALLIANCE_95K)
        S = res["sim"]["S"][0]
        self.assertTrue(all(s < 1 for s in S))
        self.assertTrue(all(s == 1.0 for row in res["sim"]["S"][1:] for s in row))  # Joining rallies are unaffected.
        base, _ = engine.compute(sample_profile(), alliance=ALLIANCE_95K)  # Scarce troops: 95,000 scenario.
        self.assertLess(res["marches"][0]["total"], base["marches"][0]["total"])

    def test_stronger_rally_gets_more_troops(self):
        raw = sample_profile()
        st = ref_stats()
        st["gems"] = {t: [8] * 6 for t in T}
        st["excl"] = {"inf": 10, "cav": 10, "arc": 10}
        raw["stats"] = st
        res, _ = engine.compute(raw, alliance=ALLIANCE_95K)
        check_rules(self, raw, res, ALLIANCE_95K)
        self.assertTrue(all(s > 1 for s in res["sim"]["S"][0]))
        self.assertEqual(res["marches"][0]["total"], res["marches"][0]["limit"])  # Already full with reference stats; stays full.
        # Where the own rally is not full, stronger stats move more troops into it.
        weak = {"gems": {t: [1] * 6 for t in T}, "lord": {t: 30 for t in T}, "excl": {"arc": 0}, "gaze": 0}
        better = json.loads(json.dumps(weak))
        better["lord"] = {t: 45 for t in T}
        out = []
        for st in (weak, better):
            raw = sample_profile()
            raw["stats"] = st
            r, _ = engine.compute(raw, alliance=ALLIANCE_95K)
            check_rules(self, raw, r, ALLIANCE_95K)
            self.assertLess(r["marches"][0]["total"], r["marches"][0]["limit"])
            self.assertFalse([x["name"] for x in r["marches"][1:] if any(v % 100 for v in x["troops"].values())])
            out.append(r)
        self.assertTrue(all(b > a for a, b in zip(out[0]["sim"]["S"][0], out[1]["sim"]["S"][0])))
        self.assertGreater(out[1]["marches"][0]["total"], out[0]["marches"][0]["total"])

    def test_hunting_instinct_only_scales(self):
        raw = sample_profile()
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
        # Infantry exclusive gear without an Infantry hero must produce an ignored-stat note.
        raw = profile(heroes={"chenko": {"s1": 4}, "saul": {}}, x0={"inf": "none", "cav": "auto", "arc": "saul"},
                      stats={"excl": {"inf": 5, "arc": 4}})
        res, _ = engine.compute(raw)
        text = " ".join(n["zh"] for n in res["notes"])
        self.assertIn("自开队没有盾兵英雄", text)
        self.assertIn("萨洛的专属装备数值还没在游戏里核对", text)
        self.assertTrue(res["sim"]["x0"]["excl_ref"]["arc"])

    def test_fast_mode_close_to_full(self):
        raw = sample_profile()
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
        """Repair rounding losses such as 99,800 in the strongest rally without reducing the objective."""
        raw = sample_profile()
        raw["stats"] = {"gear": {"arc": {"rarity": "epic", "plus": 50}}, "excl": {"arc": 3}, "lord": {"arc": 34},
                        "gems": {"arc": [2, 2, 2, 2, 2, 0]}, "hunt": 5}
        for alliance in (ALLIANCE_V73, ALLIANCE):  # Polishing applies to the robust objective; V8 is exact on the grid.
            res, _ = engine.compute(raw, alliance=alliance)
            check_rules(self, raw, res, alliance)
            self.assertEqual(res["marches"][1]["total"], alliance["join_cap"])


class TestJsModel(unittest.TestCase):
    """Keep static/model.js formulas consistent with engine.py."""

    def test_js_matches_python(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("没有 node")
        res, inp = engine.compute(sample_profile())
        sim = res["sim"]
        slot = {t: (sim["slot"][t] or {}).get("id") for t in T}
        effs = [sim["eff"]]
        rnd = random.Random(11)
        for _ in range(25):
            e = json.loads(json.dumps(sim["eff"]))
            for t in T:
                e["gear"][t] = []
                for _ in range(2):  # Separate helmet and boots.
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
        # Every scenario's damage matches Python.
        models = [tuple(k) for k in sim["models"]]
        S = [dict(zip(T, row)) for row in sim["S"]]
        troops = [x["troops"] for x in res["marches"]]
        per = [[sum(k[1 + T.index(t)] * S[i][t] * max(troops[i][t], 0) ** k[0] for t in T) for i in range(len(troops))] for k in models]
        for (p_, W, j), d in zip(sim["scen"], got["d"]):
            self.assertAlmostEqual(d / sum(W[i] * per[j][i] for i in range(len(troops))), 1.0, places=12)


    def test_js_exact_planner_matches_server(self):
        """The browser replans with the same exact V8 planner, so it reproduces server plans troop for troop."""
        node = shutil.which("node")
        if not node:
            self.skipTest("没有 node")
        cases = []
        for kw in ({}, {"inventory": {"inf": 60000, "cav": 50000, "arc": 40000}}, {"marches": 4},
                   {"stats": {"gems": {t: [1] * 6 for t in T}, "lord": {t: 30 for t in T}, "excl": {"arc": 0}, "gaze": 0}}):
            raw = sample_profile()
            raw.update(kw)
            for alliance in (ALLIANCE, ALLIANCE_MIN90):
                res, _ = engine.compute(raw, alliance=alliance)
                cases.append({"sim": res["sim"], "plan": [[x["troops"][t] for t in T] for x in res["marches"]]})
        script = ("const BM = require(process.argv[1]); const inp = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                  "console.log(JSON.stringify(inp.map((c) => BM.optimize(c.sim, c.sim.inventory, c.sim.S, c.plan).plan)));")
        p = subprocess.run([node, "-e", script, os.path.join(ROOT, "static", "model.js")], input=json.dumps(cases),
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        for k, (c, got) in enumerate(zip(cases, json.loads(p.stdout))):
            self.assertEqual(got, c["plan"], k)


class TestReplan(unittest.TestCase):
    """Browser estimate/curve replanning must agree with the server, including replacing weak troops at full capacity rather than filling empty slots only."""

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
        "  const start = BM.curveMinimum(BM.curveRequirements(s0), s0.inventory, t);"
        "  if (Number.isFinite(start)) xs.push(Math.max(0,start-1),start,start+1);"
        "  const grid = [...new Set(xs)].sort((a,b)=>a-b);"
        "  out.curves[t] = { xs: grid, ys: BM.curve(A, s0.inventory, s0.S, s0.P, t, grid) }; }"
        "console.log(JSON.stringify(out));")

    def run_cases(self, raw, changes, base=None, alliance=ALLIANCE):
        node = shutil.which("node")
        if not node:
            self.skipTest("没有 node")
        base = base or engine.compute(raw, alliance=alliance)[0]
        cases = []
        for ch in changes:
            rr = json.loads(json.dumps(raw))
            for t, d in (ch.get("inv") or {}).items():
                rr["inventory"][t] = max(0, rr["inventory"][t] + d)
            for t, v in (ch.get("set") or {}).items():
                rr["inventory"][t] = v
            if "stats" in ch:
                rr["stats"] = ch["stats"]
            res, _ = engine.compute(rr, alliance=alliance)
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

    def check_curves(self, base, out, alliance=ALLIANCE):
        """Only plot points satisfying both fixed minimums, including the exact first feasible integer."""
        self.assertEqual(out["at"], 100)
        sim = base["sim"]
        count = len(sim["limit"])
        reserve = count * alliance["min_inf_per_march"]
        floors = [max(alliance["min_inf_per_march"], 0 if i == sim["self"] else alliance["join_min"])
                  for i in range(count)]
        capacity_ok = all(cap >= floor for cap, floor in zip(sim["limit"], floors))
        for t, line in out["curves"].items():
            previous = None
            for x, y in zip(line["xs"], line["ys"]):
                inv = dict(sim["inventory"], **{t: x})
                feasible = capacity_ok and inv["inf"] >= reserve and sum(inv.values()) >= sum(floors)
                if not feasible:
                    self.assertIsNone(y, (t, x))
                    continue
                self.assertIsNotNone(y, (t, x))
                if previous is not None:
                    self.assertGreaterEqual(y, previous - 0.02, (t, x))
                previous = y

    def test_full_capacity(self):
        """Six full marches must replace weaker troops when adding Archers; additional already-idle Infantry has no benefit."""
        raw = sample_profile()
        raw.update(marches=6, base_capacity=90000)  # The troop-only march must be eligible for strict curves.
        changes = [{"inv": {"arc": 10000}}, {"inv": {"arc": 30000}}, {"inv": {"cav": 10000}},
                   {"inv": {"inf": 10000}}, {"inv": {"arc": -30000}}]
        base, out = self.run_cases(raw, changes)
        self.assertGreater(sum(base["idle"].values()), 0)
        self.check_close(out, changes)
        self.assertGreater(out["cases"][0]["page"], 100.5)                 # Previously this incorrectly remained at 100 (no benefit).
        self.assertLess(abs(out["cases"][3]["page"] - 100), 0.05)            # Already-idle Infantry correctly adds no benefit.
        self.check_curves(base, out)
        arc = out["curves"]["arc"]
        x0 = base["sim"]["inventory"]["arc"]
        beyond = [y for x, y in zip(arc["xs"], arc["ys"]) if x > x0 + 20000]
        self.assertGreater(beyond[0], 100.5)                                 # The Archer curve must continue increasing beyond the current count.

    def test_room_left(self):
        raw = sample_profile()
        raw["base_capacity"] = 90000  # Seven marches with spare capacity and eligible troop-only marches.
        changes = [{"inv": {"inf": -30000}}, {"inv": {"cav": 10000}}, {"inv": {"arc": 30000}},
                   {"stats": {"gems": {"arc": [9] * 6}, "hunt": "8"}}]
        base, out = self.run_cases(raw, changes)
        self.check_close(out, changes)
        self.check_curves(base, out)

    def test_seven_march_training_thresholds(self):
        raw = sample_profile()
        raw["base_capacity"] = 90000  # Both troop-only marches meet the strict chart minimum.
        raw["inventory"] = {"inf": 216843, "cav": 218376, "arc": 217075}
        starts = {"inf": 109549, "cav": 111082, "arc": 109781}
        changes = [{"set": {t: x}} for t, x in starts.items()]
        base, out = self.run_cases(raw, changes, alliance=ALLIANCE_MIN90)
        self.check_curves(base, out, ALLIANCE_MIN90)
        for (t, start), case in zip(starts.items(), out["cases"]):
            line = dict(zip(out["curves"][t]["xs"], out["curves"][t]["ys"]))
            self.assertIsNone(line[start - 1])
            self.assertAlmostEqual(line[start], case["server"], delta=0.15)

    def test_seven_march_thresholds_without_join_minimum(self):
        """V8 default: only the 5,000-per-march Infantry reserve limits the curves."""
        raw = sample_profile()
        raw["inventory"] = {"inf": 216843, "cav": 218376, "arc": 217075}
        base, out = self.run_cases(raw, [{"set": {"inf": 35000}}])
        self.check_curves(base, out)
        line = dict(zip(out["curves"]["inf"]["xs"], out["curves"]["inf"]["ys"]))
        self.assertIsNone(line[34999])
        self.assertAlmostEqual(line[35000], out["cases"][0]["server"], delta=0.15)
        for t in ("cav", "arc"):
            self.assertIsNotNone(out["curves"][t]["ys"][0])  # Zero Cavalry or Archers can still be planned.

    def test_join_capacity_below_minimum(self):
        raw = sample_profile()
        raw.update(marches=1, self_rally=False, heroes={}, x0={})
        base, out = self.run_cases(raw, [], alliance=ALLIANCE_MIN90)
        self.assertLess(base["marches"][0]["limit"], ALLIANCE_MIN90["join_min"])
        for line in out["curves"].values():
            self.assertTrue(all(y is None for y in line["ys"]))

    def test_own_rally_only_requires_infantry(self):
        raw = sample_profile()
        raw.update(marches=1, inventory={"inf": 4999, "cav": 2000, "arc": 1000})
        base, out = self.run_cases(raw, [])
        self.check_curves(base, out)
        line = dict(zip(out["curves"]["inf"]["xs"], out["curves"]["inf"]["ys"]))
        self.assertIsNone(line[4999])
        self.assertGreater(line[5000], 0)
        for t in ("cav", "arc"):
            self.assertTrue(all(y is None for y in out["curves"][t]["ys"]))


class TestMinimums(unittest.TestCase):
    """Warn when the combined recommended size and minimum-Infantry requirements are infeasible (audit issue 3)."""

    def test_self_rally_minimum_counts(self):
        raw = sample_profile()
        raw["inventory"], raw["marches"] = {"inf": 30000, "cav": 30000, "arc": 30000}, 2
        res, _ = engine.compute(raw, alliance=ALLIANCE_MIN90)  # Reserving 5,000 Infantry for the own rally leaves the joining march below 90,000.
        self.assertTrue(any("推荐的人数" in n["zh"] for n in res["notes"]))

    def test_enough_troops_keeps_minimum(self):
        raw = sample_profile()
        raw["inventory"], raw["marches"] = {"inf": 40000, "cav": 30000, "arc": 30000}, 2
        res, _ = engine.compute(raw, alliance=ALLIANCE_MIN90)  # The V8 solver honors a configured minimum.
        self.assertFalse(any("推荐的人数" in n["zh"] for n in res["notes"]))
        self.assertGreaterEqual(res["marches"][1]["total"], 90000)


class TestExpectedSolver(unittest.TestCase):
    """V8 exact solver agrees with brute force (bounds, capacities, inventory, and rewarded minimums)."""

    def test_matches_brute_force(self):
        rnd = random.Random(8)
        checked = 0
        for _ in range(150):
            M = rnd.choice([2, 3])
            inv = {t: rnd.randint(0, 5) for t in T}
            caps = [rnd.randint(0, 7) for _ in range(M)]
            lo = [{t: 0 for t in T} for _ in range(M)]
            for i in range(M):
                lo[i][rnd.choice(T)] = min(rnd.randint(0, 1), caps[i])
            if any(sum(lo[i][t] for i in range(M)) > inv[t] for t in T):
                continue
            hi = [{t: min(caps[i], rnd.randint(lo[i][t], 6)) for t in T} for i in range(M)]
            terms = [{t: sorted((a, rnd.uniform(0.01, 2.0)) for a in rnd.sample([0.5, 1.0], rnd.randint(1, 2))) for t in T}
                     for _ in range(M)]
            lbs = [rnd.randint(0, caps[i]) for i in range(M)] if rnd.random() < 0.4 else None
            best = None
            for combo in itertools.product(*[range(lo[i][t], hi[i][t] + 1) for i in range(M) for t in T]):
                plan = [{t: combo[3 * i + j] for j, t in enumerate(T)} for i in range(M)]
                if any(sum(plan[i].values()) > caps[i] for i in range(M)) or any(sum(r[t] for r in plan) > inv[t] for t in T):
                    continue
                key = (sum(min(sum(plan[i].values()), lbs[i]) for i in range(M)) if lbs else 0,
                       allocator.expected_value(plan, terms))
                best = key if best is None or key > best else best
            if best is None:
                continue
            got = allocator.solve_expected(inv, caps, lo, hi, terms, grain=1, lbs=lbs)
            self.assertTrue(all(lo[i][t] <= got[i][t] <= hi[i][t] for i in range(M) for t in T))
            self.assertTrue(all(sum(got[i].values()) <= caps[i] for i in range(M)))
            self.assertTrue(all(sum(r[t] for r in got) <= inv[t] for t in T))
            self.assertEqual(sum(min(sum(got[i].values()), lbs[i]) for i in range(M)) if lbs else 0, best[0])
            self.assertAlmostEqual(allocator.expected_value(got, terms), best[1], places=12)
            checked += 1
        self.assertGreater(checked, 100)


class TestGearPieces(unittest.TestCase):
    """Separate helmet/boots input avoids rejecting fractional averages such as 60.5 (audit issue 6)."""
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


class TestHealthGear(unittest.TestCase):
    """Armor and gloves only add health: members can record them, but they never change the plan or the damage."""
    HP = [{"rarity": "legend", "plus": "80", "mastery": "6"}, {"rarity": "none"}]

    @classmethod
    def without_hp(cls, x):
        if isinstance(x, dict):
            return {k: cls.without_hp(v) for k, v in x.items() if k != "gear_hp"}
        if isinstance(x, list):
            return [cls.without_hp(v) for v in x]
        return x

    def test_parsed_and_kept_separately(self):
        st = engine.parse_stats({"gear_hp": {"inf": self.HP}}, TABLES)
        self.assertEqual(st["gear_hp"]["inf"], [{"rarity": "legend", "plus": 80, "mastery": 6}, {"rarity": "none", "plus": 0, "mastery": 0}])
        self.assertIsNone(st["gear_hp"]["cav"])
        self.assertIsNone(st["gear"]["inf"], "铠甲、护手不能混进头盔、鞋子")

    def test_plan_and_damage_unchanged(self):
        base, _ = engine.compute(sample_profile())
        raw = sample_profile()
        raw.setdefault("stats", {})["gear_hp"] = {t: self.HP for t in T}
        res, inp = engine.compute(raw)
        self.assertEqual(inp["stats"]["gear_hp"]["arc"][0]["plus"], 80)
        self.assertEqual(self.without_hp(res), self.without_hp(base))

    def test_bad_input_rejected(self):
        for bad in ([{"rarity": "epic", "plus": 9999}, None], [{"rarity": "mythic"}, None], [{"rarity": "epic"}], {"rarity": "epic"}):
            with self.subTest(bad=bad), self.assertRaises(engine.InputError):
                engine.parse_stats({"gear_hp": {"cav": bad}}, TABLES)

class TestJoiningLeads(unittest.TestCase):
    """2026-12-10: the alliance also accepts Marlin and Hilde as joining leads; the objective (expected damage) is unchanged.
    An Auto own rally keeps Marlin, whose exclusive gear's rally skill counts only there; other leads go to joining marches,
    so the two new leads can only add capacity to joining marches and never lower expected damage."""
    SIX = {"amane", "chenko", "yeonwoo", "amadeus", "marlin", "hilde"}
    OLD = dict(ALLIANCE, joining_leads=["amane", "chenko", "yeonwoo", "amadeus"])

    @staticmethod
    def auto(**kw):
        raw = sample_profile()
        raw["x0"] = {"inf": "auto", "cav": "auto", "arc": "auto"}
        raw.update(kw)
        return raw

    @staticmethod
    def ev(res, ref):
        sim = ref["sim"]
        terms = allocator.expected_terms([tuple(k) for k in sim["models"]], [tuple(x) for x in sim["scen"]],
                                         [dict(zip(T, row)) for row in sim["S"]])
        return allocator.expected_value([dict(x["troops"]) for x in res["marches"]], terms)

    def test_alliance_list(self):
        self.assertEqual(set(ALLIANCE["joining_leads"]), self.SIX)
        self.assertEqual({h["id"] for h in HEROES if engine.can_lead(h, ALLIANCE)}, self.SIX)
        for hid in ("petra", "jaeger", "saul", "zoe"):
            self.assertFalse(engine.can_lead(BY_ID[hid], ALLIANCE), hid)

    def test_auto_own_rally_keeps_marlin_and_hilde_leads(self):
        for cap in (79000, None):
            with self.subTest(cap=cap):
                raw = self.auto(join_cap=cap)
                res, inp = engine.compute(raw)
                check_rules(self, raw, res)
                ms = res["marches"]
                self.assertIn("marlin", [h["id"] for h in ms[0]["heroes"]])
                self.assertIn("hilde", [x["heroes"][0]["id"] for x in ms[1:] if x["heroes"]])
                old, _ = engine.compute(raw, alliance=self.OLD)
                self.assertEqual(ms[0]["heroes"], old["marches"][0]["heroes"])   # The own rally is untouched.
                self.assertGreaterEqual(self.ev(res, res), self.ev(old, res) * (1 - 1e-12))
                if cap is None:   # Without a cap Hilde's march fills all three slots and carries more than a troop-only one.
                    hx = next(x for x in ms[1:] if x["heroes"] and x["heroes"][0]["id"] == "hilde")
                    self.assertEqual(len(hx["heroes"]), 3)
                    self.assertGreater(hx["capacity"], inp["base"])

    def test_marlin_leads_when_the_own_rally_does_not_use_him(self):
        raw = self.auto(self_rally=False)   # No own rally: Marlin (Lv5) leads like any other lead.
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        leads = [x["heroes"][0]["id"] for x in res["marches"] if x["heroes"]]
        self.assertIn("marlin", leads)
        self.assertIn("hilde", leads)
        raw = self.auto(x0={"inf": "auto", "cav": "auto", "arc": "saul"})   # Another own-rally archer chosen by hand.
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        self.assertEqual([h["id"] for h in res["marches"][0]["heroes"] if h["type"] == "arc"], ["saul"])
        self.assertIn("marlin", [x["heroes"][0]["id"] for x in res["marches"][1:] if x["heroes"]])

    def test_equal_levels_put_the_original_four_first(self):
        """At the same level the original four (+25% at Lv5) lead stronger rallies than Marlin (about +20%) and Hilde (+15%)."""
        heroes = {h: {"s1": 5} for h in ("amane", "chenko", "yeonwoo", "amadeus", "marlin", "hilde")}
        raw = profile(self_rally=False, marches=6, heroes=heroes)
        res, _ = engine.compute(raw)
        check_rules(self, raw, res)
        leads = [x["heroes"][0]["id"] for x in res["marches"]]
        self.assertEqual(leads[0], "amane")   # Attack before lethality among the original four (lead_order).
        self.assertEqual(set(leads[:4]), {"amane", "chenko", "yeonwoo", "amadeus"})
        self.assertEqual(leads[4:], ["marlin", "hilde"])
        heroes["amane"] = {"s1": 4}           # A higher level still comes first: Lv5 Hilde leads before Lv4 Amane.
        leads = [x["heroes"][0]["id"] for x in engine.compute(profile(self_rally=False, marches=6, heroes=heroes))[0]["marches"]]
        self.assertLess(leads.index("hilde"), leads.index("amane"))

    def test_new_leads_need_a_first_skill_level(self):
        with self.assertRaises(engine.InputError) as cm:
            engine.compute(profile(heroes={"hilde": {}}))
        self.assertIn("希尔德", cm.exception.args[0]["zh"])

    def test_members_without_the_new_heroes_are_unchanged(self):
        raw = self.auto()
        for hid in ("marlin", "hilde"):
            raw["heroes"].pop(hid)
        for cap in (79000, None):
            with self.subTest(cap=cap):
                r = dict(raw, join_cap=cap)
                new, _ = engine.compute(r)
                old, _ = engine.compute(r, alliance=self.OLD)
                self.assertEqual([(x["heroes"], x["troops"]) for x in new["marches"]],
                                 [(x["heroes"], x["troops"]) for x in old["marches"]])


if __name__ == "__main__":
    unittest.main()
