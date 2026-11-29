"""Robust troop-allocation primitives shared by the planner and regression tests.

Derived from the V7.3 model. The production engine supplies inventory, march
constraints, and rally groups; this module holds the damage scenarios and solvers.
Damage values are model estimates rather than an official game formula.
"""
import math

TYPES = ("inf", "cav", "arc")
TNAME = {"inf": "Infantry", "cav": "Cavalry", "arc": "Archers"}
# Community base attack values; Archers include the modeled bear bonus.
K_DEF = {"inf": 0.227, "cav": 0.682, "arc": 1.0}
K_ARC = {"inf": 0.05, "cav": 0.2, "arc": 1.0}
BASE_SCENARIO_PROBABILITY = 0.4
DEFAULT_DAMAGE_MODELS = [
    {"name": "sqrt default k", "prob": 0.35, "alpha": 0.5, "k": dict(K_DEF)},
    {"name": "sqrt Archer-dominant", "prob": 0.30, "alpha": 0.5, "k": dict(K_ARC)},
    {"name": "linear default k", "prob": 0.20, "alpha": 1.0, "k": dict(K_DEF)},
    {"name": "linear Archer-dominant", "prob": 0.15, "alpha": 1.0, "k": dict(K_ARC)},
]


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


def D(plan, W, model):
    a, k = model["alpha"], model["k"]
    return sum(W[i] * sum(k[t] * (max(plan[i][t], 0.0) ** a) for t in TYPES) for i in range(len(plan)))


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
