#!/usr/bin/env python3
"""Kingshot seven-march bear-hunt allocator V7.3, using only Python's standard library.

Configured alliance rules allow a full own rally (X0), joining caps of 100,000, and recommended sizes of 90,000-100,000. The recommendation is reduced to capacity for hero-free 86,000-capacity marches. Run this script with bear_config.json; use --inf/--cav/--arc to override inventory, --cap X1=82000 to override a limit, --round 100 for manual-friendly counts, --compare for sensitivity analysis, or --mode check/ratio/single for validation and alternate models.

Damage is modeled as W_m * sum(k_t * n_m,t**alpha). The robust objective maximizes weighted mean log damage across configured damage models and low/high rally-weight scenarios. These are planning assumptions, not an official game formula; output indices compare plans rather than predicting exact damage."""
import argparse, json, math, os

TYPES = ("inf", "cav", "arc")
TNAME = {"inf": "Infantry", "cav": "Cavalry", "arc": "Archers"}
HERE = os.path.dirname(os.path.abspath(__file__))
K_DEF = {"inf": 0.227, "cav": 0.682, "arc": 1.0}   # Community base attack values 243/730/974; Archers receive a modeled +10% against the bear.
K_ARC = {"inf": 0.05, "cav": 0.2, "arc": 1.0}      # Scenario with Archer stats much stronger than Infantry/Cavalry.

DEFAULT_CONFIG = {
    "inventory": {"inf": 214678, "cav": 216211, "arc": 214910},
    "hero_capacity_lv80": 13470,
    "base_capacity_no_hero": 86000,
    "no_hero_capacity_note": "Checked in-game on 2026-11-28",
    "title_bonus_capacity": 0,
    "model": {"alpha": 0.5, "k": dict(K_DEF)},
    "scenarios": {
        "base_prob": 0.4,
        "groups": [["X3", "X4"], ["X5", "X6"]],
        "models": [
            {"name": "sqrt default k", "prob": 0.35, "alpha": 0.5, "k": dict(K_DEF)},
            {"name": "sqrt Archer-dominant", "prob": 0.30, "alpha": 0.5, "k": dict(K_ARC)},
            {"name": "linear default k", "prob": 0.20, "alpha": 1.0, "k": dict(K_DEF)},
            {"name": "linear Archer-dominant", "prob": 0.15, "alpha": 1.0, "k": dict(K_ARC)},
        ],
    },
    "marches": [
        {"name": "X0", "heroes": 3, "cap": None, "weight": 1.4, "range": [1.0, 2.2], "min": {"inf": 5000}},
        {"name": "X1", "heroes": 2, "cap": 100000, "min_total": 90000, "weight": 4.6, "range": [2.5, 6.9], "min": {"inf": 5000}},
        {"name": "X2", "heroes": 3, "cap": 100000, "min_total": 90000, "weight": 1.6, "range": [1.1, 2.5], "min": {"inf": 5000}},
        {"name": "X3", "heroes": 3, "cap": 100000, "min_total": 90000, "weight": 1.15, "range": [1.0, 1.34], "min": {"inf": 5000}},
        {"name": "X4", "heroes": 3, "cap": 100000, "min_total": 90000, "weight": 1.15, "range": [1.0, 1.34], "min": {"inf": 5000}},
        {"name": "X5", "heroes": 0, "cap": 100000, "min_total": 90000, "weight": 1.0, "min": {"inf": 5000}},
        {"name": "X6", "heroes": 0, "cap": 100000, "min_total": 90000, "weight": 1.0, "min": {"inf": 5000}},
    ],
}


# ------------------------------------------------------------------ Core helpers
def load_config(path):
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
        for key, val in user.items():
            if key.startswith("_"):
                continue
            if isinstance(val, dict) and isinstance(cfg.get(key), dict):
                cfg[key].update(val)
            else:
                cfg[key] = val
    return cfg


def raw_capacity(m, cfg):
    """March capacity = base without heroes + hero count * level-80 hero capacity + title bonus."""
    return cfg["base_capacity_no_hero"] + m.get("heroes", 3) * cfg["hero_capacity_lv80"] + cfg.get("title_bonus_capacity", 0)


def march_capacity(m, cfg):
    """Usable capacity is the smaller of march capacity and the rally's per-member cap."""
    raw = raw_capacity(m, cfg)
    return min(raw, m["cap"]) if m.get("cap") else raw


def bounds(cfg, marches, caps):
    lo, hi = [], []
    for m, c in zip(marches, caps):
        l = {t: 0.0 for t in TYPES}
        h = {t: float(c) for t in TYPES}
        for t, v in (m.get("min") or {}).items():
            l[t] = max(l[t], float(v))
        for t, v in (m.get("max") or {}).items():
            h[t] = min(h[t], float(v))
        for t, v in (m.get("lock") or {}).items():
            l[t] = h[t] = float(v)
        if m.get("off"):
            l = {t: 0.0 for t in TYPES}
            h = {t: 0.0 for t in TYPES}
        lo.append(l)
        hi.append(h)
    inv = cfg["inventory"]
    for t in TYPES:
        need = sum(l[t] for l in lo)
        if need > inv[t] + 1e-6:
            raise SystemExit(f"Error: locked/minimum {TNAME[t]} total {need:,.0f} exceeds inventory {inv[t]:,}")
    for m, l, c in zip(marches, lo, caps):
        if sum(l.values()) > c + 1e-6:
            raise SystemExit(f"Error: {m['name']} locked/minimum troops {sum(l.values()):,.0f} exceed capacity {c:,}")
    return lo, hi


def total_mins(cfg, marches, caps, use=True):
    """Return recommended march minimums; use full capacity and warn where capacity is insufficient."""
    lbs, notes = [], []
    for m, c in zip(marches, caps):
        want = float(m.get("min_total") or 0) if use and not m.get("off") else 0.0
        if want > c:
            notes.append(f"{m['name']} capacity {c:,} is below the recommended {want:,.0f}; fill to {c:,}")
            want = float(c)
        lbs.append(want)
    if sum(lbs) > sum(cfg["inventory"].values()) + 1e-6:
        raise SystemExit(f"Error: recommended march minimums total {sum(lbs):,.0f}, exceeding inventory {sum(cfg['inventory'].values()):,}; "
                         "send fewer marches or use --no-min-total")
    return lbs, notes


def D(plan, W, model):
    a, k = model["alpha"], model["k"]
    return sum(W[i] * sum(k[t] * (max(plan[i][t], 0.0) ** a) for t in TYPES) for i in range(len(plan)))


# ------------------------------------------------------------------ Linear subproblem (minimum-cost flow)
def lp_max(values, inv, caps, upper, lbs=None):
    """Maximize sum(values[i][t]*s[i][t]) subject to inventory, row capacities, and cell bounds. Optional row lower bounds are encouraged with a sufficiently large reward on the first lbs[i] units of each march-to-sink edge."""
    M = len(caps)
    S, Tn = 0, 4 + M
    N = Tn + 1
    g = [[] for _ in range(N)]

    def add(u, v, c, cost):
        g[u].append([v, c, cost, len(g[v])])
        g[v].append([u, 0.0, -cost, len(g[u]) - 1])

    vmax = max([values[i][t] for i in range(M) for t in TYPES] + [0.0])
    big = 100.0 * vmax + 1.0 if lbs and any(x > 0 for x in lbs) else 0.0
    eps = 1e-12 * (big + vmax) + 1e-15  # Relative tolerance prevents rounding noise from appearing as a negative cycle.
    for j, t in enumerate(TYPES):
        add(S, 1 + j, max(float(inv[t]), 0.0), 0.0)
        for i in range(M):
            if upper[i][t] > 0 and (values[i][t] > 0 or big > 0):
                add(1 + j, 4 + i, float(upper[i][t]), -max(values[i][t], 0.0))
    for i in range(M):
        c = max(float(caps[i]), 0.0)
        lb = min(max(float(lbs[i]), 0.0), c) if big > 0 else 0.0
        if lb > 0:
            add(4 + i, Tn, lb, -big)
        add(4 + i, Tn, c - lb, 0.0)
    while True:
        dist = [math.inf] * N
        prev = [None] * N
        dist[S] = 0.0
        for _ in range(N):
            changed = False
            for u in range(N):
                if dist[u] == math.inf:
                    continue
                for ei, e in enumerate(g[u]):
                    if e[1] > 1e-9 and dist[u] + e[2] < dist[e[0]] - eps:
                        dist[e[0]] = dist[u] + e[2]
                        prev[e[0]] = (u, ei)
                        changed = True
            if not changed:
                break
        if dist[Tn] >= -eps:
            break
        f, v, steps = math.inf, Tn, 0
        while v != S and steps <= N:
            u, ei = prev[v]
            f = min(f, g[u][ei][1])
            v = u
            steps += 1
        if v != S:  # A predecessor cycle can only be numerical noise here; treat it as optimal.
            break
        v = Tn
        while v != S:
            u, ei = prev[v]
            e = g[u][ei]
            e[1] -= f
            g[e[0]][e[3]][1] += f
            v = u
    s = [{t: 0.0 for t in TYPES} for _ in range(M)]
    for j, t in enumerate(TYPES):
        for e in g[1 + j]:
            if 4 <= e[0] < 4 + M:
                s[e[0] - 4][t] += g[e[0]][e[3]][1]
    return s


# ------------------------------------------------------------------ Single-model solver
def solve_single(cfg, marches, W, model, caps, lo, hi):
    inv = cfg["inventory"]
    M = len(marches)
    if model["alpha"] >= 0.999:  # Linear case: minimum-cost flow.
        vals = [{t: W[i] * model["k"][t] for t in TYPES} for i in range(M)]
        inv_r = {t: inv[t] - sum(l[t] for l in lo) for t in TYPES}
        cap_r = [caps[i] - sum(lo[i].values()) for i in range(M)]
        up = [{t: hi[i][t] - lo[i][t] for t in TYPES} for i in range(M)]
        s = lp_max(vals, inv_r, cap_r, up)
        return [{t: lo[i][t] + s[i][t] for t in TYPES} for i in range(M)]
    a, k = model["alpha"], model["k"]
    p = 1.0 / (1.0 - a)
    lam = {t: 1.0 for t in TYPES}
    mu = [0.0] * M

    def cell(i, t, lt, mi):
        w = W[i] * k[t]
        price = lt + mi
        if w <= 0:
            x = 0.0
        elif price <= 0:
            x = hi[i][t]
        else:
            x = (a * w / price) ** p
        return min(max(x, lo[i][t]), hi[i][t])

    def bisect(f, target):
        if f(0.0) <= target:
            return 0.0
        a_, b_ = 0.0, 1.0
        while f(b_) > target and b_ < 1e30:
            b_ *= 2.0
        for _ in range(70):
            mid = (a_ + b_) / 2
            if f(mid) > target:
                a_ = mid
            else:
                b_ = mid
        return b_

    for _ in range(3000):
        old = (dict(lam), list(mu))
        for t in TYPES:
            lam[t] = bisect(lambda x: sum(cell(i, t, x, mu[i]) for i in range(M)), inv[t])
        for i in range(M):
            mu[i] = bisect(lambda x: sum(cell(i, t, lam[t], x) for t in TYPES), caps[i])
        d = max(max(abs(lam[t] - old[0][t]) for t in TYPES), max(abs(mu[i] - old[1][i]) for i in range(M)))
        if d < 1e-9 * max(1.0, max(lam.values())):
            break
    return [{t: cell(i, t, lam[t], mu[i]) for t in TYPES} for i in range(M)]


# ------------------------------------------------------------------ Robust solver (Frank-Wolfe)
def weight_sets(cfg, marches):
    """Include baseline weights and each group's low/high range, varying one group at a time."""
    names = [m["name"] for m in marches]
    base = [m.get("weight", 1.0) for m in marches]
    groups, seen = [], set()
    for g in cfg["scenarios"].get("groups") or []:
        g = [n for n in g if n in names]
        if any(marches[names.index(n)].get("range") for n in g):
            groups.append(g)
        seen.update(g)
    for m in marches:
        if m.get("range") and m["name"] not in seen:
            groups.append([m["name"]])
    sets = [("Baseline", base)]
    for g in groups:
        for side, tag in ((0, "Low"), (1, "High")):
            W = list(base)
            for n in g:
                r = marches[names.index(n)].get("range")
                if r:
                    W[names.index(n)] = r[side]
            sets.append(("+".join(g) + tag, W))
    pb = cfg["scenarios"].get("base_prob", 0.4) if len(sets) > 1 else 1.0
    probs = [pb] + [(1 - pb) / (len(sets) - 1)] * (len(sets) - 1)
    return [(p, name, W) for p, (name, W) in zip(probs, sets)]


def scenario_list(cfg, marches):
    out = []
    for pw, wname, W in weight_sets(cfg, marches):
        for md in cfg["scenarios"]["models"]:
            out.append((pw * md["prob"], W, {"alpha": md["alpha"], "k": md["k"]}, f"{wname} | {md['name']}"))
    return out


def robust_value(plan, sc):
    tot = 0.0
    for p, W, md, _ in sc:
        d = D(plan, W, md)
        if d <= 0:
            return -math.inf
        tot += p * math.log(d)
    return tot


def solve_robust(cfg, marches, caps, lo, hi, iters=500, sc=None, lbs=None):
    sc = sc or scenario_list(cfg, marches)
    inv = cfg["inventory"]
    M = len(marches)
    inv_r = {t: inv[t] - sum(l[t] for l in lo) for t in TYPES}
    cap_r = [caps[i] - sum(lo[i].values()) for i in range(M)]
    up = [{t: hi[i][t] - lo[i][t] for t in TYPES} for i in range(M)]
    lb_r = [max(0.0, lbs[i] - sum(lo[i].values())) for i in range(M)] if lbs else None
    W0 = [m.get("weight", 1.0) for m in marches]
    if lb_r and any(lb_r):
        # Start from the average of several feasible vertices when total lower bounds apply.
        starts = []
        for k in (K_DEF, K_ARC, {"inf": 1.0, "cav": 1.0, "arc": 1.0}):
            s = lp_max([{t: W0[i] * k[t] for t in TYPES} for i in range(M)], inv_r, cap_r, up, lb_r)
            starts.append([{t: lo[i][t] + s[i][t] for t in TYPES} for i in range(M)])
        x = [{t: sum(s[i][t] for s in starts) / len(starts) for t in TYPES} for i in range(M)]
        iters = max(iters, 900)
    else:
        x = solve_single(cfg, marches, W0, {"alpha": 0.5, "k": {"inf": 0.14, "cav": 0.44, "arc": 1.0}}, caps, lo, hi)
    for _ in range(iters):
        grad = [{t: 0.0 for t in TYPES} for _ in range(M)]
        for p, W, md, _ in sc:
            d = D(x, W, md)
            a = md["alpha"]
            for i in range(M):
                for t in TYPES:
                    n = max(x[i][t], 1.0)
                    grad[i][t] += p * W[i] * md["k"][t] * a * n ** (a - 1) / d
        s = lp_max(grad, inv_r, cap_r, up, lb_r)
        s = [{t: lo[i][t] + s[i][t] for t in TYPES} for i in range(M)]
        dirn = [{t: s[i][t] - x[i][t] for t in TYPES} for i in range(M)]
        if sum(grad[i][t] * dirn[i][t] for i in range(M) for t in TYPES) < 1e-9:
            break
        a_, b_ = 0.0, 1.0
        f = lambda g_: robust_value([{t: x[i][t] + g_ * dirn[i][t] for t in TYPES} for i in range(M)], sc)
        for _ in range(40):
            m1, m2 = a_ + (b_ - a_) * 0.382, a_ + (b_ - a_) * 0.618
            if f(m1) < f(m2):
                a_ = m1
            else:
                b_ = m2
        g_ = (a_ + b_) / 2
        x = [{t: x[i][t] + g_ * dirn[i][t] for t in TYPES} for i in range(M)]
    return x, sc


# ------------------------------------------------------------------ Rounding, ratios, validation, and reporting
def round_plan(plan, cfg, caps, lo, hi, grain=1, lbs=None):
    """Round down to grain, restore same-type remainders to the most underfilled marches within bounds, then satisfy optional row minimums."""
    out = _round_plan(plan, cfg, caps, lo, hi, grain)
    M = len(out)
    for i in range(M):
        short = int(math.ceil((lbs[i] if lbs else 0) - sum(out[i].values()) - 1e-6))
        for t in TYPES:  # Fill from idle Infantry/Cavalry/Archers first, then transfer from the march furthest above its own lower bound.
            idle = cfg["inventory"][t] - sum(r[t] for r in out)
            room = min(caps[i] - sum(out[i].values()), int(hi[i][t]) - out[i][t])
            add = max(0, min(short, idle, room))
            out[i][t] += add
            short -= add
        for t in TYPES:
            while short > 0:
                room = min(caps[i] - sum(out[i].values()), int(hi[i][t]) - out[i][t])
                donors = [j for j in range(M) if j != i and out[j][t] - lo[j][t] > 0
                          and sum(out[j].values()) - (lbs[j] if lbs else 0) > 0]
                if room <= 0 or not donors:
                    break
                j = max(donors, key=lambda j: sum(out[j].values()) - (lbs[j] if lbs else 0))
                mv = min(short, room, int(out[j][t] - lo[j][t]), int(sum(out[j].values()) - (lbs[j] if lbs else 0)))
                if mv <= 0:
                    break
                out[j][t] -= mv
                out[i][t] += mv
                short -= mv
    return out


def _round_plan(plan, cfg, caps, lo, hi, grain=1):
    inv = cfg["inventory"]
    M = len(plan)
    out = [{t: max(int(math.floor((plan[i][t] + 1e-6) / grain) * grain), int(math.ceil(lo[i][t]))) for t in TYPES} for i in range(M)]
    for t in TYPES:
        spare = inv[t] - sum(r[t] for r in out)
        order = sorted(range(M), key=lambda i: -(plan[i][t] - out[i][t]))
        for step in (grain, 1):
            for i in order:
                if spare <= 0:
                    break
                room = min(caps[i] - sum(out[i].values()), int(hi[i][t]) - out[i][t])
                want = int(math.ceil(plan[i][t] - out[i][t] - 1e-6)) if step == grain else room
                add = min(spare, room, max(want, 0))
                add = (add // step) * step
                if add > 0:
                    out[i][t] += add
                    spare -= add
    return out


def ratio_plan(cfg, marches, caps):
    """Simulate sequential percentage presets, using remaining inventory when a later march would otherwise overdraw it."""
    inv = dict(cfg["inventory"])
    plan, warns = [], []
    for m, c in zip(marches, caps):
        r = m.get("ratio")
        row = {t: 0 for t in TYPES}
        if r and not m.get("off"):
            s = sum(r.get(t, 0) for t in TYPES)
            size = min(c, m.get("size", c))
            for t in TYPES:
                want = int(size * r.get(t, 0) / s)
                take = min(want, inv[t])
                if take < want:
                    warns.append(f"{m['name']} needs {want:,} {TNAME[t]}; only {inv[t]:,} remain at dispatch")
                row[t] = take
                inv[t] -= take
        plan.append(row)
    return plan, warns


def check_plan(plan, cfg, marches, caps):
    msgs = []
    for t in TYPES:
        used = sum(r[t] for r in plan)
        if used > cfg["inventory"][t]:
            msgs.append(f"[Over inventory] {TNAME[t]} total {used:,} > inventory {cfg['inventory'][t]:,}")
    note = str(cfg.get("no_hero_capacity_note", "estimated"))
    estimated = "estimated" in note.lower() or "推算" in note
    for m, r, c in zip(marches, plan, caps):
        tot = sum(r.values())
        no_hero = m.get("heroes", 3) == 0
        want = min(float(m.get("min_total") or 0), c)
        if tot > c:
            msgs.append(f"[{'Insufficient hero-free capacity' if no_hero else 'Over capacity'}] {m['name']} planned {tot:,} > available {c:,}")
        elif no_hero and tot >= 0.99 * c and estimated:
            msgs.append(f"[Hero-free march full] {m['name']} {tot:,} is near estimated capacity {c:,}; if actual capacity is lower, update base_capacity_no_hero and recalculate")
        if 0 < tot < want - 1 and not m.get("off"):
            msgs.append(f"[Below recommendation] {m['name']} {tot:,} < recommended {want:,.0f}")
    if estimated and any(m.get("heroes", 3) == 0 and sum(r.values()) > 0 for m, r in zip(marches, plan)):
        msgs.append(f"[Reminder] Hero-free capacity {cfg['base_capacity_no_hero']:,} is estimated (126,410 - 3*13,470); check it in-game before dispatch")
    return msgs


def print_plan(plan, cfg, marches, caps, title):
    print(f"\n=== {title} ===")
    print(f"{'March':<6}{'Inf':>9}{'Cav':>9}{'Arc':>9}{'Total':>10}{'Limit':>10}   Inf/Cav/Arc share    In-game %(capacity)  Notes")
    for m, r, c in zip(marches, plan, caps):
        tot = sum(r.values())
        rc = raw_capacity(m, cfg)
        pct = "/".join(f"{(r[t] / tot * 100 if tot else 0):.1f}" for t in TYPES)
        pcap = "/".join(f"{(r[t] / rc * 100 if rc else 0):.0f}" for t in TYPES) + f" ÷{rc // 1000}k"
        print(f"{m['name']:<6}{r['inf']:>9,}{r['cav']:>9,}{r['arc']:>9,}{tot:>10,}{c:>10,}   {pct:<19} {pcap:<17} {m.get('note', '')}")
    used = {t: sum(r[t] for r in plan) for t in TYPES}
    idle = {t: cfg["inventory"][t] - used[t] for t in TYPES}
    print(f"Sent: Infantry {used['inf']:,}, Cavalry {used['cav']:,}, Archers {used['arc']:,} = {sum(used.values()):,}; "
          f"Idle: Infantry {idle['inf']:,}, Cavalry {idle['cav']:,}, Archers {idle['arc']:,}")
    for msg in check_plan(plan, cfg, marches, caps):
        print("  ⚠", msg)


def score_table(plan, cfg, marches, caps, lo, hi, ref=None, ref_name="Reference", verbose=True):
    sc = scenario_list(cfg, marches)
    if verbose:
        print("\nScenario scores (plan / scenario optimum; closer to 100% is better):")
    logs = logs_ref = 0.0
    worst = worst_ref = 9.0
    for p, W, md, name in sc:
        best = D(solve_single(cfg, marches, W, md, caps, lo, hi), W, md)
        r = D(plan, W, md) / best
        logs += p * math.log(r)
        worst = min(worst, r)
        line = f"  {name:<24} {r * 100:6.1f}%"
        if ref:
            rr = D(ref, W, md) / best
            logs_ref += p * math.log(rr)
            worst_ref = min(worst_ref, rr)
            line += f"    {ref_name} {rr * 100:6.1f}%"
        if verbose:
            print(line)
    msg = f"Plan: weighted geometric mean {math.exp(logs) * 100:.1f}%, worst case {worst * 100:.1f}%"
    if ref:
        msg += f"; {ref_name}: {math.exp(logs_ref) * 100:.1f}%, worst case {worst_ref * 100:.1f}%; estimated plan gain {(math.exp(logs - logs_ref) - 1) * 100:+.1f}%"
    print("  " + msg)


def idle_test(plan, cfg, marches, step=10000):
    """Estimate robust-score loss when removing step troops from each type's least valuable march."""
    sc = scenario_list(cfg, marches)
    base = robust_value(plan, sc)
    print(f"\nIdle comparison: remove {step:,} troops of each type from the least valuable march:")
    for t in TYPES:
        best = None
        for i in range(len(plan)):
            if plan[i][t] >= step:
                trial = [dict(r) for r in plan]
                trial[i][t] -= step
                v = robust_value(trial, sc)
                if best is None or v > best[0]:
                    best = (v, marches[i]["name"])
        if best:
            print(f"  Idle {step:,} {TNAME[t]} from {best[1]} -> estimated total damage {(math.exp(best[0] - base) - 1) * 100:+.2f}%")
    print("  (Idling troops never increases model damage; closer to zero means lower marginal value.)")


def compare(cfg, marches, caps, plan, ref=None, ref_name="Reference", use_min=True):
    print("\n##### 5/6/7 march comparison (reoptimize each; 7 marches = 100) #####")
    sc7 = scenario_list(cfg, marches)
    res = {}
    for n in (5, 6, 7):
        ms = [dict(m) for m in marches]
        for m in ms[n:]:
            m["off"] = True
        lo, hi = bounds(cfg, ms, caps)
        lbs, _ = total_mins(cfg, ms, caps, use_min)
        x, _ = solve_robust(cfg, ms, caps, lo, hi, iters=300, sc=sc7, lbs=lbs)
        res[n] = robust_value(x, sc7)
    for n in (5, 6, 7):
        print(f"  {n} marches: {math.exp(res[n] - res[7]) * 100:.1f}%")
    print("\n##### Rally-weight sensitivity: X1=X2=multiplier, others=1 (score / scenario optimum) #####")
    lo, hi = bounds(cfg, marches, caps)
    for s in (1.0, 1.2, 1.5, 2.0, 3.0, 4.6):
        W = [s if m["name"] in ("X1", "X2") else 1.0 for m in marches]
        cells = []
        for md in ({"alpha": 0.5, "k": K_DEF}, {"alpha": 1.0, "k": K_DEF}):
            best = D(solve_single(cfg, marches, W, md, caps, lo, hi), W, md)
            c = f"Plan {D(plan, W, md) / best * 100:5.1f}%"
            if ref:
                c += f" {ref_name} {D(ref, W, md) / best * 100:5.1f}%"
            cells.append(c)
        print(f"  Multiplier {s:<4} sqrt: {cells[0]}   linear: {cells[1]}")


def main():
    ap = argparse.ArgumentParser(description="Kingshot bear-hunt troop allocator")
    ap.add_argument("--config", default=os.path.join(HERE, "bear_config.json"))
    ap.add_argument("--mode", choices=["robust", "single", "ratio", "check"], default="robust")
    ap.add_argument("--inf", type=int)
    ap.add_argument("--cav", type=int)
    ap.add_argument("--arc", type=int)
    ap.add_argument("--alpha", type=float)
    ap.add_argument("--cap", action="append", default=[], help="For example X1=82000; repeatable")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="Hide per-scenario scores")
    ap.add_argument("--no-min-total", action="store_true", help="Ignore recommended min_total; retain upper limits")
    args = ap.parse_args()
    cfg = load_config(args.config)
    for t, v in (("inf", args.inf), ("cav", args.cav), ("arc", args.arc)):
        if v is not None:
            cfg["inventory"][t] = v
    if args.alpha is not None:
        cfg["model"]["alpha"] = args.alpha
    for item in args.cap:
        name, val = item.split("=")
        hit = [m for m in cfg["marches"] if m["name"] == name]
        if not hit:
            raise SystemExit(f"Error: march {name} is not in the configuration")
        hit[0]["cap"] = int(val)
    marches = cfg["marches"]
    caps = [march_capacity(m, cfg) for m in marches]
    print(f"Inventory: Infantry {cfg['inventory']['inf']:,}, Cavalry {cfg['inventory']['cav']:,}, Archers {cfg['inventory']['arc']:,} = {sum(cfg['inventory'].values()):,}; "
          f"Each Lv80 hero +{cfg['hero_capacity_lv80']:,}; hero-free capacity {cfg['base_capacity_no_hero']:,} ({cfg.get('no_hero_capacity_note', 'estimated')})")
    lo, hi = bounds(cfg, marches, caps)
    lbs, notes = total_mins(cfg, marches, caps, not args.no_min_total)
    if any(lbs):
        print("Recommended march minimums (scores remain relative to the upper-bound-only optimum to show the recommendation’s cost):")
        print("  " + "，".join(f"{m['name']}≥{lb:,.0f}" for m, lb in zip(marches, lbs) if lb))
        for nt in notes:
            print("  ·", nt)
    ref, ref_name = None, "Reference"
    if cfg.get("reference"):
        ref_name = cfg["reference"].get("name", "Reference")
        ref = [{t: int(cfg["reference"]["plan"].get(m["name"], [0, 0, 0])[i]) for i, t in enumerate(TYPES)} for m in marches]
        for msg in check_plan(ref, cfg, marches, caps):
            if msg.startswith(("[Over inventory]", "[Over capacity]")):
                print(f"  ⚠ Reference {ref_name} is infeasible with current inventory/capacity: {msg}")
    if args.mode == "check":
        fixed = cfg.get("fixed") or {}
        plan = [{t: int(fixed.get(m["name"], [0, 0, 0])[i]) for i, t in enumerate(TYPES)} for m in marches]
        print_plan(plan, cfg, marches, caps, "Check fixed-count plan (fixed)")
        score_table(plan, cfg, marches, caps, lo, hi, ref, ref_name, verbose=not args.quiet)
        return
    if args.mode == "ratio":
        plan, warns = ratio_plan(cfg, marches, caps)
        print_plan(plan, cfg, marches, caps, "Actual percentage-preset dispatch (X0 through X6 in order)")
        for w in warns:
            print("  ⚠", w)
        if not warns:
            print("  Percentage presets do not compete for the current inventory; check again after inventory changes.")
        return
    if args.mode == "single":
        W = [m.get("weight", 1.0) for m in marches]
        x = solve_single(cfg, marches, W, cfg["model"], caps, lo, hi)
        title = f"Single-model optimum (alpha={cfg['model']['alpha']}, configured march weights)"
    else:
        x, _ = solve_robust(cfg, marches, caps, lo, hi, lbs=lbs)
        title = "Robust optimized allocation (fixed-count presets)"
    plan = round_plan(x, cfg, caps, lo, hi, max(1, args.round), lbs if args.mode == "robust" else None)
    print_plan(plan, cfg, marches, caps, title)
    score_table(plan, cfg, marches, caps, lo, hi, ref, ref_name, verbose=not args.quiet)
    idle_test(plan, cfg, marches)
    if args.compare:
        compare(cfg, marches, caps, plan, ref, ref_name, not args.no_min_total)


if __name__ == "__main__":
    main()
