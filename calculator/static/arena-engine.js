"use strict";
// Simplified 5v5 arena battle and lineup search. An estimate for comparing lineups, not the game's published formula.
// A lineup is an array of five fighters in slot order (see ASSUMPTIONS.targets).
// fighter: { id, type, atk, def, hp, skills: [level, ...], gear: level }; a level of 0 leaves the skill out.
(function (root, factory) {
  const api = factory(typeof module === "object" && module.exports ? require("./arena-data.js") : root.ArenaData);
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.ArenaEngine = api;
})(typeof self !== "undefined" ? self : this, function (data) {
  const BEATS = { inf: "cav", cav: "arc", arc: "inf" };
  const ROW = [[0, 1], [0, 1], [2, 3, 4], [2, 3, 4], [2, 3, 4]];
  const EPS = 1e-9;

  function rng(seed) {  // mulberry32: small, fast and repeatable.
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const assume = (over) => Object.assign({}, data.ASSUMPTIONS, over);

  // Resolve skill levels once, so the battle loop reads plain numbers.
  function resolve(effect, lv, n) {
    const out = {};
    for (const k in effect) {
      const v = effect[k];
      if (v && typeof v === "object") out[k] = resolve(v, lv, n);
      else out[k] = typeof v === "string" && k !== "t" && k !== "to" && k !== "stat" && k !== "when" ? lv[v][n - 1] : v;
    }
    return out;
  }
  function compile(f) {
    const def = data.HEROES[f.id];
    const c = { id: f.id, type: f.type, atk: f.atk, def: f.def, hp: f.hp, team: [], stats: [], casts: [], struck: [], every: [], onhit: [], rescue: null };
    const list = def.skills.map((skill, i) => [skill, f.skills[i] || 0, i]);
    if (def.gear) list.push([def.gear, f.gear || 0, 3]);
    const byIndex = {};
    for (const [skill, level, i] of list) {
      if (!level) continue;
      const effects = skill.effects.map((e) => resolve(e, skill.lv, level));
      if (skill.active) {
        if (skill.with !== undefined && byIndex[skill.with]) byIndex[skill.with].effects.push(...effects);
        else if (skill.with === undefined) c.casts.push(byIndex[i] = { cd: skill.cd || 0, index: i, effects });
        continue;
      }
      for (const e of effects) {
        if (e.t === "stat") (e.to === "allies" ? c.team : c.stats).push(e);
        else if (e.t === "rescue") c.rescue = e;
        else c[e.t].push(e);
      }
    }
    return c;
  }

  // One battle. random = null replaces every chance with its average, which makes one run enough for screening.
  function battle(mine, theirs, A, random) {
    const units = [];
    const add = (team, side) => team.forEach((c, slot) => units.push({
      c, side, slot, hp: c.hp, atk: 0, spd: 0, def: 0, dmg: 0, red: 0, crit: 0, heal: 0, luck: 0,
      next: A.attackInterval, cds: c.casts.map((s) => (s.cd || A.cooldown[s.index]) * (s.cd ? 1 : A.cooldownScale) * A.firstCast),
      stun: 0, silence: 0, amp: 0, ampT: 0, slow: 0, slowT: 0, weak: 0, weakT: 0, bAtk: 0, bAtkT: 0, bSpd: 0, bSpdT: 0,
      grow: 0, stacks: c.struck.map(() => ({ n: 0, until: 0 })), hits: 0, rescued: false, inDmg: 0, inHeal: 0, died: -1, control: 0,
    }));
    add(mine, 0); add(theirs, 1);
    const teams = [units.slice(0, 5), units.slice(5)];
    for (const u of units) {
      for (const e of u.c.stats) if (!e.below && !e.when) u[e.stat] += e.v / 100;
      for (const ally of teams[u.side]) for (const e of ally.c.team) u[e.stat] += e.v / 100;
    }
    const K = A.defenseScale * theirs.reduce((s, c) => s + c.def, 0) / 5;
    const later = [], pending = [];
    let now = 0, counterHits = 0, allHits = 0;

    const cond = (u, name) => {  // Conditional bonuses: below a health share, or after the one-time rescue heal.
      let v = 0;
      for (const e of u.c.stats) {
        if (e.stat === name && ((e.below && u.hp * 100 < u.c.hp * e.below) || (e.when && u.rescued))) v += e.v / 100;
      }
      u.c.struck.forEach((e, i) => { if (e.stat === name && u.stacks[i].until > now) v += u.stacks[i].n * e.v / 100; });
      return v;
    };
    const attack = (u) => u.c.atk * Math.max(0, 1 + u.atk + cond(u, "atk") + (u.bAtkT > now ? u.bAtk : 0) - (u.weakT > now ? u.weak : 0));
    const target = (u) => {
      const foes = teams[1 - u.side];
      for (const slot of A.targets[u.slot]) if (foes[slot].hp > 0) return foes[slot];
      return null;
    };
    function foesFor(to, main, side) {
      if (to === "one") return main.hp > 0 ? [main] : [];
      const foes = teams[1 - side];
      if (to === "all") return foes.filter((x) => x.hp > 0);
      return ROW[main.slot].map((s) => foes[s]).filter((x) => x.hp > 0 && (to === "area" || x !== main));
    }
    function hit(u, x, power) {
      const beats = BEATS[u.c.type] === x.c.type;
      let d = power * (1 + u.dmg) * (beats ? 1 + A.counter : 1) * (1 + (x.ampT > now ? x.amp : 0)) * Math.max(0, 1 - x.red);
      if (u.crit) d *= random ? (random() < u.crit ? A.critDamage : 1) : 1 + u.crit * (A.critDamage - 1);
      d *= K / (K + x.c.def * (1 + x.def + cond(x, "def")));
      x.inDmg += d;
      allHits += u.side ? 0 : d;
      counterHits += u.side || !beats ? 0 : d;
      x.c.struck.forEach((e, i) => {
        const s = x.stacks[i];
        const gain = random ? (random() * 100 < e.chance ? 1 : 0) : e.chance / 100;
        if (!gain) return;
        if (s.until <= now) s.n = 0;
        s.n = Math.min(e.max, s.n + gain);
        s.until = now + e.s;
      });
    }
    const roll = (e, u) => {
      if (!e.hi) return 1;
      const hi = e.hi / 100 + u.luck, lo = e.lo / 100;
      return random ? lo + random() * (hi - lo) : (lo + hi) / 2;
    };
    // weight scales averaged alternatives; it is 1 during random battles.
    function apply(u, e, main, weight) {
      if (e.t === "either") {
        if (random) return apply(u, random() * 100 < e.p ? e.a : e.b, main, 1);
        apply(u, e.a, main, weight * e.p / 100);
        return apply(u, e.b, main, weight * (1 - e.p / 100));
      }
      if (e.t === "dmg") {
        const power = attack(u) * e.v / 100 * roll(e, u) * weight;
        const hits = e.hits || 1;
        for (let i = 0; i < hits; i++) {
          const wait = (e.delay || 0) + i * (e.every || 0);
          if (wait) later.push({ at: now + wait, u, main, to: e.to, power });
          else for (const x of foesFor(e.to, main, u.side)) hit(u, x, power);
        }
        return;
      }
      if (e.t === "heal") {
        const amount = attack(u) * e.v / 100 * roll(e, u) * (1 + u.heal) * weight;
        let list;
        if (e.to === "self") list = [u];
        else if (e.to === "foe") list = [main];
        else {
          list = teams[u.side].filter((x) => x.hp > 0);
          if (e.to === "weakest") list = [list.reduce((a, b) => (b.hp / b.c.hp < a.hp / a.c.hp ? b : a))];
        }
        for (const x of list) x.inHeal += amount;
        return;
      }
      if (e.t === "grow") { u.grow += e.v / 100; return; }
      if (e.t === "buff") {
        for (const x of e.to === "self" ? [u] : teams[u.side]) if (x.hp > 0) pending.push([x, e.stat, e.v / 100, e.s]);
        return;
      }
      for (const x of foesFor(e.to, main, u.side)) {
        let share = weight;
        if (e.chance) {
          if (random) { if (random() * 100 >= e.chance) continue; } else share *= e.chance / 100;
        }
        pending.push([x, e.t, (e.v || 0) / 100, e.s * share, u]);
      }
    }
    // Same-kind effects do not add up: the stronger one stays, and equal ones refresh.
    function put(x, k, v, s) {
      const kt = k + "T";
      if (x[kt] <= now || v >= x[k]) { x[k] = v; x[kt] = Math.max(x[kt] > now && x[k] === v ? x[kt] : 0, now + s); }
    }

    const steps = Math.round(A.timeLimit / A.step);
    let alive0 = 5, alive1 = 5;
    for (let n = 1; n <= steps && alive0 && alive1; n++) {
      now = n * A.step;
      for (let i = 0; i < later.length;) {
        const p = later[i];
        if (p.at > now + EPS) { i++; continue; }
        later[i] = later[later.length - 1];
        later.pop();
        for (const x of foesFor(p.to, p.main, p.u.side)) hit(p.u, x, p.power);
      }
      for (const u of units) {
        if (u.hp <= 0 || u.stun > now + EPS) continue;
        for (let i = 0; i < u.cds.length; i++) u.cds[i] -= A.step;
        const spd = 1 + u.spd + u.grow + cond(u, "spd") + (u.bSpdT > now ? u.bSpd : 0) - (u.slowT > now ? u.slow : 0);
        u.next -= A.step * Math.max(0.1, spd);
        const main = target(u);
        if (!main) continue;
        if (u.silence <= now + EPS) {
          for (let i = 0; i < u.cds.length; i++) {
            if (u.cds[i] > EPS) continue;
            const s = u.c.casts[i];
            u.cds[i] += s.cd || A.cooldown[s.index] * A.cooldownScale;
            for (const e of s.effects) apply(u, e, main, 1);
          }
        }
        if (u.next <= EPS) {
          u.next += A.attackInterval;
          u.hits++;
          hit(u, main, attack(u) * A.attackMultiplier);
          for (const e of u.c.onhit) apply(u, e.effect, main, 1);
          for (const e of u.c.every) if (u.hits % e.n === 0) apply(u, e.effect, main, 1);
        }
      }
      // Both sides act on the same state; damage and effects land together, so neither side gains from going first.
      for (const x of units) {
        if (x.hp <= 0) { x.inDmg = x.inHeal = 0; continue; }
        x.hp = Math.min(x.c.hp, x.hp + x.inHeal) - x.inDmg;
        x.inDmg = x.inHeal = 0;
        if (x.hp <= 0) { x.hp = 0; x.died = now; if (x.side) alive1--; else alive0--; continue; }
        if (x.c.rescue && !x.rescued && x.hp * 100 < x.c.hp * x.c.rescue.below) {
          x.rescued = true;
          x.hp = Math.min(x.c.hp, x.hp + x.c.hp * x.c.rescue.v / 100);
        }
      }
      for (const [x, k, v, s, by] of pending) {
        if (x.hp <= 0) continue;
        if (k === "stun") {
          const end = Math.max(x.stun, now + s);
          if (by) by.control += end - Math.max(x.stun, now);
          x.stun = end;
        } else if (k === "silence") x.silence = Math.max(x.silence, now + s);
        else put(x, k === "atk" ? "bAtk" : k === "spd" ? "bSpd" : k === "weaken" ? "weak" : k, v, s);
      }
      pending.length = 0;
    }
    const left = (team) => team.reduce((s, x) => s + x.hp / x.c.hp, 0) / 5;
    const timeout = alive0 > 0 && alive1 > 0;
    const front = teams[0].slice(0, 2).map((x) => (x.died < 0 ? now : x.died));
    return {
      score: timeout ? A.timeoutScore : alive0 ? 1 : alive1 ? 0 : 0.5, timeout, time: now,
      margin: left(teams[0]) - left(teams[1]), front: (front[0] + front[1]) / 2,
      control: teams[0].reduce((s, x) => s + x.control, 0), counter: allHits ? counterHits / allHits : 0,
    };
  }

  function evaluate(mine, theirs, options) {
    const o = Object.assign({ runs: 200, seed: 1, assumptions: null }, options);
    const A = assume(o.assumptions), a = mine.map(compile), b = theirs.map(compile);
    const sum = { win: 0, margin: 0, front: 0, control: 0, counter: 0, time: 0, timeout: 0 };
    for (let i = 0; i < o.runs; i++) {
      const r = battle(a, b, A, rng(o.seed + i * 7919));
      sum.win += r.score;
      for (const k of ["margin", "front", "control", "counter", "time"]) sum[k] += r[k];
      sum.timeout += r.timeout ? 1 : 0;
    }
    for (const k in sum) sum[k] /= o.runs;
    return sum;
  }
  // Win rate when each uncertain assumption changes on its own.
  function sensitivity(mine, theirs, base, options) {
    const rates = data.VARIANTS.map((v) => evaluate(mine, theirs, Object.assign({ runs: 60, seed: 11 }, options, { assumptions: v })).win);
    return { rates, low: Math.min(base, ...rates), high: Math.max(base, ...rates) };
  }

  function* combinations(n, k, start = 0, head = []) {
    if (head.length === k) { yield head; return; }
    for (let i = start; i <= n - (k - head.length); i++) yield* combinations(n, k, i + 1, head.concat(i));
  }
  const ORDERS = (function permute(rest) {
    return rest.length < 2 ? [rest] : rest.flatMap((x, i) => permute(rest.filter((_, j) => j !== i)).map((p) => [x, ...p]));
  })([0, 1, 2, 3, 4]);

  // Search as a generator: it yields { phase, done, total } often enough for a page to stay responsive, and returns the ranking.
  function* search(pool, theirs, options) {
    const o = Object.assign({ keepSets: 40, keepOrders: 20, runs: 200, finalRuns: 400, top: 3, assumptions: null }, options);
    const A = assume(o.assumptions), foe = theirs.map(compile), units = pool.map(compile);
    const key = (x) => x.margin + x.score;
    const quick = (idx) => key(battle(idx.map((i) => units[i]), foe, A, null));
    const tank = units.map((c) => c.hp * c.def);
    const better = (a, b) => b.value - a.value || (a.idx.join() < b.idx.join() ? -1 : 1);

    // 1. Every hero set in one sensible order (sturdiest two in front, hardest hitter in the back middle).
    const sets = [...combinations(units.length, 5)];
    let rows = [];
    const total = sets.length;
    for (let n = 0; n < total; n++) {
      const byTank = sets[n].slice().sort((a, b) => tank[b] - tank[a]);
      const back = byTank.slice(2).sort((a, b) => units[b].atk - units[a].atk);
      const idx = [byTank[1], byTank[0], back[1], back[0], back[2]];
      rows.push({ idx, value: quick(idx) });
      if (n % 25 === 24) yield { phase: 1, done: n + 1, total };
    }
    // The best of these also try other front pairs, so a set is not dropped because of one unlucky order.
    rows.sort(better);
    rows = rows.slice(0, o.keepSets * 10);
    for (let n = 0; n < rows.length; n++) {
      const [a, b, c, d, e] = rows[n].idx;
      for (const idx of [[b, a, c, d, e], [a, c, b, d, e], [c, b, a, d, e], [a, e, c, d, b], [e, b, c, d, a]]) {
        rows[n].value = Math.max(rows[n].value, quick(idx));
      }
      if (n % 10 === 9) yield { phase: 1, done: total, total };
    }
    rows.sort(better);
    // 2. All 120 orders of the sets that remain.
    const kept = rows.slice(0, o.keepSets), orders = [];
    for (let n = 0; n < kept.length; n++) {
      const list = ORDERS.map((p) => { const idx = p.map((i) => kept[n].idx[i]); return { idx, set: n, value: quick(idx) }; });
      orders.push(...list.sort(better).slice(0, 4));
      yield { phase: 2, done: n + 1, total: kept.length };
    }
    // 3. Random battles for the finalists. Each later re-run uses new random numbers, so the winner's luck is not reported.
    const finalists = orders.sort(better).slice(0, o.keepOrders);
    for (let n = 0; n < finalists.length; n++) {
      const f = finalists[n];
      f.lineup = f.idx.map((i) => pool[i]);
      f.result = evaluate(f.lineup, theirs, { runs: o.runs, seed: 1, assumptions: o.assumptions });
      yield { phase: 3, done: n + 1, total: finalists.length };
    }
    const rank = (a, b) => b.result.win - a.result.win || b.result.margin - a.result.margin || better(a, b);
    finalists.sort(rank);
    // Show different hero sets first; fall back to other orders when the pool has no more sets.
    const seen = new Set(), first = [], rest = [];
    for (const f of finalists) (seen.has(f.set) ? rest : first).push(f), seen.add(f.set);
    const best = first.concat(rest).slice(0, o.top);
    for (const f of best) {
      f.result = evaluate(f.lineup, theirs, { runs: o.finalRuns, seed: 500009, assumptions: o.assumptions });
      f.range = sensitivity(f.lineup, theirs, f.result.win);
      yield { phase: 3, done: finalists.length, total: finalists.length };
    }
    best.sort(rank);
    const lead = best[0];
    const unstable = lead.range.high - lead.range.low > 0.3 ||
      best.slice(1).some((f) => f.range.rates.some((r, i) => r > lead.range.rates[i] + 0.05));
    return { best: best.map(({ lineup, result, range }) => ({ lineup, result, range })), unstable, sets: total };
  }
  function recommend(pool, theirs, options) {
    const it = search(pool, theirs, options);
    for (;;) { const r = it.next(); if (r.done) return r.value; }
  }

  // Unknown opponent stats: the hero's reference stats, scaled like the player's five strongest heroes and by lineup power.
  function growth(pool) {
    const rates = pool.map((f) => f.atk && f.def && f.hp ? [f.atk, f.def, f.hp].map((v, i) => v / data.HEROES[f.id].stats[i]) : null)
      .filter(Boolean).sort((a, b) => b[0] * b[1] * b[2] - a[0] * a[1] * a[2]).slice(0, 5);
    return rates.length ? [0, 1, 2].map((i) => rates.reduce((s, r) => s + r[i], 0) / rates.length) : [1, 1, 1];
  }
  function estimateStats(id, pool, myPower, theirPower) {
    const ratio = myPower > 0 && theirPower > 0 ? theirPower / myPower : 1;
    return growth(pool).map((g, i) => Math.round(data.HEROES[id].stats[i] * g * ratio));
  }
  return { battle, compile, evaluate, sensitivity, search, recommend, estimateStats, assume, rng };
});
