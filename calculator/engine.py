#!/usr/bin/env python3
"""AvengersVersatileTool calculation engine, using only the Python standard library.

Validates member input, assigns distinct-type heroes under the configured rally rules, converts optional own-rally stats, and runs the troop allocator: by default (alliance objective "expected", V8) the exact maximum of expected damage on a 100-troop grid; objective "robust" runs the V7.3 robust allocator. Joining rallies use an alliance-approved lead or send troops with no heroes; own-rally Auto selection preserves needed joining leaders. Capacity fillers do not contribute joining lead skills. Own-rally stat factors are member F / reference F, where F=(1+attack%)(1+lethality%)(1+rally skill%)*pet multiplier; joining rallies have S=1. The robust plan is rounded to hundreds and polished; either plan is returned with bilingual guidance and the browser simulation model. The fast solver preserves the reference operation order; tests compare bit-for-bit behavior when all stat factors equal 1."""
import json
import math
import os
import re
import sys

import allocator
import number_input

HERE = os.path.dirname(os.path.abspath(__file__))

TYPES = allocator.TYPES  # ("inf", "cav", "arc")
TYPE_NAME = {"inf": ("盾兵", "Infantry"), "cav": ("骑兵", "Cavalry"), "arc": ("弓兵", "Archers")}
DEFAULT_LEAD_ORDER = ["attack", "lethality", "dmg_taken", "chance_dmg", "dot"]


class InputError(ValueError):
    """Invalid member input; args[0] contains the bilingual {"zh": ..., "en": ...} message."""


SUPPORTED_LANGUAGES = ("zh", "zh-Hant", "en", "es", "id", "de", "ru", "ja", "ko", "pt", "ar")


def language(value):
    parts = str(value or "zh").lower().replace("_", "-").split("-")
    if parts[0] == "zh":  # Traditional script, or Taiwan / Hong Kong / Macau without an explicit Simplified script.
        hant = "hant" in parts or ("hans" not in parts and len(parts) > 1 and parts[1] in ("tw", "hk", "mo"))
        return "zh-Hant" if hant else "zh"
    code = "id" if parts[0] == "in" else parts[0]
    return code if code in SUPPORTED_LANGUAGES else "zh"


def m(zh, en, *, key=None, args=None):
    out = {"zh": zh, "en": en}
    if key is not None:
        out["_i18n"] = {"key": key, "args": args or {}}
    return out


def warn(zh, en, *, key=None, args=None):
    """A warning requiring attention, rendered in yellow; other notes are informational."""
    return dict(m(zh, en, key=key, args=args), level="warn")


def _load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


def load_alliance():
    return _load("alliance.json")


def load_heroes():
    return _load("heroes.json")["heroes"]


def load_tables():
    return _load("stats.json")


# ------------------------------------------------------------------ 1. Input validation
def _int(value, lo, hi, label):
    try:
        x = int(number_input.integer(value))
    except (TypeError, ValueError):
        raise InputError(m(f"{label[0]}要填整数", f"{label[1]} must be a whole number", key='{p0} must be a whole number', args={'p0': f'{label[1]}'}))
    if not lo <= x <= hi:
        raise InputError(m(f"{label[0]}应在 {lo:,}～{hi:,} 之间", f"{label[1]} must be between {lo:,} and {hi:,}", key='{p0} must be between {p1} and {p2}', args={'p0': f'{label[1]}', 'p1': f'{lo:,}', 'p2': f'{hi:,}'}))
    return x


def _dict(raw, key):
    v = raw.get(key)
    return v if isinstance(v, dict) else {}


def _blank(v):
    return v is None or (isinstance(v, str) and v.strip() in ("", "?", "-", "—"))


def _num(value, lo, hi, label, lang="zh"):
    """Parse localized decimal/grouping separators while preserving canonical JSON numbers."""
    try:
        x = float(number_input.sum_number(value, lang))
    except (TypeError, ValueError):
        raise InputError(m(f"{label[0]}要填数字", f"{label[1]} must be a number", key='{p0} must be a number', args={'p0': f'{label[1]}'}))
    if not math.isfinite(x) or not lo <= x <= hi:
        raise InputError(m(f"{label[0]}应在 {lo:g}～{hi:g} 之间", f"{label[1]} must be between {lo:g} and {hi:g}", key='{p0} must be between {p1} and {p2}', args={'p0': f'{label[1]}', 'p1': f'{lo:g}', 'p2': f'{hi:g}'}))
    return round(x, 4)


PIECES = 2                      # Helmet and boots; gloves and armor provide health rather than damage.
PIECE_NAME = (("头盔", "helmet"), ("鞋子", "boots"))
HP_PIECE_NAME = (("铠甲", "armor"), ("护手", "gloves"))   # Health-only pieces: validated and saved, never used in damage.


def parse_piece(g, hg, zh, en, k, names=PIECE_NAME):
    """One hero gear piece: unspecified, none, epic, or legendary with integer enhancement/mastery."""
    g = g if isinstance(g, dict) else {}
    pz, pe = names[k]
    r = str(g.get("rarity") or "").strip()
    if r in ("", "?"):
        return None
    if r == "none":
        return {"rarity": "none", "plus": 0, "mastery": 0}
    if r not in ("epic", "legend"):
        raise InputError(m(f"{zh}英雄{pz}的品质不对", f"{en} hero {pe} quality is invalid", key='{p0} hero {p1} quality is invalid', args={'p0': f'{en}', 'p1': f'{pe}'}))
    plus = _int(0 if _blank(g.get("plus")) else g.get("plus"), 0, int(hg["max_plus"]),
                (f"{zh}英雄{pz}的强化等级", f"{en} hero {pe} enhancement"))
    mastery = 0
    if r == "legend":
        mastery = _int(0 if _blank(g.get("mastery")) else g.get("mastery"), 0, int(hg["max_mastery"]),
                       (f"{zh}英雄{pz}的精通等级", f"{en} hero {pe} mastery"))
    return {"rarity": r, "plus": plus, "mastery": mastery}


def parse_stats(raw, tables, lang="zh"):
    """Optional own-rally stats; unspecified fields become None and later use the reference."""
    st = raw if isinstance(raw, dict) else {}
    hg, gem_tab = tables["hero_gear"], tables["gems"]
    out = {"gear": {}, "gear_hp": {}, "excl": {}, "lord": {}, "gems": {}}
    gear_raw, hp_raw, excl_raw, lord_raw, gems_raw = (_dict(st, k) for k in ("gear", "gear_hp", "excl", "lord", "gems"))
    for t in TYPES:
        zh, en = TYPE_NAME[t]
        g = gear_raw.get(t)
        # New format: separate [helmet, boots]. A legacy dict represents two identical pieces.
        pieces = list(g) if isinstance(g, list) else [g, g] if isinstance(g, dict) else [None, None]
        if len(pieces) != PIECES:
            raise InputError(m(f"{zh}英雄装备要分头盔、鞋子两件填", f"{en} hero gear: enter the helmet and boots separately", key='{p0} hero gear: enter the helmet and boots separately', args={'p0': f'{en}'}))
        parsed = [parse_piece(pc, hg, zh, en, k) for k, pc in enumerate(pieces)]
        out["gear"][t] = None if all(pc is None for pc in parsed) else parsed
        # Armor and gloves add health only. Members may record them, but fill_stats and contrib never read them.
        g = hp_raw.get(t)
        pieces = [None] * len(HP_PIECE_NAME) if g is None else g
        if not isinstance(pieces, list) or len(pieces) != len(HP_PIECE_NAME):
            raise InputError(m(f"{zh}英雄铠甲、护手要分两件填", f"{en} hero gear: enter the armor and gloves separately", key='{p0} hero gear: enter the armor and gloves separately', args={'p0': f'{en}'}))
        parsed = [parse_piece(pc, hg, zh, en, k, HP_PIECE_NAME) for k, pc in enumerate(pieces)]
        out["gear_hp"][t] = None if all(pc is None for pc in parsed) else parsed

        v = excl_raw.get(t)
        out["excl"][t] = None if _blank(v) else _int(v, 0, int(tables["exclusive"]["max_plus"]),
                                                      (f"{zh}英雄的专属装备等级", f"{en} hero exclusive gear level"))
        v = lord_raw.get(t)
        out["lord"][t] = None if _blank(v) else _num(v, 0, tables["lord_gear"]["max_total"],
                                                     (f"{zh}领主装备攻击力", f"{en} lord gear attack"), lang)
        v = gems_raw.get(t)
        if v is None or v == "" or (isinstance(v, list) and all(_blank(x) for x in v)):
            out["gems"][t] = None
        elif isinstance(v, list) and len(v) == int(gem_tab["per_type"]):
            top = len(gem_tab["lethality"]) - 1
            out["gems"][t] = [0 if _blank(x) else _int(x, 0, top, (f"{zh}宝石等级", f"{en} gem level")) for x in v]
        else:
            raise InputError(m(f"{zh}宝石要填 {gem_tab['per_type']} 颗", f"{en} gems: enter {gem_tab['per_type']} levels", key='{p0} gems: enter {p1} levels', args={'p0': f'{en}', 'p1': f"{gem_tab['per_type']}"}))

    def opt(key, fn):
        v = st.get(key)
        return None if _blank(v) else fn(v)

    out["set"] = opt("set", lambda v: _num(v, 0, tables["lord_gear"]["max_set"], ("套装攻击力", "Set attack bonus"), lang))
    out["master"] = opt("master", lambda v: _num(v, 0, tables["master"]["max"], ("大师部队攻击力", "Master troop attack"), lang))
    out["hunt"] = opt("hunt", lambda v: _int(v, 0, len(tables["hunt"]["pct"]) - 1, ("狩猎本能等级", "Hunting Instinct level")))
    out["gaze"] = opt("gaze", lambda v: _int(v, 0, len(tables["gaze"]["pct"]) - 1, ("恐怖凝视等级", "Pet gaze skill level")))
    return out


def clean_name(v):
    """In-game name without control characters; plans and data recall share this normalization."""
    return re.sub(r"[\x00-\x1f\x7f]", "", str(v)).strip()


def can_lead(hero, alliance):
    """Use the same joining-lead rule for validation, assignment, and the member form."""
    return (hero["id"] in alliance.get("joining_leads", ())
            and hero["s1"]["offensive"] is True and hero.get("rarity") != "R")


JOIN_CAP_RANGE = (10_000, 1_000_000)


def join_cap(inp, alliance):
    """Per-march cap when joining someone else's rally: the member's entry, else the alliance default. None = no cap."""
    return inp["join_cap"] if "join_cap" in inp else alliance.get("join_cap")


def parse_input(raw, alliance, heroes, tables=None):
    if not isinstance(raw, dict):
        raise InputError(m("数据格式不对", "Bad request"))
    lang = language(raw.get("lang"))
    self_rally = bool(raw.get("self_rally", True))
    by_id = {h["id"]: h for h in heroes}
    player = _dict(raw, "player")
    name = clean_name(player.get("name", ""))
    if not 1 <= len(name) <= 32:
        raise InputError(m("请填写游戏名（1～32 个字）", "Please enter your game name (1–32 characters)"))
    gid = str(player.get("gid", "") or "").strip()
    if gid and not re.fullmatch(r"\d{1,20}", gid):
        raise InputError(m("游戏 ID 只能填数字", "Game ID must be digits only"))

    inv_raw = _dict(raw, "inventory")
    inv = {t: _int(inv_raw.get(t, 0) or 0, 0, 5_000_000, (TYPE_NAME[t][0] + "数量", TYPE_NAME[t][1] + " count")) for t in TYPES}
    if sum(inv.values()) <= 0:
        raise InputError(m("兵力不能全是 0", "Troop counts can't all be 0"))
    base = _int(raw.get("base_capacity"), 1_000, 1_000_000, ("不带英雄时的出征容量", "March capacity without heroes"))
    n = _int(raw.get("marches"), 1, int(alliance.get("max_marches", 8)), ("队数", "Number of marches"))
    # Joining cap: a request without the field (older pages) keeps the alliance default; a blank entry means no cap.
    if "join_cap" in raw:
        jc = None if _blank(raw.get("join_cap")) else _int(raw.get("join_cap"), JOIN_CAP_RANGE[0], JOIN_CAP_RANGE[1],
                                                         ("参加集结每队上限", "Joining march cap"))
    else:
        jc = alliance.get("join_cap")

    owned = {}
    for hid, info in _dict(raw, "heroes").items():
        h = by_id.get(hid)
        if not h or not isinstance(info, dict):
            continue  # Ignore unknown heroes.
        cap = _int(info.get("cap", alliance.get("default_hero_capacity", 13470)), 0, 100_000,
                   (f"{h['zh']} 增加的容量", f"{h['en']} capacity bonus"))
        s1 = 0
        v = info.get("s1")
        # Older profiles may include levels for other offensive heroes. Keep those levels as data.
        if can_lead(h, alliance) or (h["s1"]["offensive"] is True and v not in (None, "", "?", 0, "0")):
            if v in (None, "", "?"):
                raise InputError(m(f"请选择 {h['zh']} 的首技能等级", f"Please choose {h['en']}'s first skill level", key="Please choose {p0}'s first skill level", args={'p0': f"{h['en']}"}))
            s1 = _int(v, 1, 5, (f"{h['zh']} 的首技能等级", f"{h['en']} first skill level"))
        owned[hid] = {"cap": cap, "s1": s1}

    x0 = {}
    x0_raw = _dict(raw, "x0")
    for t in TYPES:
        v = str(x0_raw.get(t, "auto") or "auto") if self_rally else "auto"
        if v not in ("auto", "none") and (v not in owned or by_id[v]["type"] != t):
            raise InputError(m(f"自开队的{TYPE_NAME[t][0]}英雄要从你拥有的{TYPE_NAME[t][0]}英雄里选",
                               f"Your rally's {TYPE_NAME[t][1].lower()} hero must be one you own", key="Your rally's {p0} hero must be one you own", args={'p0': f'{TYPE_NAME[t][1].lower()}'}))
        x0[t] = v

    raw_stats = _dict(raw, "stats")
    ignored_self_stats = not self_rally and any(
        value not in (None, "", {}, []) for key, value in raw_stats.items() if key != "hunt")
    # Keep the browser's unused fields in memory, never validate or store them here.
    effective_stats = raw_stats if self_rally else {"hunt": raw_stats.get("hunt")}
    return {
        "lang": lang,
        "name": name, "gid": gid, "inventory": inv, "base": base, "marches": n, "join_cap": jc,
        "self_rally": self_rally, "top_access": bool(raw.get("top_access", True)),
        "owned": owned, "x0": x0,
        "stats": parse_stats(effective_stats, tables or load_tables(), lang),
        "ignored_self_stats": ignored_self_stats,
    }


# ------------------------------------------------------------------ Own-rally stats -> damage factors
# Keep formulas and operation order synchronized with static/model.js; cross-runtime tests enforce this.
def fill_stats(st, ref):
    """Fill unspecified fields from the reference. Exclusive gear stays None to use the reference troop slot rather than assuming matching hero equipment."""
    eff = {"gear": {}, "excl": {}, "lord": {}, "gems": {}}
    for t in TYPES:
        rg = ref["gear"][t]
        ref_pieces = rg if isinstance(rg, list) else [rg] * PIECES   # Reference gear may use one object for two identical pieces.
        mine = st["gear"][t] or [None] * PIECES
        eff["gear"][t] = [dict(p if p is not None else ref_pieces[k]) for k, p in enumerate(mine)]
        eff["excl"][t] = st["excl"][t]
        eff["lord"][t] = st["lord"][t] if st["lord"][t] is not None else ref["lord"][t]
        eff["gems"][t] = list(st["gems"][t] if st["gems"][t] is not None else ref["gems"][t])
    for k in ("set", "master", "hunt", "gaze"):
        eff[k] = st[k] if st[k] is not None else ref[k]
    return eff


def gear_piece(g, hg):
    """Troop-type lethality percentage from one helmet or pair of boots."""
    r = g.get("rarity")
    if r not in ("epic", "legend"):
        return 0.0
    k = hg[r]
    return (k["base"] + k["per_plus"] * g.get("plus", 0)) * (1 + k["mastery"] * g.get("mastery", 0))


def contrib(eff, slot, tables, by_id, ref_c=None):
    """Own-rally stat contributions; slot maps troop types to hero IDs or None."""
    hg, rally_tab, gem_tab = tables["hero_gear"], tables["exclusive"]["rally_lethality"], tables["gems"]["lethality"]
    c = {"gear": {}, "excl": {}, "rally": {}, "gems": {}, "lord": {}, "excl_ref": {}}
    for t in TYPES:
        h = by_id.get(slot.get(t)) if slot.get(t) else None
        c["gear"][t] = gear_piece(eff["gear"][t][0], hg) + gear_piece(eff["gear"][t][1], hg) if h else 0.0
        n, ex = eff["excl"][t], (h or {}).get("exclusive")
        c["excl_ref"][t] = False
        if h is None:
            c["excl"][t], c["rally"][t] = 0.0, 0.0
        elif n is None or ex is None:  # Missing or unverified exclusive gear falls back to the reference troop slot.
            c["excl"][t] = ref_c["excl"][t] if ref_c else 0.0
            c["rally"][t] = ref_c["rally"][t] if ref_c else 0.0
            c["excl_ref"][t] = True
        else:
            c["excl"][t] = ex["rate"] * n
            # Gear levels 2, 4, 6, 8, 10 raise the Expedition skill a rally uses; odd levels raise the Conquest skill (arena).
            c["rally"][t] = rally_tab[n // 2] if ex.get("rally") else 0.0
        acc = 0.0
        for lv in eff["gems"][t]:
            acc = acc + gem_tab[lv]
        c["gems"][t] = acc
        c["lord"][t] = float(eff["lord"][t])
    c["set"] = float(eff["set"])
    c["master"] = float(eff["master"])
    c["gaze"] = float(tables["gaze"]["pct"][eff["gaze"]])
    c["hunt"] = float(tables["hunt"]["pct"][eff["hunt"]])
    return c


def x0_factor(c, other):
    """Compute each troop type's (1+attack%)(1+lethality%)(1+rally skill%)*pet multiplier and totals."""
    rally = 0.0
    for t in TYPES:
        rally = rally + c["rally"][t]
    pet = 100.0 / (100.0 - c["gaze"])
    F, A, L = {}, {}, {}
    for t in TYPES:
        A[t] = other["attack"][t] + c["lord"][t] + c["set"] + c["master"]
        L[t] = other["lethality"][t] + c["gear"][t] + c["excl"][t] + c["gems"][t]
        F[t] = (1 + A[t] / 100) * (1 + L[t] / 100) * (1 + rally / 100) * pet
    return F, A, L, rally


def reference_model(alliance, tables, by_id):
    ref = alliance["stats_reference"]
    other = {"attack": ref["other_attack"], "lethality": ref["other_lethality"]}
    eff = fill_stats({"gear": {t: None for t in TYPES}, "excl": dict(ref["excl"]), "lord": {t: None for t in TYPES},
                      "gems": {t: None for t in TYPES}, "set": None, "master": None, "hunt": None, "gaze": None}, ref)
    c = contrib(eff, ref["heroes"], tables, by_id)
    F, A, L, rally = x0_factor(c, other)
    return {"eff": eff, "c": c, "F": F, "A": A, "L": L, "rally": rally, "other": other}


def x0_stats(inp, slot, alliance, tables, by_id):
    """Return the member's per-type own-rally factors S and Hunting Instinct multiplier P."""
    return stats_from_eff(fill_stats(inp["stats"], alliance["stats_reference"]), slot, alliance, tables, by_id)


def stats_from_eff(eff, slot, alliance, tables, by_id):
    refm = reference_model(alliance, tables, by_id)
    c = contrib(eff, slot, tables, by_id, refm["c"])
    F, A, L, rally = x0_factor(c, refm["other"])
    S = {t: F[t] / refm["F"][t] for t in TYPES}
    return {"eff": eff, "c": c, "F": F, "A": A, "L": L, "rally": rally, "S": S,
            "P": 1 + c["hunt"] / 100, "ref": refm}


# ------------------------------------------------------------------ 2. Rally roles and heroes
def plan_roles(inp, alliance):
    """Place the own rally first, then joining tiers in configured order; repeat the final tier when exhausted."""
    roles = []
    if inp["self_rally"]:
        s = alliance["self"]
        roles.append({"role": "self", "zh": s["zh"], "en": s["en"], "weight": s["weight"],
                      "range": s.get("range"), "leaders": "", "priority": 0})
    tiers = [t for t in alliance["tiers"] if not (t.get("optional") and not inp["top_access"])]
    for k, t in enumerate(tiers):
        room = int(t.get("per_member", 1)) if k < len(tiers) - 1 else inp["marches"]
        for _ in range(room):
            if len(roles) >= inp["marches"]:
                break
            roles.append({"role": t["id"], "zh": t["zh"], "en": t["en"], "weight": t["weight"],
                          "range": t.get("range"), "leaders": t.get("leaders", ""), "priority": k + 1})
    for i, r in enumerate(roles):
        r["name"] = f"X{i}"
    return roles


def assign_heroes(inp, roles, alliance, heroes):
    by_id = {h["id"]: h for h in heroes}
    order = {h["id"]: i for i, h in enumerate(heroes)}
    owned = inp["owned"]
    rank = {c: i for i, c in enumerate(alliance.get("lead_order") or DEFAULT_LEAD_ORDER)}
    used = set()
    team = [[] for _ in roles]
    joins = [i for i, r in enumerate(roles) if r["role"] != "self"]

    strength = alliance.get("lead_strength") or {}

    def lead_key(h):  # Higher levels first; at the same level the larger bonus per level, then the alliance's skill-class order.
        return (-owned[h]["s1"], -strength.get(h, 5), rank.get(by_id[h]["s1"]["cls"], 99), order[h])

    leads = sorted((h for h in owned if can_lead(by_id[h], alliance)), key=lead_key)

    # Honor manual own-rally choices; Auto uses x0 priority without taking required joining leaders, except a hero whose
    # verified exclusive gear has a rally skill (Marlin): that skill counts only in the own rally, and as a joining lead
    # under a cap at or below base capacity the hero adds no troops, so moving it out could only lose damage.
    for i, r in enumerate(roles):
        if r["role"] != "self":
            continue
        for t in TYPES:
            pick = inp["x0"][t]
            if pick in owned and pick not in used:
                team[i].append(pick)
                used.add(pick)
        for t in TYPES:
            if inp["x0"][t] != "auto":
                continue
            cands = sorted((h for h in owned if by_id[h]["type"] == t and h not in used),
                           key=lambda h: (by_id[h].get("x0", 99), order[h]))
            for h in cands:
                spare = len([x for x in leads if x not in used and x != h]) >= len(joins)
                if h not in leads or spare or (by_id[h].get("exclusive") or {}).get("rally"):
                    team[i].append(h)
                    used.add(h)
                    break

    # Assign higher-level joining leaders to stronger rallies.
    free_leads = [h for h in leads if h not in used]
    for i in joins:
        if not free_leads:
            break
        h = free_leads.pop(0)
        team[i].append(h)
        used.add(h)

    # Add distinct-type capacity fillers only to marches with a leader; prefer non-leaders, larger capacity, then R/SR rarity.
    # Without a joining cap every led march fills all three hero slots, since each hero adds capacity.
    cap = join_cap(inp, alliance)
    rarity = {"R": 0, "SR": 1, "SSR": 2}
    for i in joins:
        if not team[i]:
            continue
        while cap is None or inp["base"] + sum(owned[h]["cap"] for h in team[i]) < cap:
            have = {by_id[h]["type"] for h in team[i]}
            pool = sorted((h for h in owned if h not in used and by_id[h]["type"] not in have),
                          key=lambda h: (h in leads, -owned[h]["cap"],
                                         rarity.get(by_id[h].get("rarity"), 1), order[h]))
            if not pool:
                break
            team[i].append(pool[0])
            used.add(pool[0])

    # Display the joining leader first, then Infantry, Cavalry, and Archers.
    for i, r in enumerate(roles):
        lead = [] if r["role"] == "self" else team[i][:1]
        rest = [h for h in team[i] if h not in lead]
        team[i] = lead + sorted(rest, key=lambda h: TYPES.index(by_id[h]["type"]))
    return team


# ------------------------------------------------------------------ 3. Troop optimization
def scenario_models(cfg, marches):
    """Group allocator.scenario_list scenarios by damage model: models=(alpha,kInf,kCav,kArc), scenarios=(probability,weights,model index)."""
    models, scen = [], []
    for p, W, md, _ in allocator.scenario_list(cfg, marches):
        key = (md["alpha"], md["k"]["inf"], md["k"]["cav"], md["k"]["arc"])
        if key not in models:
            models.append(key)
        scen.append((p, W, models.index(key)))
    return models, scen


def robust_solve(cfg, marches, caps, lo, hi, iters=500, lbs=None, S=None, ls_steps=40, min_iters=900):
    """Match allocator.solve_robust's initialization, Frank-Wolfe steps, 40-step golden-section search, and operation order. Cache each model's per-march sum(k*n^alpha) across rally-weight scenarios for speed. S scales coefficients per march/type; absent or unit factors preserve reference results exactly. ls_steps/min_iters support faster slider recalculation only."""
    inv = cfg["inventory"]
    M = len(marches)
    S = S or [{t: 1.0 for t in TYPES} for _ in range(M)]
    inv_r = {t: inv[t] - sum(l[t] for l in lo) for t in TYPES}
    cap_r = [caps[i] - sum(lo[i].values()) for i in range(M)]
    up = [{t: hi[i][t] - lo[i][t] for t in TYPES} for i in range(M)]
    lb_r = [max(0.0, lbs[i] - sum(lo[i].values())) for i in range(M)] if lbs else None
    W0 = [mm.get("weight", 1.0) for mm in marches]
    if lb_r and any(lb_r):
        starts = []
        for k in (allocator.K_DEF, allocator.K_ARC, {"inf": 1.0, "cav": 1.0, "arc": 1.0}):
            s = allocator.lp_max([{t: W0[i] * (k[t] * S[i][t]) for t in TYPES} for i in range(M)], inv_r, cap_r, up, lb_r)
            starts.append([{t: lo[i][t] + s[i][t] for t in TYPES} for i in range(M)])
        x = [{t: sum(s[i][t] for s in starts) / len(starts) for t in TYPES} for i in range(M)]
        iters = max(iters, min_iters)
    else:
        x = allocator.solve_single(cfg, marches, W0, {"alpha": 0.5, "k": {"inf": 0.14, "cav": 0.44, "arc": 1.0}}, caps, lo, hi)

    models, scen = scenario_models(cfg, marches)
    rng = range(M)
    # kS[j][i] = model j coefficient multiplied by march i's stat factor.
    kS = [[{t: key[1 + TYPES.index(t)] * S[i][t] for t in TYPES} for i in rng] for key in models]

    # Use built-in sum() to match allocator.D and Python 3.12+ compensated summation exactly.
    def per_model(y):
        return [[sum([kj[i]["inf"] * (max(r["inf"], 0.0) ** a), kj[i]["cav"] * (max(r["cav"], 0.0) ** a),
                      kj[i]["arc"] * (max(r["arc"], 0.0) ** a)])
                 for i, r in enumerate(y)] for (a, _, _, _), kj in zip(models, kS)]

    def dvals(v):
        return [sum([W[i] * v[j][i] for i in rng]) for _, W, j in scen]

    def value(y):
        tot = 0.0
        for (p, _, _), d in zip(scen, dvals(per_model(y))):
            if d <= 0:
                return -math.inf
            tot += p * math.log(d)
        return tot

    for _ in range(iters):
        ds = dvals(per_model(x))
        pw = [[{t: max(x[i][t], 1.0) ** (key[0] - 1) for t in TYPES} for i in rng] for key in models]
        grad = [{t: 0.0 for t in TYPES} for _ in rng]
        for (p, W, j), d in zip(scen, ds):
            a, kj, pj = models[j][0], kS[j], pw[j]
            for i in rng:
                g, q, kk = grad[i], pj[i], kj[i]
                for t in TYPES:
                    g[t] += p * W[i] * kk[t] * a * q[t] / d
        s = allocator.lp_max(grad, inv_r, cap_r, up, lb_r)
        s = [{t: lo[i][t] + s[i][t] for t in TYPES} for i in rng]
        dirn = [{t: s[i][t] - x[i][t] for t in TYPES} for i in rng]
        if sum(grad[i][t] * dirn[i][t] for i in rng for t in TYPES) < 1e-9:
            break
        a_, b_ = 0.0, 1.0
        f = lambda g_: value([{t: x[i][t] + g_ * dirn[i][t] for t in TYPES} for i in rng])
        for _ in range(ls_steps):
            m1, m2 = a_ + (b_ - a_) * 0.382, a_ + (b_ - a_) * 0.618
            if f(m1) < f(m2):
                a_ = m1
            else:
                b_ = m2
        g_ = (a_ + b_) / 2
        x = [{t: x[i][t] + g_ * dirn[i][t] for t in TYPES} for i in rng]
    return x


def build_model(inp, roles, team, alliance):
    """Convert normalized member input into the V7.3 allocator configuration."""
    n = len(roles)
    inv = dict(inp["inventory"])
    capacity = [inp["base"] + sum(inp["owned"][h]["cap"] for h in team[i]) for i in range(n)]
    cap = join_cap(inp, alliance)
    limit = [c if r["role"] == "self" or cap is None else min(c, cap) for c, r in zip(capacity, roles)]
    min_inf = min(int(alliance.get("min_inf_per_march", 0)), inv["inf"] // n)
    groups = {}
    for r in roles:
        if r["role"] != "self" and r.get("range"):
            groups.setdefault(r["role"], []).append(r["name"])
    marches = []
    for i, r in enumerate(roles):
        mm = {"name": r["name"], "weight": r["weight"], "heroes": len(team[i])}
        if r.get("range"):
            mm["range"] = list(r["range"])
        if min_inf > 0:
            mm["min"] = {"inf": min(min_inf, limit[i])}
        marches.append(mm)
    cfg = {
        "inventory": inv,
        "scenarios": {"base_prob": allocator.BASE_SCENARIO_PROBABILITY,
                      "groups": [g for g in groups.values() if len(g) > 1],
                      "models": json.loads(json.dumps(allocator.DEFAULT_DAMAGE_MODELS))},
    }
    notes, want = [], []
    join_min = float(alliance.get("join_min") or 0)
    for i, r in enumerate(roles):
        w = 0.0 if r["role"] == "self" else join_min
        if w > limit[i]:
            notes.append(warn(f"{r['name']} 最多只能带 {limit[i]:,}，达不到联盟推荐的 {join_min:,.0f}，按装满算。",
                           f"{r['name']} can only carry {limit[i]:,}, below the alliance's recommended {join_min:,.0f}; it is filled to capacity.", key="{p0} can only carry {p1}, below the alliance's recommended {p2}; it is filled to capacity.", args={'p0': f"{r['name']}", 'p1': f'{limit[i]:,}', 'p2': f'{join_min:,.0f}'}))
            w = float(limit[i])
        want.append(w)
    # The effective minimum is max(recommended size, required Infantry), including the own rally's Infantry reserve.
    # With 90,000 total troops and a 5,000 own-rally reserve, only 85,000 remain for a joining march.
    need = sum(max(w, float((mm.get("min") or {}).get("inf", 0))) for w, mm in zip(want, marches))
    lbs = list(want)
    if any(want) and need > sum(inv.values()):
        notes.append(warn("总兵力不够让每队都达到联盟推荐的人数，这次不按推荐下限算；可以考虑少出几队。",
                       "Not enough troops for every march to reach the recommended size, so that minimum is ignored; consider sending fewer marches."))
        lbs = [0.0] * n
    return cfg, marches, capacity, limit, (lbs if any(lbs) else None), notes, want


def objective(alliance):
    """"expected" (V8 default): maximize expected damage exactly; "robust": the V7.3 sum(probability * log(damage))."""
    return "robust" if (alliance.get("objective") or "expected") == "robust" else "expected"


def solve(inp, roles, team, alliance, solver=None, S=None, fast=False, sink=None):
    cfg, marches, capacity, limit, lbs, notes, want = build_model(inp, roles, team, alliance)
    try:
        lo, hi = allocator.bounds(cfg, marches, limit)
    except SystemExit as e:  # The reference allocator reports infeasibility with SystemExit.
        raise InputError(m(f"兵力和容量对不上：{e}", f"Troops and capacity don't fit: {e}", key="Troops and capacity don't fit: {p0}", args={'p0': f'{e}'}))
    if solver is None and objective(alliance) == "expected":
        # Exact on the 100-troop grid, so no rounding, tidying, or polishing follows; fast mode gives the same result.
        models, scen = scenario_models(cfg, marches)
        terms = allocator.expected_terms(models, scen, S or [{t: 1.0 for t in TYPES} for _ in marches])
        plan = allocator.solve_expected(cfg["inventory"], limit, lo, hi, terms, int(alliance.get("round_to", 100)), lbs, sink)
        return plan, {"capacity": capacity, "limit": limit, "lbs": lbs, "lo": lo, "notes": notes, "x": plan,
                      "cfg": cfg, "marches": marches, "want": want, "exact": True}
    if solver is not None:
        x = solver(cfg, marches, limit, lo, hi, lbs)
    elif fast:  # Slider-release recalculation uses fewer iterations; error is about 0.03%, similar to rounding error.
        w = alliance.get("whatif") or {}
        x = robust_solve(cfg, marches, limit, lo, hi, iters=int(w.get("iters", 400)), lbs=lbs, S=S,
                         ls_steps=int(w.get("line_search", 24)), min_iters=0)
    else:
        x = robust_solve(cfg, marches, limit, lo, hi, lbs=lbs, S=S)
    plan = allocator.round_plan(x, cfg, limit, lo, hi, int(alliance.get("round_to", 100)), lbs)
    return plan, {"capacity": capacity, "limit": limit, "lbs": lbs, "lo": lo, "notes": notes, "x": x,
                  "cfg": cfg, "marches": marches, "want": want}


def tidy(plan, limit, lo, lbs, sink, grain):
    """Round non-sink marches to the nearest grain and move same-type remainders to the sink (the own rally when present), preserving totals and all bounds."""
    out = [dict(r) for r in plan]
    if grain <= 1 or sink is None:
        return out

    def need(j):
        return lbs[j] if lbs else 0

    for i in range(len(out)):
        if i == sink:
            continue
        for t in TYPES:
            r = out[i][t] % grain
            if not r:
                continue
            moves = (grain - r, -r) if grain - r <= r else (-r, grain - r)  # A positive transfer moves troops from the sink into this march.
            for mv in moves:
                ti, ts = sum(out[i].values()), sum(out[sink].values())
                if (out[i][t] + mv >= lo[i][t] and out[sink][t] - mv >= lo[sink][t]
                        and ti + mv <= limit[i] and ts - mv <= limit[sink]
                        and ti + mv >= min(need(i), ti) and ts - mv >= min(need(sink), ts)):
                    out[i][t] += mv
                    out[sink][t] -= mv
                    break
    return out


def plan_value(plan, models, scen, S):
    """Robust objective sum(probability * log(damage)) for a rounded plan."""
    per = [[sum([key[1] * S[i]["inf"] * (max(r["inf"], 0.0) ** key[0]), key[2] * S[i]["cav"] * (max(r["cav"], 0.0) ** key[0]),
                 key[3] * S[i]["arc"] * (max(r["arc"], 0.0) ** key[0])]) for i, r in enumerate(plan)] for key in models]
    tot = 0.0
    for p, W, j in scen:
        d = sum([W[i] * per[j][i] for i in range(len(plan))])
        if d <= 0:
            return -math.inf
        tot += p * math.log(d)
    return tot


POLISH_MIN_GAIN = 5e-5  # Require approximately 0.005% gain per 100-troop transfer to repair significant rounding losses, such as 99,800 in the top rally.


def polish(plan, info, S, grain, max_moves=60):
    """Repeatedly apply the best sufficiently beneficial 100-troop transfer without violating capacities, Infantry reserves, or recommended lower bounds."""
    models, scen = scenario_models(info["cfg"], info["marches"])
    limit, lo, lbs = info["limit"], info["lo"], info["lbs"]
    out = [dict(r) for r in plan]
    M = len(out)
    cur = plan_value(out, models, scen, S)
    for _ in range(max_moves):
        best = None
        for i in range(M):
            if sum(out[i].values()) + grain > limit[i]:
                continue
            for j in range(M):
                if i == j or (lbs and sum(out[j].values()) - grain < lbs[j] - 1e-9):
                    continue
                for t in TYPES:
                    if out[j][t] - grain < lo[j][t] - 1e-9:
                        continue
                    out[i][t] += grain
                    out[j][t] -= grain
                    v = plan_value(out, models, scen, S)
                    out[i][t] -= grain
                    out[j][t] += grain
                    if v > cur + POLISH_MIN_GAIN and (best is None or v > best[0]):
                        best = (v, i, j, t)
        if best is None:
            break
        cur, i, j, t = best
        out[i][t] += grain
        out[j][t] -= grain
    return out


# ------------------------------------------------------------------ 4. Results and dispatch guidance
def advice(r, has_top):
    lz = f"（{r['leaders']}）" if r.get("leaders") else ""
    le = f" ({r['leaders']})" if r.get("leaders") else ""
    texts = {
        "self": m("每波自己开一车；宠物、官职等加成开在这一队。",
                  "Start your own rally every wave; use pet and title buffs on this one."),
        "top": m(f"只进最强车{lz}。除非确定能在它下一车发车前回城，否则不进别的车。",
                 f"Only join the strongest rally{le}. Don't join anything else unless you're sure to be back before its next rally.", key="Only join the strongest rally{p0}. Don't join anything else unless you're sure to be back before its next rally.", args={'p0': f'{le}'}),
        "second": (m(f"进第二强车{lz}；你的最强车队伍不在家时，由这一队去顶最强车。",
                     f"Join the 2nd strongest rally{le}; if your strongest-rally march is away, send this one there instead.", key='Join the 2nd strongest rally{p0}; if your strongest-rally march is away, send this one there instead.', args={'p0': f'{le}'})
                   if has_top else m(f"进第二强车{lz}。", f"Join the 2nd strongest rally{le}.", key='Join the 2nd strongest rally{p0}.', args={'p0': f'{le}'})),
        "early": m("普通车，越早加入越好：技能更容易入选，也不会被截断。",
                   "Regular rallies: join as early as possible, so your skill is more likely to count and you don't get cut off."),
        "late": m("进任何还有空位的车。", "Join any rally that still has room."),
    }
    return texts.get(r["role"], m(f"进{r['zh']}{lz}。", f"Join: {r['en']}{le}.", key='Join: {p0}{p1}.', args={'p0': f"{r['en']}", 'p1': f'{le}'}))


def dispatch_steps(out):
    """Generate each wave's dispatch sequence in priority order."""
    def names(role):
        return [x["name"] for x in out if x["role"] == role]

    steps = []
    own, top, second, early, late = names("self"), names("top"), names("second"), names("early"), names("late")
    if own:
        steps.append(m(f"每波开始先用 {own[0]} 自己开车。", f"At the start of each wave, start your own rally with {own[0]}.", key='At the start of each wave, start your own rally with {p0}.', args={'p0': f'{own[0]}'}))
    if top:
        zh = f"它不在家时，让 {second[0]} 去顶。" if second else ""
        en = f" If it's away, send {second[0]} instead." if second else ""
        steps.append(m(f"{top[0]} 留给最强车：它一开车就加入。{zh}",
                       f"Keep {top[0]} for the strongest rally and join as soon as it opens.{en}", key='Keep {p0} for the strongest rally and join as soon as it opens.{p1}', args={'p0': f'{top[0]}', 'p1': f'{en}'}))
    if second:
        steps.append(m(f"{'、'.join(second)} 进第二强车。", f"{', '.join(second)}: join the 2nd strongest rally.", key='{p0}: join the 2nd strongest rally.', args={'p0': f"{', '.join(second)}"}))
    if early:
        steps.append(m(f"{'、'.join(early)} 进普通车，越早越好。", f"{', '.join(early)}: join regular rallies, as early as possible.", key='{p0}: join regular rallies, as early as possible.', args={'p0': f"{', '.join(early)}"}))
    if late:
        steps.append(m(f"{'、'.join(late)} 最后出，进任何还有空位的车。", f"{', '.join(late)}: send last, into any rally with room.", key='{p0}: send last, into any rally with room.', args={'p0': f"{', '.join(late)}"}))
    if len(out) >= 3:
        last = out[-1]["name"]
        steps.append(m(f"忙不过来时先不出 {last}：错过最强车的损失远大于少出一队。",
                       f"If you can't keep up, skip {last} first: missing the strongest rally costs far more than one fewer march.", key="If you can't keep up, skip {p0} first: missing the strongest rally costs far more than one fewer march.", args={'p0': f'{last}'}))
    return steps


def _pct(n, cap):
    return int(n * 100 / cap + 0.5) if cap else 0


def stat_notes(inp, slot, has_self, xs, by_id):
    st, notes = inp["stats"], []
    x0_only = any(st["gear"][t] is not None or st["excl"][t] is not None or st["lord"][t] is not None
                  or st["gems"][t] is not None for t in TYPES) or any(st[k] is not None for k in ("set", "master", "gaze"))
    if not has_self:
        if x0_only or inp.get("ignored_self_stats"):
            notes.append(m("你这次没自己开车：装备、宝石、大师攻击、宠物只在自己开的车里生效（官方规则：集结只看发起人的属性），所以只算了狩猎本能。",
                           "You're not starting your own rally: gear, gems, master attack and pets only count in a rally you start "
                           "(official rule: a rally uses the starter's stats), so only Hunting Instinct was applied."))
        return notes
    for t in TYPES:
        zh, en = TYPE_NAME[t]
        h = by_id.get(slot[t]) if slot[t] else None
        gear_in = any(p is not None and p["rarity"] != "none" for p in (st["gear"][t] or []))
        if h is None and (gear_in or st["excl"][t] is not None):
            notes.append(warn(f"自开队没有{zh}英雄，你填的{zh}英雄装备 / 专属没算进去。",
                           f"Your rally has no {en.lower()} hero, so the {en.lower()} hero gear / exclusive you entered wasn't used.", key="Your rally has no {p0} hero, so the {p1} hero gear / exclusive you entered wasn't used.", args={'p0': f'{en.lower()}', 'p1': f'{en.lower()}'}))
        elif h is not None and st["excl"][t] is not None and not h.get("exclusive"):
            notes.append(m(f"{h['zh']}的专属装备数值还没在游戏里核对，先按管理员的估算。",
                           f"{h['en']}'s exclusive gear values haven't been verified yet, so the admin's values are used.", key="{p0}'s exclusive gear values haven't been verified yet, so the admin's values are used.", args={'p0': f"{h['en']}"}))
    return notes


def compute(raw, alliance=None, heroes=None, solver=None, fast=False, tables=None):
    """Return (result, normalized input), raising InputError on invalid input. fast=True performs unsaved slider-release recalculation."""
    alliance = alliance or load_alliance()
    heroes = heroes or load_heroes()
    tables = tables or load_tables()
    by_id = {h["id"]: h for h in heroes}
    inp = parse_input(raw, alliance, heroes, tables)
    roles = plan_roles(inp, alliance)
    team = assign_heroes(inp, roles, alliance, heroes)
    self_i = next((i for i, r in enumerate(roles) if r["role"] == "self"), -1)
    slot = {t: None for t in TYPES}
    if self_i >= 0:
        for h in team[self_i]:
            slot[by_id[h]["type"]] = h
    xs = x0_stats(inp, slot, alliance, tables, by_id)
    S = [{t: (xs["S"][t] if i == self_i else 1.0) for t in TYPES} for i in range(len(roles))]
    sink = self_i if self_i >= 0 else len(roles) - 1
    plan, info = solve(inp, roles, team, alliance, solver, S=S, fast=fast, sink=sink)
    if not info.get("exact"):
        plan = tidy(plan, info["limit"], info["lo"], info["lbs"], sink, int(alliance.get("round_to", 100)))
        plan = polish(plan, info, S, int(alliance.get("round_to", 100)))
    capacity, limit, notes = info["capacity"], info["limit"], info["notes"]

    # Self-check both game constraints and troop accounting.
    seen = set()
    for i, members in enumerate(team):
        kinds = [by_id[h]["type"] for h in members]
        assert len(kinds) == len(set(kinds)), "同一队有两名同兵种英雄"
        assert not seen & set(members), "同一英雄出现在两队"
        seen |= set(members)
        assert sum(plan[i].values()) <= limit[i], "超过可派上限"
        if roles[i]["role"] != "self" and members:
            assert can_lead(by_id[members[0]], alliance), "参加队首位不合格"
    for t in TYPES:
        assert sum(p[t] for p in plan) <= inp["inventory"][t], "超过拥有兵力"

    has_top = any(r["role"] == "top" for r in roles)
    out = []
    for i, r in enumerate(roles):
        row = {t: int(plan[i][t]) for t in TYPES}
        out.append({
            "name": r["name"], "role": r["role"], "role_label": m(r["zh"], r["en"]), "priority": r["priority"],
            "leaders": r.get("leaders", ""),
            "heroes": [{"id": h, "zh": by_id[h]["zh"], "en": by_id[h]["en"], "type": by_id[h]["type"],
                        "lead": j == 0 and r["role"] != "self"} for j, h in enumerate(team[i])],
            "capacity": capacity[i], "limit": limit[i], "troops": row, "total": sum(row.values()),
            "game_pct": {t: _pct(row[t], capacity[i]) for t in TYPES},
            "advice": advice(r, has_top),
        })

    used = {t: sum(x["troops"][t] for x in out) for t in TYPES}
    idle = {t: inp["inventory"][t] - used[t] for t in TYPES}
    if sum(idle.values()) > 0:
        notes.append(m(f"有 {sum(idle.values()):,} 兵派不出去（容量不够）：盾 {idle['inf']:,}、骑 {idle['cav']:,}、弓 {idle['arc']:,}。",
                       f"{sum(idle.values()):,} troops can't be sent (not enough capacity): inf {idle['inf']:,}, cav {idle['cav']:,}, arc {idle['arc']:,}.", key="{p0} troops can't be sent (not enough capacity): inf {p1}, cav {p2}, arc {p3}.", args={'p0': f'{sum(idle.values()):,}', 'p1': f"{idle['inf']:,}", 'p2': f"{idle['cav']:,}", 'p3': f"{idle['arc']:,}"}))
    bare = [x["name"] for x in out if x["role"] != "self" and not x["heroes"]]
    if bare:
        notes.append(warn(f"{'、'.join(bare)} 没有可用的联盟指定首位。只派士兵，三个英雄位都留空。兵数已按无英雄容量计算。",
                          f"Send troops only in {', '.join(bare)}. All approved leads are unavailable. Leave all three hero slots empty. Troop counts use the capacity without heroes.",
                          key="Send troops only in {p0}. All approved leads are unavailable. Leave all three hero slots empty. Troop counts use the capacity without heroes.",
                          args={"p0": ", ".join(bare)}))
    unknown = [by_id[h] for h in inp["owned"] if by_id[h]["s1"]["offensive"] is None and by_id[h].get("rarity") != "R"]
    if unknown:
        notes.append(m(f"这些英雄的首技能还没核实，暂时只拿来补容量、不当首位：{'、'.join(h['zh'] for h in unknown)}。",
                       f"First skills not verified yet, so these heroes are only used for capacity for now: {', '.join(h['en'] for h in unknown)}.", key='First skills not verified yet, so these heroes are only used for capacity for now: {p0}.', args={'p0': f"{', '.join((h['en'] for h in unknown))}"}))
    notes.extend(stat_notes(inp, slot, self_i >= 0, xs, by_id))

    # Browser sliders use static/model.js and the same formulas for immediate estimates.
    models, scen = scenario_models(info["cfg"], info["marches"])
    ref = xs["ref"]
    sim = {
        "objective": objective(alliance),
        "cal": [allocator.model_scale(k[0], k[1:]) for k in models],  # Expected damage: per-model calibration factors.
        "models": [list(k) for k in models],
        "scen": [[p, list(W), j] for p, W, j in scen],
        "self": self_i,
        "S": [[S[i][t] for t in TYPES] for i in range(len(roles))],
        "limit": list(limit),
        "inventory": dict(inp["inventory"]),
        "eff": xs["eff"],
        "entered": inp["stats"],
        "slot": {t: ({"id": slot[t], "zh": by_id[slot[t]]["zh"], "en": by_id[slot[t]]["en"],
                      "excl": by_id[slot[t]].get("exclusive")} if slot[t] else None) for t in TYPES},
        "ref": {"F": ref["F"], "excl": ref["c"]["excl"], "rally": ref["c"]["rally"], "other": ref["other"]},
        "tables": {"hero_gear": tables["hero_gear"], "rally_lethality": tables["exclusive"]["rally_lethality"],
                   "gems": tables["gems"]["lethality"], "hunt": tables["hunt"]["pct"], "gaze": tables["gaze"]["pct"],
                   "max_excl": tables["exclusive"]["max_plus"]},
        "x0": {"S": xs["S"], "A": xs["A"], "L": xs["L"], "rally": xs["rally"], "excl_ref": xs["c"]["excl_ref"]},
        "P": xs["P"],
        # Browser replanning must match build_model constraints: minimum Infantry and joining-march recommendations (want).
        "rules": {"min_inf": int(alliance.get("min_inf_per_march", 0)), "join_min": int(alliance.get("join_min") or 0),
                  "want": list(info["want"]), "grain": int(alliance.get("round_to", 100))},
    }

    cap = join_cap(inp, alliance)
    tips = [
        m("把每一队存成部队编组（头像 → 部队 → 部队编组 → x0–x6），储存时选「按士兵数量储存」。按比例储存会按容量自动装满，可能超过联盟上限。",
          "Save each march as a troop preset (x0–x6), choosing to save by troop count, not by ratio. Saving by ratio fills to capacity and can exceed the alliance cap."),
        m("英雄按列出的顺序放：参加队的第一个就是首位，只有它的首技能在别人的车里生效。",
          "Place heroes in the listed order: in a joining march the first one is the lead, and only its first skill counts in someone else's rally."),
        (m("参加别人的集结这次不限人数：每队和自己开的车一样，只受部队容量限制。按表里的数填。",
           "Joining marches have no cap this time: like your own rally, each is limited only by its march capacity. Type in the numbers from the table.")
         if cap is None else
         m(f"参加别人的集结每队最多 {cap:,}，推荐 {alliance.get('join_min', 0):,} 以上；自己开车不限。按表里的数填，不要拉满。",
          f"Joining marches: at most {cap:,}, ideally {alliance.get('join_min', 0):,}+; your own rally has no cap. Type in the numbers from the table instead of maxing out.", key='Joining marches: at most {p0}, ideally {p1}+; your own rally has no cap. Type in the numbers from the table instead of maxing out.', args={'p0': f"{cap:,}", 'p1': f"{alliance.get('join_min', 0):,}"})
         if alliance.get("join_min") else
         m(f"参加别人的集结每队最多 {cap:,}；自己开车只受部队容量限制。按表里的数填，不要直接拉满。",
           f"Joining marches: at most {cap:,}; your own rally is limited only by march capacity. Type in the numbers from the table instead of maxing out.",
           key="Joining marches: at most {p0}; your own rally is limited only by march capacity. Type in the numbers from the table instead of maxing out.",
           args={"p0": f"{cap:,}"})),
        m("填好后，出征页底部的士兵比例应和表里「游戏显示」一致（按出征容量算）。",
          "After entering the numbers, the troop ratio at the bottom of the march screen should match the 'in game' percentages (they're shares of march capacity)."),
        m("兵力变了（练兵、伤兵）就重新算一次，再重新储存编组。",
          "When your troop counts change, recalculate and save the presets again."),
    ]
    result = {
        "player": {"name": inp["name"], "gid": inp["gid"]},
        "join_cap": cap,   # The joining cap this plan used; None = no cap.
        "marches": out,
        "dispatch": dispatch_steps(out),
        "used": used, "idle": idle, "inventory": inp["inventory"],
        "notes": notes, "tips": tips,
        "model": (m("兵数来自 V8 伤害期望模型：把几种伤害假设按概率加权，直接取估算伤害最高的分法，精确到每 100 兵（参加队不超过上限，自开队只受部队容量限制）。"
                    "自开队按你填的属性调整（集结只看发起人的属性，所以属性只影响自开队；没填的按管理员的数值）。"
                    "自开队英雄自己的技能还没算进伤害（只算了专属装备的集结技能），换自开队英雄或改技能等级，估算不会变。"
                    "车头强弱、属性换算都是估计值，打完熊会按战报再调。",
                    "Troop numbers come from the V8 expected-damage model: it weights several damage assumptions by probability and takes the split with the highest estimated damage, exact to 100 troops (joining marches stay within the cap; your own rally is limited only by march capacity). "
                    "Your own rally is adjusted by the stats you entered (a rally uses the starter's stats, so they only affect your own rally; blanks use the admin's values). "
                    "Your rally heroes' own skills aren't modeled yet (only exclusive-gear rally skills are), so changing those heroes or their skill levels doesn't change the estimate. "
                    "Rally strengths and stat conversions are estimates and get recalibrated after each event.")
                  if objective(alliance) == "expected" else m("兵数来自 V7.3 稳健模型：在几种伤害假设下都算一遍，挑整体最稳的分法。自开队按你填的属性调整（集结只看发起人的属性，所以属性只影响自开队；没填的按管理员的数值）。"
                   "自开队英雄自己的技能还没算进伤害（只算了专属装备的集结技能），换自开队英雄或改技能等级，估算不会变。"
                   "车头强弱、属性换算都是估计值，打完熊会按战报再调。",
                   "Troop numbers come from the V7.3 robust model, which picks the split that holds up best across several damage assumptions. "
                   "Your own rally is adjusted by the stats you entered (a rally uses the starter's stats, so they only affect your own rally; blanks use the admin's values). "
                   "Your rally heroes' own skills aren't modeled yet (only exclusive-gear rally skills are), so changing those heroes or their skill levels doesn't change the estimate. "
                   "Rally strengths and stat conversions are estimates and get recalibrated after each event.")),
        "sim": sim,
        "fast": bool(fast),
    }
    return result, inp


def watch_parent(ppid, interval=2.0):
    """Process-pool initializer: exit a worker when its parent server disappears to avoid orphan processes."""
    import threading
    import time

    def loop():
        while True:
            time.sleep(interval)
            if os.getppid() != ppid:
                os._exit(0)

    threading.Thread(target=loop, daemon=True).start()


def compute_safe(raw, fast=False):
    """Worker wrapper returning {"ok": False, "error": {...}} for invalid input instead of propagating InputError."""
    try:
        res, inp = compute(raw, fast=fast)
        return {"ok": True, "result": res, "input": inp}
    except InputError as e:
        return {"ok": False, "error": e.args[0]}


if __name__ == "__main__":
    # CLI example: python3 engine.py tests/fixtures/sample_profile.json
    with open(sys.argv[1], encoding="utf-8") as f:
        res, _ = compute(json.load(f))
    print(json.dumps(res, ensure_ascii=False, indent=1))
