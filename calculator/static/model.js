"use strict";
// Slider damage model: match engine.py gear_piece/contrib/x0_factor formulas and operation order.
// tests/test_engine.py runs this file in Node to enforce consistency; update both implementations together.
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.BearModel = api;
})(typeof self !== "undefined" ? self : this, function () {
  const TYPES = ["inf", "cav", "arc"];

  function gearPiece(g, hg) {
    if (!g || (g.rarity !== "epic" && g.rarity !== "legend")) return 0;
    const k = hg[g.rarity];
    return (k.base + k.per_plus * (g.plus || 0)) * (1 + k.mastery * (g.mastery || 0));
  }

  // eff contains reference-filled stats; null exclusive gear uses the reference troop slot. sim is server model data.
  function contrib(eff, sim) {
    const tb = sim.tables;
    const c = { gear: {}, excl: {}, rally: {}, gems: {}, lord: {} };
    for (const t of TYPES) {
      const slot = sim.slot[t];
      c.gear[t] = slot ? gearPiece(eff.gear[t][0], tb.hero_gear) + gearPiece(eff.gear[t][1], tb.hero_gear) : 0;  // Helmet + boots.
      const n = eff.excl[t];
      const ex = slot ? slot.excl : null;
      if (!slot) { c.excl[t] = 0; c.rally[t] = 0; }
      else if (n === null || n === undefined || !ex) { c.excl[t] = sim.ref.excl[t]; c.rally[t] = sim.ref.rally[t]; }
      else { c.excl[t] = ex.rate * n; c.rally[t] = ex.rally ? tb.rally_lethality[Math.floor((n + 1) / 2)] : 0; }
      let acc = 0;
      for (const lv of eff.gems[t]) acc = acc + tb.gems[lv];
      c.gems[t] = acc;
      c.lord[t] = Number(eff.lord[t]);
    }
    c.set = Number(eff.set);
    c.master = Number(eff.master);
    c.gaze = tb.gaze[eff.gaze];
    c.hunt = tb.hunt[eff.hunt];
    return c;
  }

  function x0Factor(c, other) {
    let rally = 0;
    for (const t of TYPES) rally = rally + c.rally[t];
    const pet = 100 / (100 - c.gaze);
    const F = {}, A = {}, L = {};
    for (const t of TYPES) {
      A[t] = other.attack[t] + c.lord[t] + c.set + c.master;
      L[t] = other.lethality[t] + c.gear[t] + c.excl[t] + c.gems[t];
      F[t] = (1 + A[t] / 100) * (1 + L[t] / 100) * (1 + rally / 100) * pet;
    }
    return { F, A, L, rally };
  }

  // Own-rally S per troop type (reference = 1) and Hunting Instinct multiplier P.
  function stats(eff, sim) {
    const c = contrib(eff, sim);
    const f = x0Factor(c, sim.ref.other);
    const S = {};
    for (const t of TYPES) S[t] = f.F[t] / sim.ref.F[t];
    return { S, P: 1 + c.hunt / 100, A: f.A, L: f.L, rally: f.rally };
  }

  // Per-march/type factors: S for own rallies, 1 for joining rallies.
  function sMatrix(sim, S) {
    return sim.limit.map((_, i) => (i === sim.self && S ? TYPES.map((t) => S[t]) : [1, 1, 1]));
  }

  // Scenario damage D = sum(marches W * sum(types k*S*n^alpha)); plan[i] = [Infantry, Cavalry, Archers].
  function dvals(sim, plan, Sm) {
    const per = sim.models.map(([a, ki, kc, ka]) => plan.map((r, i) => {
      const s = Sm[i];
      return ki * s[0] * Math.pow(Math.max(r[0], 0), a) + kc * s[1] * Math.pow(Math.max(r[1], 0), a) +
        ka * s[2] * Math.pow(Math.max(r[2], 0), a);
    }));
    return sim.scen.map(([, W, j]) => W.reduce((acc, w, i) => acc + w * per[j][i], 0));
  }

  // V8 objective "expected": scenario damage is scaled per damage model (sim.cal) and averaged by probability.
  // The V7.3 objective "robust" averages log(damage) instead. engine.objective selects; keep both in step with it.
  const isExpected = (sim) => sim.objective === "expected";
  const scaleOf = (sim, j) => (sim.cal ? sim.cal[j] : 1);

  // Relative damage: the objective's probability-weighted mean (expected damage, or the robust geometric mean),
  // then the Hunting Instinct change.
  function ratio(sim, d1, d0, p1, p0) {
    if (isExpected(sim)) {
      let a = 0, b = 0;
      sim.scen.forEach(([p, , j], k) => { a += p * scaleOf(sim, j) * d1[k]; b += p * scaleOf(sim, j) * d0[k]; });
      return (b > 0 ? a / b : 0) * (p1 / p0);
    }
    let s = 0;
    sim.scen.forEach(([p], k) => {
      s += p * (Math.log(Math.max(d1[k], 1e-300)) - Math.log(Math.max(d0[k], 1e-300)));
    });
    return Math.exp(s) * (p1 / p0);
  }

  // Per-march damage share, averaged across scenario probabilities.
  function shares(sim, plan, Sm) {
    const per = sim.models.map(([a, ki, kc, ka]) => plan.map((r, i) => {
      const s = Sm[i];
      return ki * s[0] * Math.pow(Math.max(r[0], 0), a) + kc * s[1] * Math.pow(Math.max(r[1], 0), a) +
        ka * s[2] * Math.pow(Math.max(r[2], 0), a);
    }));
    const out = plan.map(() => 0);
    if (isExpected(sim)) {             // Share of expected damage.
      let tot = 0;
      for (const [p, W, j] of sim.scen) {
        const c = p * scaleOf(sim, j);
        W.forEach((w, i) => { const v = c * w * per[j][i]; out[i] += v; tot += v; });
      }
      return tot > 0 ? out.map((v) => v / tot) : out;
    }
    for (const [p, W, j] of sim.scen) {
      const d = W.reduce((acc, w, i) => acc + w * per[j][i], 0);
      if (d > 0) out.forEach((_, i) => { out[i] += p * W[i] * per[j][i] / d; });
    }
    return out;
  }

  // ---------- Browser replanning; the server refines results after slider release
  // Match engine.build_model capacity/Infantry bounds and feasible joining-march recommendations.
  function limits(sim, inv) {
    const M = sim.limit.length;
    const R = sim.rules || { min_inf: 0, want: sim.limit.map(() => 0) };
    const mi = Math.min(R.min_inf, Math.floor(inv.inf / M));
    const lo = sim.limit.map((L) => [mi > 0 ? Math.min(mi, L) : 0, 0, 0]);
    let need = 0;
    R.want.forEach((w, i) => { need += Math.max(w, lo[i][0]); });
    const lbs = need > inv.inf + inv.cav + inv.arc || !R.want.some((w) => w > 0) ? null : R.want.slice();
    return { lo, lbs };
  }

  function objective(sim, Sm) {
    const mods = sim.models.map(([a, ki, kc, ka], j) => ({ a, k: Sm.map((s) => [ki * s[0], kc * s[1], ka * s[2]]), sc: [], c: scaleOf(sim, j) }));
    for (const [p, W, j] of sim.scen) mods[j].sc.push({ p, W });
    return { M: sim.limit.length, L: sim.limit, mods, ev: isExpected(sim) };
  }

  // Objective f = sum(probability*scale*damage) (expected) or sum(probability*log(damage)) (robust);
  // scenario damage D and gradient G[i][t] = df/dtroops.
  function evalPlan(ob, n) {
    const M = ob.M;
    let f = 0;
    const D = [], G = n.map(() => [0, 0, 0]);
    for (const { a, k, sc, c } of ob.mods) {
      const per = new Array(M), q = new Array(M).fill(0);
      for (let i = 0; i < M; i++) {
        const r = n[i], ki = k[i];
        per[i] = ki[0] * Math.pow(Math.max(r[0], 0), a) + ki[1] * Math.pow(Math.max(r[1], 0), a) + ki[2] * Math.pow(Math.max(r[2], 0), a);
      }
      const Dm = new Array(sc.length);
      for (let s = 0; s < sc.length; s++) {
        const { p, W } = sc[s];
        let d = 0;
        for (let i = 0; i < M; i++) d += W[i] * per[i];
        Dm[s] = d;
        if (ob.ev) {
          f += p * c * d;
          for (let i = 0; i < M; i++) q[i] += p * c * W[i];
          continue;
        }
        if (!(d > 0)) { f = -Infinity; continue; }
        f += p * Math.log(d);
        for (let i = 0; i < M; i++) q[i] += p * W[i] / d;
      }
      D.push(Dm);
      for (let i = 0; i < M; i++) {
        for (let t = 0; t < 3; t++) G[i][t] += a * k[i][t] * Math.pow(Math.max(n[i][t], 1), a - 1) * q[i];
      }
    }
    return { f, D, G };
  }

  // Maximize the concave objective along a transfer with safeguarded Newton steps; ents = [march,type,+/-1].
  function lineSearch(ob, n, st, ents, dmax) {
    const at = (x) => {
      let f = 0, f1 = 0, f2 = 0;
      for (let m = 0; m < ob.mods.length; m++) {
        const { a, k, sc, c } = ob.mods[m];
        let i1 = -1, i2 = -1, v1 = 0, v2 = 0, g1 = 0, g2 = 0, h1 = 0, h2 = 0;
        for (const [i, t, sg] of ents) {
          const x0 = Math.max(n[i][t], 0), xv = Math.max(x0 + sg * x, 0), xc = Math.max(xv, 1), kk = k[i][t];
          const dv = kk * (Math.pow(xv, a) - Math.pow(x0, a));
          const p1 = kk * a * sg * Math.pow(xc, a - 1), p2 = kk * a * (a - 1) * Math.pow(xc, a - 2);
          if (i1 < 0 || i1 === i) { i1 = i; v1 += dv; g1 += p1; h1 += p2; } else { i2 = i; v2 += dv; g2 += p1; h2 += p2; }
        }
        const Dm = st.D[m];
        for (let s = 0; s < sc.length; s++) {
          const W = sc[s].W, p = sc[s].p, w1 = i1 >= 0 ? W[i1] : 0, w2 = i2 >= 0 ? W[i2] : 0;
          const d = Dm[s] + w1 * v1 + w2 * v2;
          if (ob.ev) {
            const pc = p * c;
            f += pc * d;
            f1 += pc * (w1 * g1 + w2 * g2);
            f2 += pc * (w1 * h1 + w2 * h2);
            continue;
          }
          if (!(d > 0)) return [-Infinity, -1, 0];
          const r1 = (w1 * g1 + w2 * g2) / d;
          f += p * Math.log(d);
          f1 += p * r1;
          f2 += p * ((w1 * h1 + w2 * h2) / d - r1 * r1);
        }
      }
      return [f, f1, f2];
    };
    const end = at(dmax);
    if (end[1] >= 0) return [dmax, end[0]];            // Improvement continues to the interval endpoint.
    const z = at(0);
    if (z[1] <= 0) return [0, st.f];
    let lo = 0, hi = dmax, x = z[2] < 0 ? -z[1] / z[2] : dmax / 2, fx = st.f;
    if (!(x > 0 && x < dmax)) x = dmax / 2;
    for (let it = 0; it < 40; it++) {
      const [f, g, h] = at(x);
      fx = f;
      if (g > 0) lo = x; else hi = x;
      if (hi - lo < 0.5 || Math.abs(g) < 1e-15) break;
      let nx = h < 0 ? x - g / h : NaN;
      if (!(nx > lo && nx < hi)) nx = (lo + hi) / 2;
      x = nx;
    }
    return [x, fx];
  }

  // Repair the starting plan: trim excess inventory, restore Infantry, respect capacities, and fill feasible minimums using idle troops then surplus marches.
  function repair(L, inv, lo, lbs, start) {
    const M = L.length;
    const n = start.map((r) => [Math.max(r[0], 0), Math.max(r[1], 0), Math.max(r[2], 0)]);
    const idle = [0, 0, 0];
    TYPES.forEach((ty, t) => {
      let used = 0, free = 0;
      for (let i = 0; i < M; i++) { used += n[i][t]; free += Math.max(0, n[i][t] - lo[i][t]); }
      if (used > inv[ty] && free > 0) {
        const f = Math.min(1, (used - inv[ty]) / free);
        for (let i = 0; i < M; i++) n[i][t] -= Math.max(0, n[i][t] - lo[i][t]) * f;
      }
      used = 0;
      for (let i = 0; i < M; i++) used += n[i][t];
      idle[t] = Math.max(0, inv[ty] - used);
    });
    const tot = (i) => n[i][0] + n[i][1] + n[i][2];
    for (let i = 0; i < M; i++) {
      for (let t = 0; t < 3; t++) {
        let need = lo[i][t] - n[i][t];
        if (need <= 0) continue;
        const take = Math.min(need, idle[t]);
        n[i][t] += take; idle[t] -= take; need -= take;
        for (let j = 0; j < M && need > 1e-9; j++) {
          if (j === i) continue;
          const give = Math.min(need, n[j][t] - lo[j][t]);
          if (give > 0) { n[j][t] -= give; n[i][t] += give; need -= give; }
        }
      }
      let over = tot(i) - L[i];
      while (over > 1e-9) {
        let b = -1, amt = 0;
        for (let t = 0; t < 3; t++) if (n[i][t] - lo[i][t] > amt) { amt = n[i][t] - lo[i][t]; b = t; }
        if (b < 0) break;
        const d = Math.min(over, amt);
        n[i][b] -= d; idle[b] += d; over -= d;
      }
    }
    if (lbs) {
      for (let i = 0; i < M; i++) {
        let need = Math.min(lbs[i], L[i]) - tot(i);
        while (need > 1e-9) {
          let b = -1, amt = 0;
          for (let t = 0; t < 3; t++) if (idle[t] > amt) { amt = idle[t]; b = t; }
          if (b < 0) break;
          const d = Math.min(need, amt);
          n[i][b] += d; idle[b] -= d; need -= d;
        }
        for (let j = 0; j < M && need > 1e-9; j++) {
          if (j === i) continue;
          let spare = tot(j) - (lbs[j] || 0);
          for (let t = 0; t < 3 && need > 1e-9 && spare > 1e-9; t++) {
            const d = Math.min(need, spare, n[j][t] - lo[j][t]);
            if (d > 0) { n[j][t] -= d; n[i][t] += d; need -= d; spare -= d; }
          }
        }
      }
    }
    // Seed empty marches with idle troops so damage is positive and gradients are defined.
    if (n.every((r, i) => tot(i) <= 0) && idle.some((v) => v > 0)) {
      for (let i = 0; i < M; i++) {
        for (let t = 0; t < 3; t++) { const d = Math.min(idle[t], L[i] - tot(i)); if (d > 0) { n[i][t] += d; idle[t] -= d; } }
      }
    }
    return { n, idle };
  }

  // ---------- V8 exact planner: a port of allocator.expected_terms / solve_expected (keep operation order identical).
  // Expected damage is separable per march and type, so the optimum on the grain grid is a convex-cost circulation
  // (source -> type -> march -> sink -> source) solved by Delta-scaling with positive-cycle cancellation.
  function expectedTerms(sim, Sm) {
    const M = sim.limit.length;
    const acc = sim.limit.map(() => [new Map(), new Map(), new Map()]);
    for (const [p, W, j] of sim.scen) {
      const md = sim.models[j], a = md[0], c = scaleOf(sim, j);
      for (let i = 0; i < M; i++) {
        for (let t = 0; t < 3; t++) {
          const v = p * c * W[i] * md[1 + t] * Sm[i][t];
          if (v > 0) acc[i][t].set(a, (acc[i][t].get(a) || 0) + v);
        }
      }
    }
    return acc.map((row) => row.map((m) => [...m.entries()].sort((x, y) => x[0] - y[0])));
  }

  function solveExpected(inv, caps, lo, hi, terms, grain, lbs, sink) {
    const M = caps.length, g = Math.max(Math.trunc(grain) || 1, 1);
    const sum = (r) => r[0] + r[1] + r[2];
    const base = lo.map((r) => r.map((v) => Math.ceil(v - 1e-9)));
    const top = hi.map((r) => r.map((v) => Math.floor(v + 1e-9)));
    const U = [0, 1, 2].map((t) => Math.floor(Math.max(0, Math.trunc(inv[TYPES[t]]) - base.reduce((a, r) => a + r[t], 0)) / g));
    const C = caps.map((c, i) => Math.floor(Math.max(0, Math.trunc(c) - sum(base[i])) / g));
    const K = base.map((r, i) => r.map((b, t) => Math.floor(Math.max(0, top[i][t] - b) / g)));
    const LB = caps.map((_, i) => {
      if (!lbs) return 0;
      const need = Math.ceil(lbs[i] - 1e-9) - sum(base[i]);
      return Math.min(C[i], Math.max(0, Math.ceil(need / g)));
    });
    const cache = new Map();
    const F = (i, t, k) => {
      const key = (i * 3 + t) * 1e9 + k;
      let v = cache.get(key);
      if (v === undefined) {
        const x = base[i][t] + k * g;
        v = 0;
        if (x > 0) for (const [a, c] of terms[i][t]) v += c * Math.pow(x, a);
        cache.set(key, v);
      }
      return v;
    };
    let gmax = 0;
    for (let i = 0; i < M; i++) for (let t = 0; t < 3; t++) if (K[i][t] > 0) gmax = Math.max(gmax, F(i, t, 1) - F(i, t, 0));
    const S_ = 0, T_ = 4 + M, V = 5 + M;
    const big = LB.some((x) => x > 0) ? 10 * V * gmax + 1 : 0;
    const fs = [0, 0, 0], cell = caps.map(() => [0, 0, 0]), fl = caps.map(() => 0), fr = caps.map(() => 0);
    let ft = 0;
    const total = U[0] + U[1] + U[2];
    const edges = (d) => {
      const E = [];  // [from, to, cost = -gain, kind, i, t, direction]
      for (let t = 0; t < 3; t++) {
        if (U[t] - fs[t] >= d) E.push([S_, 1 + t, 0, 0, 0, t, 1]);
        if (fs[t] >= d) E.push([1 + t, S_, 0, 0, 0, t, -1]);
      }
      for (let i = 0; i < M; i++) {
        for (let t = 0; t < 3; t++) {
          const k = cell[i][t];
          if (k + d <= K[i][t]) E.push([1 + t, 4 + i, F(i, t, k) - F(i, t, k + d), 1, i, t, 1]);
          if (k >= d) E.push([4 + i, 1 + t, F(i, t, k) - F(i, t, k - d), 1, i, t, -1]);
        }
        if (LB[i] - fl[i] >= d) E.push([4 + i, T_, -big * d, 2, i, 0, 1]);
        if (fl[i] >= d) E.push([T_, 4 + i, big * d, 2, i, 0, -1]);
        if (C[i] - LB[i] - fr[i] >= d) E.push([4 + i, T_, 0, 3, i, 0, 1]);
        if (fr[i] >= d) E.push([T_, 4 + i, 0, 3, i, 0, -1]);
      }
      if (total - ft >= d) E.push([T_, S_, 0, 4, 0, 0, 1]);
      if (ft >= d) E.push([S_, T_, 0, 4, 0, 0, -1]);
      return E;
    };
    const positiveCycle = (E, eps) => {
      const dist = new Array(V).fill(0), pred = new Array(V).fill(-1);
      let x = -1;
      for (let pass = 0; pass < V; pass++) {
        x = -1;
        for (let ei = 0; ei < E.length; ei++) {
          const e = E[ei], nd = dist[e[0]] + e[2];
          if (nd < dist[e[1]] - eps) { dist[e[1]] = nd; pred[e[1]] = ei; x = e[1]; }
        }
        if (x < 0) return null;
      }
      for (let k = 0; k < V; k++) x = E[pred[x]][0];
      const cyc = [];
      let v = x, closed = false;
      for (let k = 0; k <= V; k++) {
        const ei = pred[v];
        cyc.push(ei);
        v = E[ei][0];
        if (v === x) { closed = true; break; }
      }
      if (!closed) return null;
      let cost = 0;
      for (const ei of cyc) cost += E[ei][2];
      return cost < -eps ? cyc.map((ei) => E[ei]) : null;
    };
    let d = 1;
    const span = Math.max(...U, ...C, 1);
    while (d * 2 <= span) d *= 2;
    for (let steps = 0; ;) {
      const eps = 1e-10 * (gmax + big) * d;
      for (;;) {
        const cyc = positiveCycle(edges(d), eps);
        if (!cyc) break;
        for (const [, , , kind, i, t, sg] of cyc) {
          if (kind === 0) fs[t] += sg * d;
          else if (kind === 1) cell[i][t] += sg * d;
          else if (kind === 2) fl[i] += sg * d;
          else if (kind === 3) fr[i] += sg * d;
          else ft += sg * d;
        }
        if (++steps > 200000) throw new Error("solveExpected did not converge");
      }
      if (d === 1) break;
      d = Math.floor(d / 2);
    }
    const plan = base.map((r, i) => r.map((b, t) => b + g * cell[i][t]));
    const marginal = (i, t) => {
      const x = Math.max(plan[i][t], 1);
      let v = 0;
      for (const [a, c] of terms[i][t]) v += c * a * Math.pow(x, a - 1);
      return v;
    };
    const put = (i, t, n) => {
      const add = Math.min(n, Math.max(0, Math.min(Math.trunc(caps[i]) - sum(plan[i]), top[i][t] - plan[i][t])));
      plan[i][t] += add;
      return n - add;
    };
    const left = [0, 1, 2].map((t) => Math.trunc(inv[TYPES[t]]) - plan.reduce((a, r) => a + r[t], 0));
    const hasSink = sink !== null && sink !== undefined && sink >= 0 && sink < M;
    if (hasSink) {
      for (let t = 0; t < 3; t++) left[t] = put(sink, t, Math.max(left[t], 0));
      // A full own rally swaps leftover troops in for a type it values less (only on a marginal gain), like the server.
      for (let t = 0; t < 3; t++) {
        const order = [0, 1, 2].filter((u) => u !== t).sort((a, b) => marginal(sink, a) - marginal(sink, b));
        for (const u of order) {
          if (left[t] <= 0 || marginal(sink, t) <= marginal(sink, u)) break;
          const n = Math.min(left[t], plan[sink][u] - base[sink][u], top[sink][t] - plan[sink][t]);
          if (n > 0) {
            plan[sink][u] -= n;
            plan[sink][t] += n;
            left[t] -= n;
            left[u] += n;
          }
        }
      }
    }
    const others = [];
    for (let i = 0; i < M; i++) if (!hasSink || i !== sink) others.push(i);
    if (left.some((v) => v > 0)) {
      const rest = left[0] + left[1] + left[2];
      let best = -1, bestV = -Infinity;
      for (const i of others) {
        if (sum(plan[i]) + rest > caps[i] || [0, 1, 2].some((t) => plan[i][t] + left[t] > top[i][t])) continue;
        const v = left[0] * marginal(i, 0) + left[1] * marginal(i, 1) + left[2] * marginal(i, 2);
        if (v > bestV) { bestV = v; best = i; }
      }
      if (best >= 0) for (let t = 0; t < 3; t++) left[t] = put(best, t, left[t]);
      for (let t = 0; t < 3; t++) {
        const order = others.slice().sort((a, b) => marginal(b, t) - marginal(a, t));
        for (const i of order) {
          if (left[t] <= 0) break;
          left[t] = put(i, t, left[t]);
        }
      }
    }
    return plan;
  }

  // Expected objective: the same exact planner as the server (allocation on the grain grid, remainders to the own rally).
  function optimizeExact(sim, inv, Sm) {
    const L = sim.limit, M = L.length;
    const { lo, lbs } = limits(sim, inv);
    const R = sim.rules || {};
    const sink = sim.self >= 0 ? sim.self : M - 1;
    const plan = solveExpected(inv, L, lo, L.map((c) => [c, c, c]), expectedTerms(sim, Sm), R.grain || 100, lbs, sink);
    return { plan, f: evalPlan(objective(sim, Sm), plan).f };
  }

  // Repeatedly choose the best same-type transfer or two-type swap; idle troops have zero damage and no capacity limit.
  // Line search selects the step; full marches can replace weaker troops. Return { plan, f }.
  const SCALE = 10000;      // Rank candidate moves by first-order gain over at most 10,000 troops.
  function optimize(sim, inv, Sm, start, maxMoves) {
    if (isExpected(sim)) return optimizeExact(sim, inv, Sm);
    const ob = objective(sim, Sm);
    const { M, L } = ob;
    const { lo, lbs } = limits(sim, inv);
    const { n, idle } = repair(L, inv, lo, lbs, start);
    let st = evalPlan(ob, n);
    const g = (a, t) => (a < M ? st.G[a][t] : 0);
    const avail = (a, t) => (a < M ? n[a][t] - lo[a][t] : idle[t]);
    const top = [null, null, null];
    const offer = (score, dm, e) => {
      for (let k = 0; k < 3; k++) {
        if (!top[k] || score > top[k].s) { top.splice(k, 0, { s: score, dm, e }); top.length = 3; return; }
      }
    };
    for (let it = 0, cap = maxMoves || 300; it < cap && st.f > -Infinity; it++) {
      top.fill(null);
      const tot = n.map((r) => r[0] + r[1] + r[2]);
      for (let a = 0; a <= M; a++) {
        const slackA = a < M ? tot[a] - (lbs ? lbs[a] : 0) : Infinity;
        for (let b = 0; b <= M; b++) {
          if (a === b) continue;
          const roomB = b < M ? L[b] - tot[b] : Infinity;
          for (let t = 0; t < 3; t++) {              // Transfer type t from a to b.
            const r = g(b, t) - g(a, t);
            if (r <= 0) continue;
            const dm = Math.min(avail(a, t), roomB, slackA);
            if (dm >= 1) offer(r * Math.min(dm, SCALE), dm, [[a, t, -1], [b, t, 1]]);
          }
          if (b < a) continue;
          for (let t = 0; t < 3; t++) {              // Swap t from a to b and u from b to a, preserving both march totals.
            for (let u = 0; u < 3; u++) {
              if (t === u) continue;
              const r = g(b, t) - g(a, t) + g(a, u) - g(b, u);
              if (r <= 0) continue;
              const dm = Math.min(avail(a, t), avail(b, u));
              if (dm >= 1) offer(r * Math.min(dm, SCALE), dm, [[a, t, -1], [b, t, 1], [b, u, -1], [a, u, 1]]);
            }
          }
        }
      }
      let best = null;
      for (const c of top) {
        if (!c) continue;
        const [x, f] = lineSearch(ob, n, st, c.e.filter(([i]) => i < M), c.dm);
        if (!best || f > best.f) best = { x, f, e: c.e };
      }
      if (!best || !(best.f > st.f + 1e-10)) break;
      for (const [i, t, sg] of best.e) { if (i < M) n[i][t] += sg * best.x; else idle[t] += sg * best.x; }
      st = evalPlan(ob, n);
    }
    return { plan: n, f: st.f };
  }

  // Anchor to the latest server plan: server damage * (browser replanned damage / browser optimum at the anchor).
  // This matches the server at the anchor and reflects later inventory/stat changes. ctx = { sim, plan, inv, S0, P0 }.
  let anchorSeq = 0;
  function anchor(s0, d0, ctx) {
    const val = ratio(s0, dvals(ctx.sim, ctx.plan, ctx.S0), d0, ctx.P0, s0.P);
    const sol = optimize(ctx.sim, ctx.inv, ctx.S0, ctx.plan);
    return { id: ++anchorSeq, ctx, val, f0: sol.f, sol: sol.plan };
  }

  const sameInv = (a, b) => a.inf === b.inf && a.cav === b.cav && a.arc === b.arc;
  const sameS = (a, b) => a.length === b.length && a.every((r, i) => r.every((v, t) => Math.abs(v - b[i][t]) <= 1e-12 * Math.max(1, Math.abs(v))));

  // Damage (recommendation = 1) and allocation for given inventory/stats; warm starts from a neighboring optimum.
  function estimate(A, inv, Sm, P, warm) {
    const c = A.ctx;
    if (sameInv(inv, c.inv) && sameS(Sm, c.S0)) return { r: A.val * P / c.P0, plan: c.plan, exact: true };
    const sol = optimize(c.sim, inv, Sm, warm || A.sol);
    const gain = isExpected(c.sim) ? (A.f0 > 0 ? sol.f / A.f0 : 0) : Math.exp(sol.f - A.f0);
    const r = sol.f > -Infinity ? A.val * gain * P / c.P0 : 0;
    return { r, plan: sol.plan, exact: false };
  }

  // A training comparison uses the full configured minimums even when the dispatch planner
  // can offer a fallback allocation. Every feasible point then uses the same solver bounds.
  function curveRequirements(sim) {
    const rules = sim.rules || {};
    const infantry = rules.min_inf || 0;
    const floors = sim.limit.map((_, i) => {
      const joining = i === sim.self ? 0 : (rules.join_min ?? rules.want?.[i] ?? 0);
      return Math.max(infantry, joining);
    });
    return {
      inf: infantry * floors.length,
      total: Math.max(1, floors.reduce((sum, floor) => sum + floor, 0)),
      capacityOK: floors.every((floor, i) => floor <= sim.limit[i]),
    };
  }

  // First eligible integer on one axis, holding the other two troop counts fixed.
  function curveMinimum(req, inv, type) {
    if (!req.capacityOK || (type !== "inf" && inv.inf < req.inf)) return Infinity;
    const others = TYPES.reduce((sum, ty) => sum + (ty === type ? 0 : inv[ty]), 0);
    return Math.max(type === "inf" ? req.inf : 0, req.total - others);
  }

  // Vary one troop type at increasing xs; replan each point, with the recommendation indexed to 100.
  // Begin nearest the current troop count and solve outward using neighboring allocations as warm starts.
  function curve(A, inv, Sm, P, type, xs, warm) {
    const out = new Array(xs.length);
    if (!xs.length) return out;
    const minimum = curveMinimum(curveRequirements(A.ctx.sim), inv, type);
    let k0 = 0;
    for (let k = 1; k < xs.length; k++) if (Math.abs(xs[k] - inv[type]) < Math.abs(xs[k0] - inv[type])) k0 = k;
    const run = (k, w) => {
      if (xs[k] < minimum) { out[k] = null; return w; }
      const e = estimate(A, Object.assign({}, inv, { [type]: xs[k] }), Sm, P, w);
      out[k] = 100 * e.r;
      return e.plan;
    };
    const mid = run(k0, warm);
    for (let k = k0 + 1, w = mid; k < xs.length; k++) w = run(k, w);
    for (let k = k0 - 1, w = mid; k >= 0; k--) w = run(k, w);
    return out;
  }

  return { TYPES, gearPiece, contrib, x0Factor, stats, sMatrix, dvals, ratio, shares, limits, expectedTerms, solveExpected, optimize, anchor, estimate, curveRequirements, curveMinimum, curve };
});
