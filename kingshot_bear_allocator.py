#!/usr/bin/env python3
"""
Kingshot 打熊七队分兵模型 V7.3（纯 Python 3，无第三方依赖）

联盟规则（2026-11-28 官员确认）：自开的 X0 不限，可满编；参加别人集结的 X1–X6 每队 ≤ 100,000，推荐 90K–100K。
配置里 cap=100000 是硬上限；min_total=90000 是推荐下限，按"能做到就做到"处理：
无英雄队容量 86,000（2026-11-28 实测），达不到 90K 时自动改为"顶满容量"。

在本文件所在文件夹里运行：
  python3 kingshot_bear_allocator.py                          稳健优化（默认），读取同目录 bear_config.json
  python3 kingshot_bear_allocator.py --inf 225000 --cav 227000 --arc 226000   临时改库存（每天练兵后用）
  python3 kingshot_bear_allocator.py --no-min-total                           不管 90K 推荐，只守 100K 上限（看推荐的代价）
  python3 kingshot_bear_allocator.py --cap X1=82000 --cap X2=82000            某车头另有更低的单人上限时
  python3 kingshot_bear_allocator.py --round 100                              取整到百位，方便手输
  python3 kingshot_bear_allocator.py --compare                                5/6/7 队对比 + 强车头倍率敏感性
  python3 kingshot_bear_allocator.py --mode check                             检查配置里 fixed 的固定数量方案
  python3 kingshot_bear_allocator.py --mode ratio                             模拟“按比例保存”依次出兵会不会抢兵
  python3 kingshot_bear_allocator.py --mode single --alpha 1.0                只按单一模型（如线性）优化

伤害模型（全部是假设，不是官方公式；参数都在 bear_config.json 里）:
  第 m 队整场个人伤害 ∝ W_m × Σ_t k_t × n_{m,t}^alpha
    n_{m,t}: 该队 t 兵种人数；k_t: 兵种系数（弓=1）；alpha=0.5 为社区 √兵力 模型，1.0 为线性
    W_m: 该队整场“集结权重”= 所进集结的强度倍率 × 参加次数（普通车头 = 1）
  稳健模式：对 W（每队 range 的高/低）和 4 种伤害模型做加权，最大化 Σ 概率×log(伤害)，
  即“各种可能情况下的几何平均最好”，避免押错单一模型。输出的是相对指数，只用于比较方案。
"""
import argparse, json, math, os

TYPES = ("inf", "cav", "arc")
TNAME = {"inf": "盾", "cav": "骑", "arc": "弓"}
HERE = os.path.dirname(os.path.abspath(__file__))
K_DEF = {"inf": 0.227, "cav": 0.682, "arc": 1.0}   # 社区基础攻击 243/730/974，弓对熊 +10%
K_ARC = {"inf": 0.05, "cav": 0.2, "arc": 1.0}      # 假设弓兵属性远高于盾骑时

DEFAULT_CONFIG = {
    "inventory": {"inf": 214678, "cav": 216211, "arc": 214910},
    "hero_capacity_lv80": 13470,
    "base_capacity_no_hero": 86000,
    "no_hero_capacity_note": "实测 2026-11-28",
    "title_bonus_capacity": 0,
    "model": {"alpha": 0.5, "k": dict(K_DEF)},
    "scenarios": {
        "base_prob": 0.4,
        "groups": [["X3", "X4"], ["X5", "X6"]],
        "models": [
            {"name": "√ k默认", "prob": 0.35, "alpha": 0.5, "k": dict(K_DEF)},
            {"name": "√ 弓主导", "prob": 0.30, "alpha": 0.5, "k": dict(K_ARC)},
            {"name": "线性 k默认", "prob": 0.20, "alpha": 1.0, "k": dict(K_DEF)},
            {"name": "线性 弓主导", "prob": 0.15, "alpha": 1.0, "k": dict(K_ARC)},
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


# ------------------------------------------------------------------ 基础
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
    """游戏出征界面的容量 = 无英雄基础容量 + 英雄数×单个Lv80英雄容量 + 官职加成。"""
    return cfg["base_capacity_no_hero"] + m.get("heroes", 3) * cfg["hero_capacity_lv80"] + cfg.get("title_bonus_capacity", 0)


def march_capacity(m, cfg):
    """本次可派兵力 = 出征容量，再取集结方单人上限 cap。"""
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
            raise SystemExit(f"错误：各队锁定/最低 {TNAME[t]}兵 合计 {need:,.0f} 超过库存 {inv[t]:,}")
    for m, l, c in zip(marches, lo, caps):
        if sum(l.values()) > c + 1e-6:
            raise SystemExit(f"错误：{m['name']} 锁定/最低兵力 {sum(l.values()):,.0f} 超过可用容量 {c:,}")
    return lo, hi


def total_mins(cfg, marches, caps, use=True):
    """每队总兵下限（联盟推荐 min_total）。容量不够时改为顶满容量，并返回提示。"""
    lbs, notes = [], []
    for m, c in zip(marches, caps):
        want = float(m.get("min_total") or 0) if use and not m.get("off") else 0.0
        if want > c:
            notes.append(f"{m['name']} 可派上限 {c:,} 低于推荐 {want:,.0f}，按顶满 {c:,} 处理")
            want = float(c)
        lbs.append(want)
    if sum(lbs) > sum(cfg["inventory"].values()) + 1e-6:
        raise SystemExit(f"错误：各队推荐下限合计 {sum(lbs):,.0f} 超过总兵力 {sum(cfg['inventory'].values()):,}；"
                         "少开一队，或用 --no-min-total")
    return lbs, notes


def D(plan, W, model):
    a, k = model["alpha"], model["k"]
    return sum(W[i] * sum(k[t] * (max(plan[i][t], 0.0) ** a) for t in TYPES) for i in range(len(plan)))


# ------------------------------------------------------------------ 线性规划子问题（最小费用流）
def lp_max(values, inv, caps, upper, lbs=None):
    """max Σ values[i][t]·s[i][t]，约束：列和≤inv[t]，行和≤caps[i]，0≤s≤upper[i][t]；
    给了 lbs 时另要求行和≥lbs[i]（能满足就满足）：队→汇 的边拆成两段，前 lbs[i] 单位带一个足够大的奖励。"""
    M = len(caps)
    S, Tn = 0, 4 + M
    N = Tn + 1
    g = [[] for _ in range(N)]

    def add(u, v, c, cost):
        g[u].append([v, c, cost, len(g[v])])
        g[v].append([u, 0.0, -cost, len(g[u]) - 1])

    vmax = max([values[i][t] for i in range(M) for t in TYPES] + [0.0])
    big = 100.0 * vmax + 1.0 if lbs and any(x > 0 for x in lbs) else 0.0
    eps = 1e-12 * (big + vmax) + 1e-15  # 相对容差，防止舍入误差被当成负环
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
        if v != S:  # 前驱成环（只可能来自数值误差），视为已最优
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


# ------------------------------------------------------------------ 单一模型求解
def solve_single(cfg, marches, W, model, caps, lo, hi):
    inv = cfg["inventory"]
    M = len(marches)
    if model["alpha"] >= 0.999:  # 线性：最小费用流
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


# ------------------------------------------------------------------ 稳健求解（Frank-Wolfe）
def weight_sets(cfg, marches):
    """基准权重 + 每组队伍的 range 低/高 各一套（一次只动一组）。"""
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
    sets = [("基准", base)]
    for g in groups:
        for side, tag in ((0, "低"), (1, "高")):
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
        # 有总兵下限时，从几个可行顶点的平均出发（都满足下限）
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


# ------------------------------------------------------------------ 取整、比例、检查、输出
def round_plan(plan, cfg, caps, lo, hi, grain=1, lbs=None):
    """向下取整到 grain，再把各兵种余数按“缺得最多”补回（不超容量和上限）；给了 lbs 时再补足每队总兵下限。"""
    out = _round_plan(plan, cfg, caps, lo, hi, grain)
    M = len(out)
    for i in range(M):
        short = int(math.ceil((lbs[i] if lbs else 0) - sum(out[i].values()) - 1e-6))
        for t in TYPES:  # 先用闲置兵补（盾→骑→弓），再从高出自身下限最多的队挪同兵种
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
    """模拟游戏“按比例保存”：按出兵顺序，每队取 比例×兵力，库存不足时只剩多少拿多少。"""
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
                    warns.append(f"{m['name']} {TNAME[t]}兵 需要 {want:,}，轮到它时只剩 {inv[t]:,}")
                row[t] = take
                inv[t] -= take
        plan.append(row)
    return plan, warns


def check_plan(plan, cfg, marches, caps):
    msgs = []
    for t in TYPES:
        used = sum(r[t] for r in plan)
        if used > cfg["inventory"][t]:
            msgs.append(f"[超库存] {TNAME[t]}兵 合计 {used:,} > 库存 {cfg['inventory'][t]:,}")
    estimated = "推算" in str(cfg.get("no_hero_capacity_note", "推算"))
    for m, r, c in zip(marches, plan, caps):
        tot = sum(r.values())
        no_hero = m.get("heroes", 3) == 0
        want = min(float(m.get("min_total") or 0), c)
        if tot > c:
            msgs.append(f"[{'无英雄队容量不足' if no_hero else '超出容量/单人上限'}] {m['name']} 计划 {tot:,} > 可用 {c:,}")
        elif no_hero and tot >= 0.99 * c and estimated:
            msgs.append(f"[无英雄队已顶满] {m['name']} {tot:,} ≈ 推算容量 {c:,}；游戏内实际容量若更低，请改 base_capacity_no_hero 后重算")
        if 0 < tot < want - 1 and not m.get("off"):
            msgs.append(f"[低于联盟推荐] {m['name']} {tot:,} < 推荐 {want:,.0f}")
    if estimated and any(m.get("heroes", 3) == 0 and sum(r.values()) > 0 for m, r in zip(marches, plan)):
        msgs.append(f"[提醒] 无英雄容量 {cfg['base_capacity_no_hero']:,} 是推算值（126,410 − 3×13,470），出兵前在游戏里看一眼")
    return msgs


def print_plan(plan, cfg, marches, caps, title):
    print(f"\n=== {title} ===")
    print(f"{'队':<4}{'盾':>9}{'骑':>9}{'弓':>9}{'合计':>10}{'可派上限':>10}   盾/骑/弓 占本队     游戏显示%(÷出征容量)  备注")
    for m, r, c in zip(marches, plan, caps):
        tot = sum(r.values())
        rc = raw_capacity(m, cfg)
        pct = "/".join(f"{(r[t] / tot * 100 if tot else 0):.1f}" for t in TYPES)
        pcap = "/".join(f"{(r[t] / rc * 100 if rc else 0):.0f}" for t in TYPES) + f" ÷{rc // 1000}k"
        print(f"{m['name']:<4}{r['inf']:>9,}{r['cav']:>9,}{r['arc']:>9,}{tot:>10,}{c:>10,}   {pct:<19} {pcap:<17} {m.get('note', '')}")
    used = {t: sum(r[t] for r in plan) for t in TYPES}
    idle = {t: cfg["inventory"][t] - used[t] for t in TYPES}
    print(f"出兵合计 盾{used['inf']:,} 骑{used['cav']:,} 弓{used['arc']:,} = {sum(used.values()):,}；"
          f"闲置 盾{idle['inf']:,} 骑{idle['cav']:,} 弓{idle['arc']:,}")
    for msg in check_plan(plan, cfg, marches, caps):
        print("  ⚠", msg)


def score_table(plan, cfg, marches, caps, lo, hi, ref=None, ref_name="对照", verbose=True):
    sc = scenario_list(cfg, marches)
    if verbose:
        print("\n各情景得分（= 本方案 ÷ 该情景单独最优；越接近 100% 越好）:")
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
    msg = f"本方案：加权几何平均 {math.exp(logs) * 100:.1f}%，最差 {worst * 100:.1f}%"
    if ref:
        msg += f"；{ref_name}：{math.exp(logs_ref) * 100:.1f}%，最差 {worst_ref * 100:.1f}%；预计本方案多 {(math.exp(logs - logs_ref) - 1) * 100:+.1f}%"
    print("  " + msg)


def idle_test(plan, cfg, marches, step=10000):
    """每种兵少派 step 人（从边际价值最低的队里拿掉）时，稳健得分下降多少。"""
    sc = scenario_list(cfg, marches)
    base = robust_value(plan, sc)
    print(f"\n闲置对比（每种兵少派 {step:,} 人，从最不值钱的位置拿走）:")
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
            print(f"  闲置 {step:,} {TNAME[t]}兵（从 {best[1]} 拿）→ 整场伤害约 {(math.exp(best[0] - base) - 1) * 100:+.2f}%")
    print("  （模型里任何兵闲置都不会增加伤害；越接近 0 说明这种兵越不值钱）")


def compare(cfg, marches, caps, plan, ref=None, ref_name="对照", use_min=True):
    print("\n##### 5/6/7 队比较（各自重新稳健优化，以 7 队为 100）#####")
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
        print(f"  {n} 队：{math.exp(res[n] - res[7]) * 100:.1f}%")
    print("\n##### 强车头倍率敏感性：X1=X2=倍率，其余队=1（得分=÷该情景最优）#####")
    lo, hi = bounds(cfg, marches, caps)
    for s in (1.0, 1.2, 1.5, 2.0, 3.0, 4.6):
        W = [s if m["name"] in ("X1", "X2") else 1.0 for m in marches]
        cells = []
        for md in ({"alpha": 0.5, "k": K_DEF}, {"alpha": 1.0, "k": K_DEF}):
            best = D(solve_single(cfg, marches, W, md, caps, lo, hi), W, md)
            c = f"本方案 {D(plan, W, md) / best * 100:5.1f}%"
            if ref:
                c += f" {ref_name} {D(ref, W, md) / best * 100:5.1f}%"
            cells.append(c)
        print(f"  倍率 {s:<4} √: {cells[0]}   线性: {cells[1]}")


def main():
    ap = argparse.ArgumentParser(description="Kingshot 打熊分兵")
    ap.add_argument("--config", default=os.path.join(HERE, "bear_config.json"))
    ap.add_argument("--mode", choices=["robust", "single", "ratio", "check"], default="robust")
    ap.add_argument("--inf", type=int)
    ap.add_argument("--cav", type=int)
    ap.add_argument("--arc", type=int)
    ap.add_argument("--alpha", type=float)
    ap.add_argument("--cap", action="append", default=[], help="如 X1=82000，可重复")
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--compare", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="不打印逐情景得分")
    ap.add_argument("--no-min-total", action="store_true", help="忽略联盟推荐下限 min_total，只守上限")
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
            raise SystemExit(f"错误：配置里没有队伍 {name}")
        hit[0]["cap"] = int(val)
    marches = cfg["marches"]
    caps = [march_capacity(m, cfg) for m in marches]
    print(f"库存 盾{cfg['inventory']['inf']:,} 骑{cfg['inventory']['cav']:,} 弓{cfg['inventory']['arc']:,} = {sum(cfg['inventory'].values()):,}；"
          f"Lv80英雄每位 +{cfg['hero_capacity_lv80']:,}，无英雄基础容量 {cfg['base_capacity_no_hero']:,}（{cfg.get('no_hero_capacity_note', '推算')}）")
    lo, hi = bounds(cfg, marches, caps)
    lbs, notes = total_mins(cfg, marches, caps, not args.no_min_total)
    if any(lbs):
        print("联盟推荐下限（得分仍以“只守上限”的最优为 100%，所以能看出遵守推荐的代价）:")
        print("  " + "，".join(f"{m['name']}≥{lb:,.0f}" for m, lb in zip(marches, lbs) if lb))
        for nt in notes:
            print("  ·", nt)
    ref, ref_name = None, "对照"
    if cfg.get("reference"):
        ref_name = cfg["reference"].get("name", "对照")
        ref = [{t: int(cfg["reference"]["plan"].get(m["name"], [0, 0, 0])[i]) for i, t in enumerate(TYPES)} for m in marches]
        for msg in check_plan(ref, cfg, marches, caps):
            if msg.startswith("[超"):
                print(f"  ⚠ 对照方案 {ref_name} 在当前库存/容量下不可行：{msg}")
    if args.mode == "check":
        fixed = cfg.get("fixed") or {}
        plan = [{t: int(fixed.get(m["name"], [0, 0, 0])[i]) for i, t in enumerate(TYPES)} for m in marches]
        print_plan(plan, cfg, marches, caps, "检查固定数量方案（fixed）")
        score_table(plan, cfg, marches, caps, lo, hi, ref, ref_name, verbose=not args.quiet)
        return
    if args.mode == "ratio":
        plan, warns = ratio_plan(cfg, marches, caps)
        print_plan(plan, cfg, marches, caps, "按比例保存时的实际出兵（按 X0→X6 顺序依次出）")
        for w in warns:
            print("  ⚠", w)
        if not warns:
            print("  本次库存下按比例出兵不会抢兵；库存变化后要重新检查。")
        return
    if args.mode == "single":
        W = [m.get("weight", 1.0) for m in marches]
        x = solve_single(cfg, marches, W, cfg["model"], caps, lo, hi)
        title = f"单一模型最优（alpha={cfg['model']['alpha']}，权重=各队 weight）"
    else:
        x, _ = solve_robust(cfg, marches, caps, lo, hi, lbs=lbs)
        title = "稳健最优分兵（按数量保存）"
    plan = round_plan(x, cfg, caps, lo, hi, max(1, args.round), lbs if args.mode == "robust" else None)
    print_plan(plan, cfg, marches, caps, title)
    score_table(plan, cfg, marches, caps, lo, hi, ref, ref_name, verbose=not args.quiet)
    idle_test(plan, cfg, marches)
    if args.compare:
        compare(cfg, marches, caps, plan, ref, ref_name, not args.no_min_total)


if __name__ == "__main__":
    main()
