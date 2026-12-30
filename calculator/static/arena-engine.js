"use strict";
// Simplified 5v5 arena battle (heroes with their escorts) and lineup search. An estimate for comparing lineups, not the game's
// published formula.
// A lineup is an array of five fighters in slot order (see ASSUMPTIONS.targets).
// fighter: { id, type, atk, def, hp, skills: [level, ...], gear: exclusive gear level 0-10 }; level 0 leaves a skill out.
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
    const c = { id: f.id, type: f.type, atk: f.atk, def: f.def, hp: f.hp, team: [], stats: [], conds: [], casts: [], struck: [], every: [], onhit: [], rescue: null };
    const list = def.skills.map((skill, i) => [skill, f.skills[i] || 0, i]);
    // Exclusive gear levels 1, 3, 5, 7, 9 raise the Conquest skill used here; 2, 4, 6, 8, 10 raise the Expedition skill.
    if (def.gear) list.push([def.gear, Math.ceil((f.gear || 0) / 2), 3]);
    const byIndex = {};
    for (const [skill, level, i] of list) {
      if (!level) continue;
      const effects = skill.effects.map((e) => resolve(e, skill.lv, level));
      if (skill.active) {
        const cast = byIndex[skill.with];
        for (const e of effects) if (cast && e.t === "mark") Object.assign(e, { t: "dmg", v: cast.effects[0].v * e.v / 100, to: "one" });
        if (cast) cast.effects.push(...effects);
        else if (skill.with === undefined) c.casts.push(byIndex[i] = { cd: skill.cd || 0, index: i, effects });
        continue;
      }
      for (const e of effects) {
        if (e.t === "stat") (e.to === "allies" ? c.team : e.below || e.above || e.when ? c.conds : c.stats).push(e);
        else if (e.t === "rescue") c.rescue = e;
        else c[e.t].push(e);
      }
    }
    return c;
  }

  // One battle. random = null replaces every chance with its average, which makes one run enough for screening.
  // Each slot holds a squad: a hero and a group of escorts. Both attack and take hits, and a squad stands until both are gone.
  function battle(mine, theirs, A, random) {
    const units = [], part = A.escortShare;
    const add = (team, side) => team.forEach((c, slot) => units.push({
      c, side, slot, hp: c.hp, atk: 0, spd: 0, def: 0, dmg: 0, red: 0, crit: 0, heal: 0, luck: 0,
      next: A.attackInterval, cds: c.casts.map((s) => (s.cd || A.cooldown[s.index]) * (s.cd ? 1 : A.cooldownScale) * A.firstCast),
      stun: 0, silence: 0, amp: 0, ampT: 0, slow: 0, slowT: 0, weak: 0, weakT: 0, bAtk: 0, bAtkT: 0, bSpd: 0, bSpdT: 0,
      grow: 0, stacks: c.struck.map(() => ({ n: 0, until: 0, gain: 0 })), hits: 0, rescued: false, inDmg: 0, inHeal: 0, died: -1, control: 0,
      // n counts the escorts left; a fraction stands for wounded ones. lost collects this step's losses.
      esc: { n: A.escorts, lost: 0, next: A.attackInterval, stun: 0, slow: 0, slowT: 0, weak: 0, weakT: 0, bAtk: 0, bAtkT: 0, bSpd: 0, bSpdT: 0 },
    }));
    add(mine, 0); add(theirs, 1);
    const teams = [units.slice(0, 5), units.slice(5)];
    for (const u of units) {
      for (const e of u.c.stats) u[e.stat] += e.v / 100;
      for (const ally of teams[u.side]) for (const e of ally.c.team) u[e.stat] += e.v / 100;
    }
    const K = A.defenseScale * theirs.reduce((s, c) => s + c.def, 0) / 5;
    const later = [], pending = [];
    let now = 0, counterHits = 0, allHits = 0;

    const up = (x) => x.hp > 0 || x.esc.n > 0;
    const cond = (u, name) => {  // Conditional bonuses: above or below a health share, or after the one-time rescue heal.
      let v = 0;
      for (const e of u.c.conds) {
        if (e.stat === name && (e.below ? u.hp * 100 < u.c.hp * e.below : e.above ? u.hp * 100 > u.c.hp * e.above : u.rescued)) v += e.v / 100;
      }
      for (let i = 0; i < u.stacks.length; i++) {
        if (u.c.struck[i].stat === name && u.stacks[i].until > now) v += u.stacks[i].n * u.c.struck[i].v / 100;
      }
      return v;
    };
    // Timed changes work the same way on a hero and on an escort group.
    const force = (x) => (x.bAtkT > now ? x.bAtk : 0) - (x.weakT > now ? x.weak : 0);
    const haste = (x) => (x.bSpdT > now ? x.bSpd : 0) - (x.slowT > now ? x.slow : 0);
    const attack = (u) => u.c.atk * Math.max(0, 1 + u.atk + cond(u, "atk") + force(u));
    const target = (u) => {
      const foes = teams[1 - u.side];
      for (const slot of A.targets[u.slot]) if (up(foes[slot])) return foes[slot];
      return null;
    };
    // How likely a single-target attack on this squad reaches the hero instead of an escort.
    const heroOdds = (x) => {
      if (x.hp <= 0) return 0;
      if (x.esc.n <= 0 || A.singleHit === "hero") return 1;
      return A.singleHit === "escorts" ? Math.max(0, 1 - x.esc.n) : 1 / (1 + x.esc.n);
    };
    // One aim serves a whole cast. hero: it reaches the target squad's hero. near: its area reaches the rest of the row.
    const takeAim = (x) => {
      const p = heroOdds(x);
      return random ? { hero: random() < p ? 1 : 0, near: random() < A.spill ? 1 : 0 } : { hero: p, near: A.spill };
    };
    const onMain = (main, aim) => (main.hp <= 0 ? 0 : main.esc.n <= 0 ? 1 : aim.hero);
    // The squads an enemy effect reaches: [squad, hits on its hero, hits on its escorts].
    function reach(to, main, side, aim) {
      const hero = onMain(main, aim), foes = teams[1 - side];
      if (to === "one") return up(main) ? [[main, hero, 1 - hero]] : [];
      if (to === "all") return foes.filter(up).map((x) => [x, 1, x.esc.n]);
      const list = [];
      for (const slot of ROW[main.slot]) {
        const x = foes[slot];
        if (!up(x)) continue;
        if (x !== main) { if (aim.near) list.push([x, aim.near, aim.near * x.esc.n]); }
        else if (to === "area") list.push([x, 1, x.esc.n]);
        else list.push([x, 1 - hero, Math.max(0, x.esc.n - 1 + hero)]);
      }
      return list;
    }
    function strike(u, x, power, onHero, onEscorts) {
      const beats = BEATS[u.c.type] === x.c.type;
      if (beats) power *= 1 + A.counter;
      let dealt = 0;
      if (onHero > 0 && x.hp > 0) {
        dealt = onHero * power * (1 + (x.ampT > now ? x.amp : 0)) * Math.max(0, 1 - x.red) * K / (K + x.c.def * (1 + x.def + cond(x, "def")));
        x.inDmg += dealt;
        for (let i = 0; i < x.stacks.length; i++) {
          const hits = onHero * x.c.struck[i].chance / 100;
          x.stacks[i].gain += random ? Math.floor(hits + random()) : hits;
        }
      }
      if (onEscorts > 0) {  // One hit removes at most one escort; the rest of a heavy hit is wasted.
        const each = x.c.hp * part, lost = onEscorts * Math.min(1, power * K / (K + x.c.def * part) / each);
        x.esc.lost += lost;
        dealt += lost * each;
      }
      if (!u.side) { allHits += dealt; if (beats) counterHits += dealt; }
    }
    const crit = (u) => (!u.crit ? 1 : random ? (random() < u.crit ? A.critDamage : 1) : 1 + u.crit * (A.critDamage - 1));
    function harm(u, to, main, power, aim) {
      power *= 1 + u.dmg;
      if (to === "one") {
        const hero = onMain(main, aim);
        if (up(main)) strike(u, main, power * crit(u), hero, 1 - hero);
        return;
      }
      for (const [x, onHero, onEscorts] of reach(to, main, u.side, aim)) strike(u, x, power * crit(u), onHero, onEscorts);
    }
    const roll = (e, u) => {
      if (!e.hi) return 1;
      const hi = e.hi / 100 + u.luck, lo = e.lo / 100 + u.luck;
      return random ? lo + random() * (hi - lo) : (lo + hi) / 2;
    };
    // weight scales averaged alternatives; it is 1 during random battles.
    function apply(u, e, main, weight, aim) {
      if (e.t === "either") {
        if (random) return apply(u, random() * 100 < e.p ? e.a : e.b, main, 1, aim);
        apply(u, e.a, main, weight * e.p / 100, aim);
        return apply(u, e.b, main, weight * (1 - e.p / 100), aim);
      }
      if (e.t === "dmg") {
        const power = attack(u) * e.v / 100 * roll(e, u) * weight;
        const hits = e.hits || 1;
        for (let i = 0; i < hits; i++) {
          const wait = (e.delay || 0) + i * (e.every || 0);
          if (wait) later.push({ at: now + wait, u, main, to: e.to, power, aim });
          else harm(u, e.to, main, power, aim);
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
        for (const x of teams[u.side]) for (const y of [x, x.esc]) pending.push([y, e.stat, e.v / 100, e.s]);
        return;
      }
      for (const [x, onHero, onEscorts] of reach(e.to, main, u.side, aim)) {
        let share = weight;
        if (e.chance) {
          if (random) { if (random() * 100 >= e.chance) continue; } else share *= e.chance / 100;
        }
        const v = (e.v || 0) / 100;
        if (onHero > 0) pending.push([x, e.t, v, e.s * share * onHero, u]);
        // A single escort held or weakened hardly matters, so only area effects reach the escort group.
        if (e.to !== "one" && onEscorts > 0) pending.push([x.esc, e.t, v, e.s * share * Math.min(1, onEscorts / x.esc.n)]);
      }
    }
    // Same-kind effects do not add up: the stronger one stays, and equal ones refresh.
    function put(x, k, v, s) {
      const kt = k + "T";
      if (x[kt] <= now || v >= x[k]) { x[k] = v; x[kt] = Math.max(x[kt] > now && x[k] === v ? x[kt] : 0, now + s); }
    }

    const steps = Math.round(A.timeLimit / A.step);
    let mineUp = true, theirsUp = true;
    for (let n = 1; n <= steps && mineUp && theirsUp; n++) {
      now = n * A.step;
      for (let i = 0; i < later.length;) {
        const p = later[i];
        if (p.at > now + EPS) { i++; continue; }
        later[i] = later[later.length - 1];
        later.pop();
        harm(p.u, p.to, p.main, p.power, p.aim);
      }
      for (const u of units) {
        const g = u.esc;
        if (g.n > 0 && g.stun <= now + EPS) {
          g.next -= A.step * Math.max(0.1, 1 + haste(g));
          if (g.next <= EPS) {
            g.next += A.attackInterval;
            const x = target(u), odds = x && heroOdds(x);
            if (x) strike(u, x, u.c.atk * part * Math.max(0, 1 + force(g)), g.n * odds, g.n * (1 - odds));
          }
        }
        if (u.hp <= 0 || u.stun > now + EPS) continue;
        let due = false;
        for (let i = 0; i < u.cds.length; i++) if ((u.cds[i] -= A.step) <= EPS) due = true;
        u.next -= A.step * Math.max(0.1, 1 + u.spd + u.grow + cond(u, "spd") + haste(u));
        const main = due || u.next <= EPS ? target(u) : null;
        if (!main) continue;
        if (u.silence <= now + EPS) {
          for (let i = 0; i < u.cds.length; i++) {
            if (u.cds[i] > EPS) continue;
            const s = u.c.casts[i], aim = takeAim(main);
            u.cds[i] += s.cd || A.cooldown[s.index] * A.cooldownScale;
            for (const e of s.effects) apply(u, e, main, 1, aim);
          }
        }
        if (u.next <= EPS) {
          const aim = takeAim(main);
          u.next += A.attackInterval;
          u.hits++;
          harm(u, "one", main, attack(u) * A.attackMultiplier, aim);
          for (const e of u.c.onhit) apply(u, e.effect, main, 1, aim);
          for (const e of u.c.every) if (u.hits % e.n === 0) apply(u, e.effect, main, 1, aim);
        }
      }
      // Both sides act on the same state; damage and effects land together, so neither side gains from going first.
      mineUp = theirsUp = false;
      for (const x of units) {
        if (x.esc.lost) { x.esc.n -= x.esc.lost; x.esc.lost = 0; if (x.esc.n < 0.05) x.esc.n = 0; }
        if (x.hp > 0) {
          x.hp = Math.min(x.c.hp, x.hp + x.inHeal) - x.inDmg;
          if (x.hp <= 0) { x.hp = 0; x.died = now; }
          else if (x.c.rescue && !x.rescued && x.hp * 100 < x.c.hp * x.c.rescue.below) {
            x.rescued = true;
            x.hp = Math.min(x.c.hp, x.hp + x.c.hp * x.c.rescue.v / 100);
          }
        }
        x.inDmg = x.inHeal = 0;
        for (let i = 0; i < x.stacks.length; i++) {
          const e = x.c.struck[i], s = x.stacks[i];
          if (!s.gain) continue;
          s.n = Math.min(e.max, (s.until > now ? s.n : 0) + s.gain);
          s.until = now + e.s;
          s.gain = 0;
        }
        if (up(x)) { if (x.side) theirsUp = true; else mineUp = true; }
      }
      for (const [x, k, v, s, by] of pending) {
        if (k === "stun") {
          if (by && x.hp <= 0) continue;
          const end = Math.max(x.stun, now + s);
          if (by) by.control += end - Math.max(x.stun, now);
          x.stun = end;
        } else if (k === "silence") x.silence = Math.max(x.silence, now + s);
        else put(x, k === "atk" ? "bAtk" : k === "spd" ? "bSpd" : k === "weaken" ? "weak" : k, v, s);
      }
      pending.length = 0;
    }
    const left = (team) => team.reduce((s, x) => s + (x.hp / x.c.hp + x.esc.n * part) / (1 + A.escorts * part), 0) / 5;
    const timeout = mineUp && theirsUp;
    const front = teams[0].slice(0, 2).map((x) => (x.died < 0 ? now : x.died));
    return {
      score: timeout ? A.timeoutScore : mineUp ? 1 : theirsUp ? 0 : 0.5, timeout, time: now,
      margin: left(teams[0]) - left(teams[1]), front: (front[0] + front[1]) / 2,
      control: teams[0].reduce((s, x) => s + x.control, 0), counter: allHits ? counterHits / allHits : 0,
    };
  }

  // Win rate over random battles. The battles take the sets of assumptions in turn, so the result is their average and no single
  // unverified detail decides it; low and high show how far the sets disagree. assumptions: {...} uses one set with those changes.
  const SETS = [{}, ...data.VARIANTS].map(assume);
  function evaluate(mine, theirs, options) {
    const o = Object.assign({ runs: 25 * SETS.length, seed: 1, assumptions: null }, options);
    const sets = o.assumptions ? [assume(o.assumptions)] : SETS, a = mine.map(compile), b = theirs.map(compile);
    const sum = { win: 0, margin: 0, front: 0, control: 0, counter: 0, time: 0, timeout: 0 };
    const wins = sets.map(() => 0), played = sets.map(() => 0);
    for (let i = 0; i < o.runs; i++) {
      const k = i % sets.length, r = battle(a, b, sets[k], rng(o.seed + i * 7919));
      wins[k] += r.score;
      played[k]++;
      sum.win += r.score;
      for (const name of ["margin", "front", "control", "counter", "time"]) sum[name] += r[name];
      sum.timeout += r.timeout ? 1 : 0;
    }
    for (const name in sum) sum[name] /= o.runs;
    const rates = wins.filter((_, k) => played[k]).map((w, k) => w / played[k]);
    return Object.assign(sum, { rates, low: Math.min(...rates), high: Math.max(...rates) });
  }

  function* combinations(n, k, start = 0, head = []) {
    if (head.length === k) { yield head; return; }
    for (let i = start; i <= n - (k - head.length); i++) yield* combinations(n, k, i + 1, head.concat(i));
  }
  const ORDERS = (function permute(rest) {
    return rest.length < 2 ? [rest] : rest.flatMap((x, i) => permute(rest.filter((_, j) => j !== i)).map((p) => [x, ...p]));
  })([0, 1, 2, 3, 4]);

  // Search as a generator: it yields { phase, done, total } often enough for a page to stay responsive, and returns the ranking.
  // options.lineup: hero ids in slot order that the player uses now. It always reaches the random battles, so option 1 is never
  // worse than it; its own result comes back as current.
  function* search(pool, theirs, options) {
    const o = Object.assign({ keepSets: 40, keepOrders: 60, semis: 12, runs: 10 * SETS.length, finalRuns: 50 * SETS.length, top: 3, lineup: null }, options);
    const foe = theirs.map(compile), units = pool.map(compile);
    const quick = (idx, A = SETS[0]) => { const r = battle(idx.map((i) => units[i]), foe, A, null); return r.margin + r.score; };
    const steady = (idx) => SETS.reduce((sum, A) => sum + quick(idx, A), 0) / SETS.length;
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
    // 2. All 120 orders of the sets that remain; the most promising ones are then compared under every set of assumptions.
    // Few sets leave time for more orders of each: with only five heroes, all 120 orders reach the random battles.
    const kept = rows.slice(0, o.keepSets), orders = [];
    const share = (count, least) => Math.max(least, Math.ceil(count / kept.length));
    const each = share(ORDERS.length, 4);
    for (let n = 0; n < kept.length; n++) {
      const list = ORDERS.map((p) => { const idx = p.map((i) => kept[n].idx[i]); return { idx, value: quick(idx) }; });
      const tried = list.sort(better).slice(0, each * 3).map(({ idx }) => ({ idx, value: steady(idx) }));
      orders.push(...tried.sort(better).slice(0, each));
      yield { phase: 2, done: n + 1, total: kept.length };
    }
    // 3. Random battles: a short round for every finalist, a longer one for the best, then the listed ones once more.
    // Each round uses new random numbers, so the luck of a winner is not reported.
    let list = orders.sort(better).slice(0, share(ORDERS.length, o.keepOrders)), current = null, done = 0;
    if (o.lineup) {
      const idx = o.lineup.map((id) => pool.findIndex((f) => f.id === id));
      current = list.find((f) => f.idx.join() === idx.join());
      if (!current) list.push(current = { idx, value: steady(idx) });
    }
    const rank = (a, b) => b.result.win - a.result.win || b.result.margin - a.result.margin || better(a, b);
    const heroes = (f) => f.idx.slice().sort((a, b) => a - b).join();
    const withOwn = (some) => (current && !some.includes(current) ? some.concat(current) : some);
    const work = list.length * o.runs + (o.semis + 1) * 3 * o.runs + (o.top + 1) * o.finalRuns;
    function* round(entries, runs, seed) {
      for (const f of entries) {
        f.lineup = f.idx.map((i) => pool[i]);
        f.result = evaluate(f.lineup, theirs, { runs, seed });
        done += runs;
        yield { phase: 3, done, total: work };
      }
      entries.sort(rank);
    }
    yield* round(list, o.runs, 1);
    // At most a few orders of one hero set go on, so that different sets are left to choose from.
    const seen = {}, most = share(o.semis, 4);
    list = withOwn(list.filter((f) => (seen[heroes(f)] = (seen[heroes(f)] || 0) + 1) <= most).slice(0, o.semis));
    yield* round(list, 3 * o.runs, 250007);
    // Show different hero sets first; fall back to other orders when the pool has no more sets.
    const first = list.filter((f, i) => list.findIndex((g) => heroes(g) === heroes(f)) === i);
    let best = withOwn(first.concat(list.filter((f) => !first.includes(f))).slice(0, o.top));
    yield* round(best, o.finalRuns, 500009);
    best = best.slice(0, o.top);
    const lead = best[0].result;
    // Unstable: the leader's win rate depends mostly on the assumptions, or another option clearly beats it under a third of them.
    const unstable = lead.high - lead.low > 0.5 ||
      best.slice(1).some((f) => f.result.rates.filter((r, k) => r > lead.rates[k] + 0.1).length * 3 >= lead.rates.length);
    const show = ({ lineup, result }) => ({ lineup, result });
    return { best: best.map(show), current: current && show(current), unstable, sets: total };
  }
  function recommend(pool, theirs, options) {
    const it = search(pool, theirs, options);
    for (;;) { const r = it.next(); if (r.done) return r.value; }
  }

  // Unknown opponent stats: the hero's reference stats, developed like the player's own lineup and scaled by the two lineup powers.
  function estimateStats(id, lineup, myPower, theirPower) {
    const ratio = myPower > 0 && theirPower > 0 ? theirPower / myPower : 1;
    return ["atk", "def", "hp"].map((k, i) => {
      const growth = lineup.reduce((s, f) => s + f[k] / data.HEROES[f.id].stats[i], 0) / lineup.length;
      return Math.round(data.HEROES[id].stats[i] * growth * ratio);
    });
  }
  return { battle, compile, evaluate, SETS, search, recommend, estimateStats, assume, rng };
});
