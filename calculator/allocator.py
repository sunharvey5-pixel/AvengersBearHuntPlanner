"""Troop-allocation primitives shared by the planner and regression tests.

Derived from the V7.3 model. The production engine supplies inventory, march
constraints, and rally groups; this module holds the damage scenarios and solvers.
V8 (default) maximizes expected damage exactly on a 100-troop grid (solve_expected);
the V7.3 robust objective (solve_robust) remains available and covered by tests.
Damage values are model estimates rather than an official game formula.
"""
import math

TYPES = ("inf", "cav", "arc")
TNAME = {"inf": "Infantry", "cav": "Cavalry", "arc": "Archers"}
# Community base attack values; Archers include the modeled bear bonus.
K_DEF = {"inf": 0.227, "cav": 0.682, "arc": 1.0}
K_ARC = {"inf": 0.05, "cav": 0.2, "arc": 1.0}
BASE_SCENARIO_PROBABILITY = 0.4
# Damage-model probabilities, re-weighted 2026-12-11 (administrator-approved) from the 2026-12-10 BT2 battle reports:
# 14 rallies under four leaders received different presets from the same member. After removing each rally's overall
# level with the other members' damage (two-way fixed effects), the member's residual SD was 3.1% for sqrt default k,
# 4.9% for linear default k, 6.3% for sqrt Archer-dominant, and 14.1% for linear Archer-dominant.
# V8 weights used from 2026-11-30 to 2026-12-10, in the same order: 0.35, 0.30, 0.20, 0.15.
MODEL_PROBS_2026_11 = (0.35, 0.30, 0.20, 0.15)
DEFAULT_DAMAGE_MODELS = [
    {"name": "sqrt default k", "prob": 0.80, "alpha": 0.5, "k": dict(K_DEF)},
    {"name": "sqrt Archer-dominant", "prob": 0.05, "alpha": 0.5, "k": dict(K_ARC)},
    {"name": "linear default k", "prob": 0.15, "alpha": 1.0, "k": dict(K_DEF)},
    {"name": "linear Archer-dominant", "prob": 0.0, "alpha": 1.0, "k": dict(K_ARC)},
]


def damage_models(probs):
    """The four damage models with other probabilities (same order as DEFAULT_DAMAGE_MODELS)."""
    return [dict(md, k=dict(md["k"]), prob=p) for md, p in zip(DEFAULT_DAMAGE_MODELS, probs)]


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


# ------------------------------------------------------------------ V8: maximum expected damage
# Each damage model is scaled to predict the same damage (1.0) for the frozen V7.3 reference plan at the V7.3
# baseline rally weights, so expected damage compares the models in common units (calibrated where the battle
# reports were taken). Expected damage is linear in the rally weights and separable per march and troop type.
CALIBRATION_WEIGHTS = (1.4, 4.6, 1.6, 1.15, 1.15, 1.0, 1.0)
CALIBRATION_PLAN = ((18778, 44600, 30410), (5000, 10300, 84700), (11600, 46600, 41800), (39500, 33200, 17300),
                    (39300, 33411, 17300), (50200, 24100, 11700), (50300, 24000, 11700))


def model_scale(alpha, k):
    """1 / damage of the V7.3 reference plan under one damage model; k = (kInf, kCav, kArc)."""
    d = sum(w * sum(kk * (x ** alpha) for kk, x in zip(k, row)) for w, row in zip(CALIBRATION_WEIGHTS, CALIBRATION_PLAN))
    return 1.0 / d


def expected_terms(models, scen, S):
    """Separable expected damage E(plan) = sum over marches i, types t, and terms (alpha, c) of c * plan[i][t] ** alpha.

    models: (alpha, kInf, kCav, kArc) keys; scen: (probability, rally weights, model index); S: per-march type factors."""
    M = len(S)
    scale = [model_scale(key[0], key[1:]) for key in models]
    acc = [{t: {} for t in TYPES} for _ in range(M)]
    for p, W, j in scen:
        a = models[j][0]
        for i in range(M):
            for jt, t in enumerate(TYPES):
                v = p * scale[j] * W[i] * models[j][1 + jt] * S[i][t]
                if v > 0:
                    acc[i][t][a] = acc[i][t].get(a, 0.0) + v
    return [{t: sorted(acc[i][t].items()) for t in TYPES} for i in range(M)]


def expected_value(plan, terms):
    return sum(c * (max(plan[i][t], 0.0) ** a) for i in range(len(plan)) for t in TYPES for a, c in terms[i][t])


def solve_expected(inv, caps, lo, hi, terms, grain=100, lbs=None, sink=None, max_steps=200000):
    """Exact maximum of the separable concave expected damage over plan[i][t] = lo[i][t] + grain * k.

    Constraints: per-type inventory, per-march capacity, cell bounds lo/hi, and optional march minimums lbs, which
    are rewarded first like lp_max. The problem is a convex-cost circulation (source -> type -> march -> sink -> source);
    Delta-scaling cancels positive-gain cycles, and a flow without one at unit steps is optimal on the grid.
    Troops left below one grain go to the sink march first (the own rally), so joining marches stay in whole grains."""
    M = len(caps)
    g = max(int(grain), 1)
    base = [{t: int(math.ceil(lo[i][t] - 1e-9)) for t in TYPES} for i in range(M)]
    top = [{t: int(math.floor(hi[i][t] + 1e-9)) for t in TYPES} for i in range(M)]
    U = [max(0, int(inv[t]) - sum(base[i][t] for i in range(M))) // g for t in TYPES]
    C = [max(0, int(caps[i]) - sum(base[i].values())) // g for i in range(M)]
    K = [[max(0, top[i][t] - base[i][t]) // g for t in TYPES] for i in range(M)]
    LB = [0] * M
    if lbs:
        for i in range(M):
            need = int(math.ceil(lbs[i] - 1e-9)) - sum(base[i].values())
            LB[i] = min(C[i], max(0, -(-need // g)))
    cache = {}

    def F(i, j, k):
        key = (i, j, k)
        v = cache.get(key)
        if v is None:
            x = base[i][TYPES[j]] + k * g
            v = cache[key] = sum(c * (x ** a) for a, c in terms[i][TYPES[j]]) if x > 0 else 0.0
        return v

    gmax = max([F(i, j, 1) - F(i, j, 0) for i in range(M) for j in range(3) if K[i][j] > 0] + [0.0])
    S_, T_ = 0, 4 + M
    V = 5 + M
    big = 10.0 * V * gmax + 1.0 if any(LB) else 0.0
    fs, cell, fl, fr, ft = [0] * 3, [[0] * 3 for _ in range(M)], [0] * M, [0] * M, [0]
    total = sum(U)

    def edges(d):
        E = []  # (from, to, cost = -gain, kind, index, direction)
        for j in range(3):
            if U[j] - fs[j] >= d:
                E.append((S_, 1 + j, 0.0, 0, j, 1))
            if fs[j] >= d:
                E.append((1 + j, S_, 0.0, 0, j, -1))
        for i in range(M):
            for j in range(3):
                k = cell[i][j]
                if k + d <= K[i][j]:
                    E.append((1 + j, 4 + i, F(i, j, k) - F(i, j, k + d), 1, (i, j), 1))
                if k >= d:
                    E.append((4 + i, 1 + j, F(i, j, k) - F(i, j, k - d), 1, (i, j), -1))
            if LB[i] - fl[i] >= d:
                E.append((4 + i, T_, -big * d, 2, i, 1))
            if fl[i] >= d:
                E.append((T_, 4 + i, big * d, 2, i, -1))
            if C[i] - LB[i] - fr[i] >= d:
                E.append((4 + i, T_, 0.0, 3, i, 1))
            if fr[i] >= d:
                E.append((T_, 4 + i, 0.0, 3, i, -1))
        if total - ft[0] >= d:
            E.append((T_, S_, 0.0, 4, 0, 1))
        if ft[0] >= d:
            E.append((S_, T_, 0.0, 4, 0, -1))
        return E

    def positive_cycle(E, eps):
        dist, pred, x = [0.0] * V, [-1] * V, -1
        for _ in range(V):
            x = -1
            for ei, e in enumerate(E):
                nd = dist[e[0]] + e[2]
                if nd < dist[e[1]] - eps:
                    dist[e[1]], pred[e[1]], x = nd, ei, e[1]
            if x < 0:
                return None
        for _ in range(V):  # Step back into the cycle.
            x = E[pred[x]][0]
        cyc, v = [], x
        for _ in range(V + 1):
            ei = pred[v]
            cyc.append(ei)
            v = E[ei][0]
            if v == x:
                break
        else:
            return None  # Defensive: a malformed predecessor chain is treated as no cycle.
        return [E[ei] for ei in cyc] if sum(E[ei][2] for ei in cyc) < -eps else None

    d = 1
    while d * 2 <= max(U + C + [1]):
        d *= 2
    steps = 0
    while True:
        eps = 1e-10 * (gmax + big) * d
        while True:
            cyc = positive_cycle(edges(d), eps)
            if cyc is None:
                break
            for _, _, _, kind, idx, sg in cyc:
                if kind == 0:
                    fs[idx] += sg * d
                elif kind == 1:
                    cell[idx[0]][idx[1]] += sg * d
                elif kind == 2:
                    fl[idx] += sg * d
                elif kind == 3:
                    fr[idx] += sg * d
                else:
                    ft[0] += sg * d
            steps += 1
            if steps > max_steps:
                raise RuntimeError("solve_expected did not converge")
        if d == 1:
            break
        d //= 2

    plan = [{t: base[i][t] + g * cell[i][j] for j, t in enumerate(TYPES)} for i in range(M)]

    def marginal(i, t):
        x = max(plan[i][t], 1)
        return sum(c * a * x ** (a - 1) for a, c in terms[i][t])

    def put(i, t, n):
        add = min(n, max(0, min(int(caps[i]) - sum(plan[i].values()), top[i][t] - plan[i][t])))
        plan[i][t] += add
        return n - add

    # Remainders below one grain go to the own rally first. If it is full, one march with room for all of them
    # (best marginal value) takes the rest, so at most one joining march shows uneven numbers.
    left = {t: int(inv[t]) - sum(plan[i][t] for i in range(M)) for t in TYPES}
    if sink is not None and 0 <= sink < M:
        for t in TYPES:
            left[t] = put(sink, t, max(left[t], 0))
        # A full own rally swaps leftover troops in for a type it values less (only on a marginal gain), so joining
        # marches keep whole grains while every march is at capacity (e.g. the 79,000 joining cap).
        for t in TYPES:
            for u in sorted((u for u in TYPES if u != t), key=lambda u: marginal(sink, u)):
                if left[t] <= 0 or marginal(sink, t) <= marginal(sink, u):
                    break
                n = min(left[t], plan[sink][u] - base[sink][u], top[sink][t] - plan[sink][t])
                if n > 0:
                    plan[sink][u] -= n
                    plan[sink][t] += n
                    left[t] -= n
                    left[u] += n
    if any(v > 0 for v in left.values()):
        fits = [i for i in range(M) if i != sink and sum(plan[i].values()) + sum(left.values()) <= caps[i]
                and all(plan[i][t] + left[t] <= top[i][t] for t in TYPES)]
        if fits:
            i = max(fits, key=lambda i: sum(left[t] * marginal(i, t) for t in TYPES))
            for t in TYPES:
                left[t] = put(i, t, left[t])
        for t in TYPES:
            for i in sorted((i for i in range(M) if i != sink), key=lambda i: -marginal(i, t)):
                if left[t] <= 0:
                    break
                left[t] = put(i, t, left[t])
    return plan
