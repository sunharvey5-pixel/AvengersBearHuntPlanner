"use strict";
// ArenaAssistant page. Inputs live only in page memory and every calculation runs in the browser.
(function () {
  const T = {
    zh: {
      ar_sub: "针对对手的阵型，估算哪套阵容和站位更好",
      ar_note: "结果来自简化模拟，只是估算，不是游戏官方公式。技能冷却、攻击顺序等还没有在游戏里核对，请结合实战判断。",
      ar_mine: "我的阵容", ar_mine_hint: "按你自己阵容界面的左右来选站位，再照抄英雄面板里的攻击、防御、生命和讨伐技能等级。选到已经上阵的英雄时，两个位置会互换。",
      ar_bench: "其他英雄（选填）", ar_bench_hint: "点选你还拥有的英雄并填好数值，推荐时会考虑换上他们。不选就只调整上面 5 个英雄的站位。",
      ar_count: "已选 {n} 个", ar_atk: "攻击", ar_def: "防御", ar_hp: "生命", ar_skill: "技能 {n}", ar_gear: "专属装备等级",
      ar_locked: "未解锁", ar_bulk: "批量设置技能等级", ar_apply: "补齐未填的等级",
      ar_foe: "对手阵型", ar_foe_hint: "左右以对手自己的阵容界面为准。前排 2 人，后排 3 人。",
      ar_slot0: "前排左", ar_slot1: "前排右", ar_slot2: "后排左", ar_slot3: "后排中", ar_slot4: "后排右",
      ar_pick: "选择英雄", ar_details: "属性和技能（可选）", ar_mypower: "我的阵容战力（可选）", ar_foepower: "对手阵容战力（可选）",
      ar_est_hint: "对手的攻击、防御、生命要么都填，要么都留空。留空时，按你的阵容水平和双方战力之比估算；没填战力就当作双方水平相同。",
      ar_run: "计算推荐阵容", ar_cancel: "取消", ar_progress: "正在计算… {p}%",
      ar_e_mine: "请选满自己的 5 个英雄。", ar_e_stats: "{hero}：请填写有效的攻击、防御和生命。", ar_e_skill: "{hero}：请选择每个技能的等级。",
      ar_e_foe: "请选满对手的 5 个英雄。", ar_e_power: "战力请填写有效数字，双方都填或都留空。",
      ar_e_load: "英雄数据加载失败，请刷新页面再试。",
      ar_plan: "方案 {n}", ar_win: "估算胜率", ar_range: "假设变化时：{a} 至 {b}", ar_steady: "各组假设下都一样",
      ar_unstable: "结果不稳定：换一种假设，胜率或名次就会明显变化。请先小范围试打再决定。",
      ar_low: "所有阵容的估算胜率都很低，建议换一个对手。", ar_stale: "输入已修改，请重新计算。",
      ar_estimated: "对手有 {n} 个英雄的属性是估算的，填上实际数值会更准。",
      ar_front: "前排平均坚持 {n} 秒", ar_control: "控制对手共 {n} 秒", ar_counter: "{n}% 的伤害来自兵种克制",
      ar_try: "换位试算", ar_try_hint: "点两个位置互换，或在下方更换英雄。", ar_tap_hint: "点两个位置可以互换。", ar_restore: "恢复我的阵容",
      ar_keep: "你的阵容就是方案 1，不用换。", ar_same: "这就是方案 1。", ar_close: "和方案 1 差不多，相差不到 5 个百分点。", ar_use: "用这套试算", ar_diff: "与方案 1 相差 {d} 个百分点",
      ar_copy: "复制对局", ar_actual: "实际结果（胜 / 负）：", ar_us: "我方", ar_them: "对手", ar_est_tag: "估算",
      ar_assume: "计算用了哪些假设",
      ar_as1: "兵种克制：盾兵克骑兵、骑兵克弓兵、弓兵克盾兵，伤害 +10%。",
      ar_as2: "每个英雄每秒普攻一次；资料没有写冷却的技能，按 6 到 10 秒算。",
      ar_as3: "开局时前排右受到 3 人攻击，前排左受到 2 人攻击；前排都阵亡后，后排从右到左受到攻击。",
      ar_as4: "超过 90 秒没有分出胜负，算进攻方失败。",
      ar_as5: "技能和基础属性来自玩家网站 kingshotguide.com 和 kingshot.net（2026-12-30），还没有在游戏里核对。只包含第 1 到 3 代英雄。",
      ar_as6: "专属装备 1、3、5、7、9 级提升竞技场用的讨伐技能；2、4、6、8、10 级提升远征技能，不影响竞技场。",
      ar_as7: "每个英雄带 10 个护卫（英雄 70 级起），每个护卫的攻击、防御、生命都是英雄的三分之一，不用另外填写。单体攻击会打到英雄还是护卫，没有找到资料，这里按随机算；范围技能也会打到护卫。",
      ar_as8: "胜率是 {n} 组假设的平均值，这些假设包括技能冷却、防御效果、攻击顺序和护卫怎样承受攻击。区间是其中最低和最高的一组。",
      copied: "已复制", copy_fail: "复制失败，请手动复制。", inf: "盾兵", cav: "骑兵", arc: "弓兵",
    },
    en: {
      ar_sub: "Estimate which heroes and positions work best against an opponent",
      ar_note: "Results come from a simplified simulation. They are estimates, not the game's official formula. Skill cooldowns and attack order haven't been checked in-game yet, so compare with real battles.",
      ar_mine: "My lineup", ar_mine_hint: "Place your five heroes as on your own lineup screen, then copy Attack, Defense, Health and Conquest skill levels from the hero screen. Choosing a hero who already has a place swaps the two positions.",
      ar_bench: "Other heroes (optional)", ar_bench_hint: "Tap other heroes you own and enter their stats, and the recommendation may swap them in. Without them, only the positions of your five heroes change.",
      ar_count: "{n} selected", ar_atk: "Attack", ar_def: "Defense", ar_hp: "Health", ar_skill: "Skill {n}", ar_gear: "Exclusive gear level",
      ar_locked: "Locked", ar_bulk: "Set skill levels together", ar_apply: "Fill missing levels",
      ar_foe: "Opponent lineup", ar_foe_hint: "Left and right are as the opponent sees their own lineup: 2 heroes in front, 3 in back.",
      ar_slot0: "Front left", ar_slot1: "Front right", ar_slot2: "Back left", ar_slot3: "Back middle", ar_slot4: "Back right",
      ar_pick: "Choose a hero", ar_details: "Stats and skills (optional)", ar_mypower: "My lineup's Power (optional)", ar_foepower: "Opponent lineup's Power (optional)",
      ar_est_hint: "Fill in all three opponent stats or leave all three blank. Blank stats are estimated from how developed your lineup is and the ratio of the two Powers. Without Powers, both sides count as equally developed.",
      ar_run: "Find the best lineup", ar_cancel: "Cancel", ar_progress: "Calculating… {p}%",
      ar_e_mine: "Choose all 5 of your own heroes.", ar_e_stats: "{hero}: enter valid Attack, Defense and Health.", ar_e_skill: "{hero}: choose a level for every skill.",
      ar_e_foe: "Choose all 5 opponent heroes.", ar_e_power: "Enter valid numbers for both Powers, or leave both blank.",
      ar_e_load: "Hero data could not be loaded. Refresh the page and try again.",
      ar_plan: "Option {n}", ar_win: "Estimated win rate", ar_range: "Under other assumptions: {a} to {b}", ar_steady: "The same under every set of assumptions",
      ar_unstable: "Unstable result: the win rate or ranking changes noticeably under other assumptions. Try it in a few battles before relying on it.",
      ar_low: "Every lineup has a low estimated win rate. Consider another opponent.", ar_stale: "Inputs changed. Calculate again.",
      ar_estimated: "Stats of {n} opponent heroes are estimated. Real numbers give a better result.",
      ar_front: "Front row lasts {n} s on average", ar_control: "Opponents disabled for {n} s in total", ar_counter: "{n}% of damage has a troop-type advantage",
      ar_try: "Try other positions", ar_try_hint: "Tap two positions to swap them, or change heroes below.", ar_tap_hint: "Tap two positions to swap them.", ar_restore: "Back to my lineup",
      ar_keep: "Your lineup is already option 1. No change needed.", ar_same: "This is option 1.", ar_close: "About the same as option 1: less than 5 percentage points apart.", ar_use: "Try this lineup", ar_diff: "{d} percentage points compared with option 1",
      ar_copy: "Copy battle", ar_actual: "Actual result (win / loss):", ar_us: "Mine", ar_them: "Opponent", ar_est_tag: "estimated",
      ar_assume: "Assumptions used",
      ar_as1: "Troop types: Infantry beats Cavalry, Cavalry beats Archers, Archers beat Infantry, for +10% damage.",
      ar_as2: "Every hero makes one basic attack per second. Skills without a published cooldown use 6 to 10 seconds.",
      ar_as3: "At the start, three enemies attack the front right and two attack the front left. Once the front row falls, the back row is attacked from right to left.",
      ar_as4: "If neither side wins within 90 seconds, the attacker loses.",
      ar_as5: "Skills and base stats come from the fan sites kingshotguide.com and kingshot.net (2026-12-30) and haven't been checked in-game. Only generation 1 to 3 heroes are included.",
      ar_as6: "Exclusive gear levels 1, 3, 5, 7 and 9 raise the Conquest skill used in the arena. Levels 2, 4, 6, 8 and 10 raise the Expedition skill, which has no effect here.",
      ar_as7: "Every hero brings 10 escorts (from hero level 70), each with a third of the hero's Attack, Defense and Health, so there is nothing extra to enter. No source says whether a single-target attack hits the hero or an escort, so it is random here. Area skills hit escorts too.",
      ar_as8: "The win rate is the average over {n} sets of assumptions, such as skill cooldowns, the effect of Defense, attack order and how escorts take hits. The range shows the lowest and highest of them.",
      copied: "Copied", copy_fail: "Couldn't copy. Please copy it manually.", inf: "Infantry", cav: "Cavalry", arc: "Archers",
    },
  };

  const I18N = window.BearI18n, NI = window.BearNumbers, DATA = window.ArenaData, ENGINE = window.ArenaEngine;
  for (const code of Object.keys(I18N.ui)) T[code] = I18N.ui[code];
  T["zh-Hant"] = Object.fromEntries(Object.entries(T.zh).map(([k, v]) => [k, I18N.toHant(v)]));
  let lang = I18N.pageLanguage();
  const menu = document.getElementById("languageSelect");

  const TYPES = ["inf", "cav", "arc"], STATS = ["atk", "def", "hp"], SLOTS = [0, 1, 2, 3, 4];
  const RUNS = 50 * ENGINE.SETS.length;              // Battles behind every win rate shown.
  let heroes = [], byHero = {};
  // Both sides work the same way. ids: heroes in slot order. typed: hero id -> { atk, def, hp, skills, gear } as typed, so the
  // numbers stay with a hero who moves. on: an own hero outside the lineup who may be swapped in.
  const us = { key: "us", ids: ["", "", "", "", ""], typed: {} };
  const them = { key: "foe", ids: ["", "", "", "", ""], typed: {}, open: [] };
  let errors = [], job = null, stale = false;
  let found = null;                                  // { pool, ours, theirs, estimated, best, current, unstable }
  let trial = null;                                  // { ids, result, picked }: the first card, which starts as the own lineup.

  const byId = (id) => document.getElementById("ar-" + id);
  const t = (key, args) => String(T[lang][key] ?? T.en[key]).replace(/\{(\w+)\}/g, (_, k) => args[k]);
  const name = (id) => I18N.heroName(byHero[id], lang);
  const locale = () => (lang === "ar" ? "ar-u-nu-latn" : lang === "zh-Hant" ? "zh-TW" : lang);
  const fmt = (n, digits = 0) => Number(n).toLocaleString(locale(), { maximumFractionDigits: digits });
  const pct = (v) => fmt(v * 100) + "%";
  const ltr = (text) => (lang === "ar" ? "\u2066" + text + "\u2069" : text);
  // The simulation is rough, so it never claims a certain win or loss.
  const rate = (v) => ltr(v >= 0.95 ? pct(0.95) + "+" : v < 0.05 ? "<" + pct(0.05) : pct(v));
  function el(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") e.className = v;
      else if (k === "text") e.textContent = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : String(v));
    }
    e.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== false));
    return e;
  }
  // options: [value, text] pairs, or { group, list } for a titled group of pairs.
  function select(options, value, onchange, attrs) {
    const option = ([v, text]) => el("option", { value: v, text });
    const s = el("select", { ...attrs, onchange: (e) => onchange(e.target.value) },
      options.map((o) => (o.group ? el("optgroup", { label: o.group }, o.list.map(option)) : option(o))));
    s.value = value;
    return s;
  }
  const levels = (blank, max = 5) => (blank ? [["", "—"]] : []).concat([["0", t("ar_locked")]], Array.from({ length: max }, (_, i) => [String(i + 1), "Lv" + (i + 1)]));
  const portrait = (id) => el("img", { src: `/static/heroes/${id}.png`, alt: "", width: 42, height: 53, loading: "lazy" });

  function changed() {
    stopJob();
    if (found && !stale) { stale = true; renderResult(); }
  }

  // ---------- Inputs
  function fields(id, state, blank) {
    const def = DATA.HEROES[id];
    const wrap = (label, control, wide) => el("label", { class: wide && "awide" }, label, control);
    return el("div", { class: "afields" },
      STATS.map((k) => {
        const input = el("input", { inputmode: "numeric", autocomplete: "off", maxlength: 14, oninput: (e) => { state[k] = e.target.value; changed(); } });
        input.value = state[k];
        return wrap(t("ar_" + k), input);
      }),
      def.skills.map((_, i) => wrap(t("ar_skill", { n: i + 1 }), select(levels(blank), state.skills[i], (v) => { state.skills[i] = v; changed(); }))),
      def.gear ? wrap(t("ar_gear"), select(levels(false, 10), state.gear, (v) => { state.gear = v; changed(); }), true) : null);
  }
  const byType = (list) => TYPES.map((ty) => [ty, list.filter((h) => h.type === ty)]).filter(([, group]) => group.length);
  const heroOptions = (list) => byType(list).map(([ty, group]) => ({ group: t(ty), list: group.map((h) => [h.id, name(h.id)]) }));
  function slotBox(side, slot) {
    const id = side.ids[slot], key = `ar-${side.key}${slot}`;
    return el("div", { class: `abox${slot < 2 ? " front" : ""}${id ? " " + byHero[id].type : ""}` },
      el("label", { for: key, text: t("ar_slot" + slot) }),
      el("div", { class: "aface" }, id ? portrait(id) : el("span", { class: "anobody" }),
        select([["", t("ar_pick")], ...heroOptions(heroes)], id, (v) => place(side, slot, v), { id: key })),
      id && (side === us ? fields(id, us.typed[id], true)
        : el("details", { class: "more", open: side.open[slot], ontoggle: (e) => { side.open[slot] = e.target.open; } },
          el("summary", { text: t("ar_details") }), fields(id, side.typed[id], false))));
  }
  function renderSide(side) { byId(side.key).replaceChildren(...SLOTS.map((slot) => slotBox(side, slot))); }
  const filled = (s, id) => STATS.every((k) => s[k].trim()) && DATA.HEROES[id].skills.every((_, i) => s.skills[i]);
  function place(side, slot, id) {
    const from = id ? side.ids.indexOf(id) : -1, gone = side.ids[slot];
    if (from >= 0) side.ids[from] = gone;            // Already placed: the two slots trade places.
    side.ids[slot] = id;
    // An own hero who leaves with everything filled in stays available for the recommendation.
    if (side === us && from < 0 && gone && filled(us.typed[gone], gone)) us.typed[gone].on = true;
    changed();
    renderSide(side);
    if (side === us) renderBench();
    byId(side.key + slot).focus({ preventScroll: true });
  }

  // Own heroes outside the lineup.
  const benched = () => heroes.filter((h) => !us.ids.includes(h.id));
  function card(h) {
    const s = us.typed[h.id];
    const box = el("div", { class: "acard" + (s.on ? " on" : "") });
    box.append(el("button", { type: "button", class: "apick", "aria-pressed": String(s.on), onclick: () => {
      s.on = !s.on;
      changed();
      const next = card(h);
      box.replaceWith(next);
      next.querySelector("button").focus();
      renderCount();
    } }, portrait(h.id), el("span", { text: name(h.id) })));
    if (s.on) box.append(fields(h.id, s, true));
    return box;
  }
  function renderCount() {
    const n = benched().filter((h) => us.typed[h.id].on).length;
    byId("benchCount").textContent = n ? t("ar_count", { n }) : "";
  }
  function renderBench() {
    byId("benchList").replaceChildren(...byType(benched()).map(([ty, group]) => el("div", { class: "hgroup " + ty },
      el("h3", { class: "hgtitle" }, el("span", { class: "tmark " + ty, "aria-hidden": "true" }), t(ty)),
      el("div", { class: "hgrid" }, group.map(card)))));
    renderCount();
  }

  function number(text, max) {
    const d = NI.integer(text);
    const n = d ? Number(d) : NaN;
    return n >= 1 && n <= max ? n : null;
  }
  function fighter(id, state, stats) {
    return { id, type: byHero[id].type, atk: stats[0], def: stats[1], hp: stats[2],
             skills: DATA.HEROES[id].skills.map((_, i) => Number(state.skills[i])), gear: DATA.HEROES[id].gear ? Number(state.gear) : 0 };
  }
  function read() {
    errors = [];
    const numbers = (s) => STATS.map((k) => number(s[k], 1e8));
    if (us.ids.includes("")) errors.push(["ar_e_mine"]);
    const pool = heroes.filter((h) => us.ids.includes(h.id) || us.typed[h.id].on).map(({ id }) => {
      const s = us.typed[id], stats = numbers(s), before = errors.length;
      if (stats.includes(null)) errors.push(["ar_e_stats", id, "ar_us"]);
      if (DATA.HEROES[id].skills.some((_, i) => s.skills[i] === "")) errors.push(["ar_e_skill", id, "ar_us"]);
      if (errors.length > before && !us.ids.includes(id)) byId("bench").open = true;
      return fighter(id, s, stats);
    });
    const powers = ["myPower", "foePower"].map((id) => byId(id).value.trim());
    const [myPower, foePower] = powers.map((v) => number(v, 1e12));
    if (powers.some(Boolean) && (!myPower || !foePower)) errors.push(["ar_e_power"]);
    if (them.ids.includes("")) errors.push(["ar_e_foe"]);
    const estimated = [];
    const typed = them.ids.map((id, slot) => {
      if (!id) return null;
      if (STATS.every((k) => !them.typed[id][k].trim())) { estimated.push(id); return null; }
      const stats = numbers(them.typed[id]);
      if (stats.includes(null)) {
        errors.push(["ar_e_stats", id, "ar_them"]);
        them.open[slot] = true;
        renderSide(them);
      }
      return stats;
    });
    if (errors.length) return null;
    const ours = us.ids.slice(), lineup = ours.map((id) => pool.find((f) => f.id === id));
    const theirs = them.ids.map((id, i) => fighter(id, them.typed[id], typed[i] || ENGINE.estimateStats(id, lineup, myPower, foePower)));
    return { pool, ours, theirs, estimated };
  }
  function renderErrors() {
    byId("errs").hidden = !errors.length;
    byId("errList").replaceChildren(...errors.map(([key, id, side]) => el("li", { text: t(key, { hero: id ? `${t(side)} · ${name(id)}` : "" }) })));
  }

  // ---------- Search in short slices, so the page keeps responding
  function stopJob() {
    if (!job) return;
    clearTimeout(job.timer);
    job = null;
    showProgress(null);
  }
  function showProgress(p) {
    const running = p !== null;
    for (const id of ["bar", "status", "cancel"]) byId(id).hidden = !running;
    byId("go").hidden = running;
    if (!running) return;
    byId("bar").value = p;
    byId("status").textContent = t("ar_progress", { p: fmt(p) });
  }
  function start() {
    stopJob();
    const input = read();
    renderErrors();
    if (!input) { byId("errs").focus(); return; }
    const it = ENGINE.search(input.pool, input.theirs, { lineup: input.ours, finalRuns: RUNS });
    const me = job = { timer: 0 };
    const from = [0, 0, 60, 75], span = [0, 60, 15, 25];
    showProgress(0);
    (function slice() {
      if (job !== me) return;
      const end = performance.now() + 30;
      let r;
      do { r = it.next(); } while (!r.done && performance.now() < end);
      if (!r.done) {
        showProgress(from[r.value.phase] + span[r.value.phase] * r.value.done / r.value.total);
        me.timer = setTimeout(slice, 0);
        return;
      }
      stopJob();
      found = { ...input, ...r.value };
      stale = false;
      setTrial(found.current);
      renderResult();
      byId("result").focus({ preventScroll: true });
      byId("result").scrollIntoView({ block: "start" });
    })();
  }

  // ---------- Results
  const idsOf = (plan) => plan.lineup.map((f) => f.id);
  const matches = (plan) => idsOf(plan).join() === trial.ids.join();
  function setTrial(plan) { trial = { ids: idsOf(plan), result: plan.result, picked: null }; }
  const lineupOf = (ids) => ids.map((id) => found.pool.find((f) => f.id === id));
  function retry() {
    trial.picked = null;
    // Reuse the listed result for a listed lineup; the seed matches the final search runs for every other one.
    const listed = [found.current, ...found.best].find(matches);
    trial.result = listed ? listed.result : ENGINE.evaluate(lineupOf(trial.ids), found.theirs, { runs: RUNS, seed: 500009 });
  }
  function board(ids, onpick) {
    return el("div", { class: "aboard" }, ids.map((id, slot) => el(onpick ? "button" : "div", {
      type: onpick ? "button" : null, class: `aslot s${slot} ${byHero[id].type}`, "data-slot": slot,
      "aria-pressed": onpick ? String(trial.picked === slot) : null, onclick: onpick ? () => onpick(slot) : null,
    }, portrait(id), el("b", { text: name(id) }), el("small", { text: t("ar_slot" + slot) }))));
  }
  const winLine = (r) => el("span", { class: "awin" }, el("small", { text: t("ar_win") + " " }), rate(r.win));
  const rangeLine = (r) => el("p", { class: "help", text: rate(r.low) === rate(r.high) ? t("ar_steady") : t("ar_range", { a: rate(r.low), b: rate(r.high) }) });
  function reasons(r) {
    return el("ul", { class: "areasons" }, [t("ar_front", { n: fmt(r.front, 1) }), t("ar_control", { n: fmt(r.control, 1) }),
      t("ar_counter", { n: fmt(r.counter * 100) })].map((text) => el("li", { text })));
  }
  function copyButton(ids, result) {
    const msg = el("span", { class: "help", role: "status" });
    return [el("button", { type: "button", class: "btn small", text: t("ar_copy"), onclick: async () => {
      const text = battleText(ids, result);
      let ok = true;
      try { await navigator.clipboard.writeText(text); } catch (e) {
        const area = el("textarea", { readonly: true, class: "offscreen" });
        area.value = text;
        document.body.append(area);
        area.select();
        try { ok = document.execCommand("copy"); } catch (e2) { ok = false; }
        area.remove();
      }
      msg.textContent = t(ok ? "copied" : "copy_fail");
    } }), msg];
  }
  function battleText(ids, result) {
    const line = (f, slot, tag) => `${t("ar_slot" + slot)} · ${name(f.id)} · ${t("ar_atk")} ${fmt(f.atk)} · ${t("ar_def")} ${fmt(f.def)} · ${t("ar_hp")} ${fmt(f.hp)}` +
      ` · Lv ${f.skills.join("/")}${DATA.HEROES[f.id].gear ? " +" + f.gear : ""}${tag ? ` (${t("ar_est_tag")})` : ""}`;
    return ["ArenaAssistant", `[${t("ar_us")}]`, ...lineupOf(ids).map((f, i) => line(f, i)), `[${t("ar_them")}]`,
      ...found.theirs.map((f, i) => line(f, i, found.estimated.includes(f.id))), `${t("ar_win")}: ${rate(result.win)}`, t("ar_actual")].join("\n");
  }
  function renderTrial() {
    const pick = (slot) => {
      if (trial.picked === null) trial.picked = slot;
      else {
        const a = trial.picked, same = a === slot;
        [trial.ids[a], trial.ids[slot]] = [trial.ids[slot], trial.ids[a]];
        if (same) trial.picked = null; else retry();
      }
      refreshTrial(`[data-slot="${slot}"]`);
    };
    const replace = (slot, id) => {
      const other = trial.ids.indexOf(id);
      if (other >= 0) trial.ids[other] = trial.ids[slot];  // Already in the lineup: the two trade places.
      trial.ids[slot] = id;
      retry();
      refreshTrial("#ar-swap" + slot);
    };
    const own = matches(found.current), diff = Math.round((trial.result.win - found.best[0].result.win) * 100);
    const signed = (diff > 0 ? "+" : diff < 0 ? "−" : "") + fmt(Math.abs(diff));
    const verdict = matches(found.best[0]) ? t(own ? "ar_keep" : "ar_same") : Math.abs(diff) < 5 ? t("ar_close") : t("ar_diff", { d: ltr(signed) });
    const more = found.pool.length > 5;              // With only five heroes, every change is a swap of two positions.
    return el("article", { class: "aplan", id: "ar-trial", tabindex: -1 },
      el("div", { class: "ahead" }, el("h3", { text: t(own ? "ar_mine" : "ar_try") }), winLine(trial.result)),
      el("p", { class: "averdict", role: "status", text: verdict }), rangeLine(trial.result),
      el("p", { class: "help", text: t(more ? "ar_try_hint" : "ar_tap_hint") }),
      board(trial.ids, pick),
      more && el("div", { class: "aswap" }, SLOTS.map((slot) => el("label", {}, t("ar_slot" + slot),
        select(heroOptions(heroes.filter((h) => found.pool.some((f) => f.id === h.id))), trial.ids[slot], (v) => replace(slot, v), { id: "ar-swap" + slot })))),
      reasons(trial.result),
      el("div", { class: "abtns" },
        !own && el("button", { type: "button", class: "btn small", text: t("ar_restore"), onclick: () => { setTrial(found.current); refreshTrial(); } }),
        copyButton(trial.ids.slice(), trial.result)));
  }
  function refreshTrial(focus) {
    byId("trial").replaceWith(renderTrial());
    (focus ? byId("trial").querySelector(focus) : byId("trial")).focus({ preventScroll: true });
  }
  function renderResult() {
    const box = byId("result");
    box.hidden = !found;
    if (!found) return;
    const warn = (key, args) => el("p", { class: "callout warn", text: t(key, args) });
    box.replaceChildren(...[
      stale && warn("ar_stale"),
      found.best[0].result.win < 0.2 && warn("ar_low"),
      found.unstable && warn("ar_unstable"),
      found.estimated.length > 0 && warn("ar_estimated", { n: found.estimated.length }),
      renderTrial(),
      ...found.best.map((b, i) => el("article", { class: "aplan" + (i ? "" : " first") },
        el("div", { class: "ahead" }, el("h3", { text: t("ar_plan", { n: i + 1 }) }), winLine(b.result)),
        rangeLine(b.result), board(idsOf(b)), reasons(b.result),
        el("div", { class: "abtns" }, el("button", { type: "button", class: "btn small", text: t("ar_use"), onclick: () => {
          setTrial(b);
          refreshTrial();
          byId("trial").scrollIntoView({ block: "center" });
        } }), copyButton(idsOf(b), b.result)))),
    ].filter(Boolean));
  }

  function applyLang() {
    document.documentElement.lang = lang;
    document.documentElement.dir = I18N.rtl(lang) ? "rtl" : "ltr";
    menu.value = lang;
    document.getElementById("homeLink").href = I18N.pageLink("/", lang);
    document.querySelectorAll("[data-ar-i18n]").forEach((n) => { n.textContent = t(n.dataset.arI18n); });
    const bulk = byId("bulk"), level = bulk.value || "5";
    bulk.replaceChildren(...[1, 2, 3, 4, 5].map((n) => el("option", { value: n, text: "Lv" + n })));
    bulk.value = level;
    byId("assumeList").replaceChildren(...[1, 2, 3, 4, 5, 6, 7, 8].map((n) => el("li", { text: t("ar_as" + n, { n: ENGINE.SETS.length }) })));
    if (byId("loadErr").textContent) byId("loadErr").textContent = t("ar_e_load");
    if (!heroes.length) return;
    renderSide(us); renderBench(); renderSide(them); renderErrors(); renderResult();
  }

  menu.addEventListener("change", () => { lang = I18N.normalize(menu.value) || "en"; applyLang(); });
  byId("form").addEventListener("submit", (e) => { e.preventDefault(); if (heroes.length) start(); });
  byId("cancel").addEventListener("click", () => { stopJob(); byId("go").focus(); });
  for (const id of ["myPower", "foePower"]) byId(id).addEventListener("input", changed);
  byId("bulkGo").addEventListener("click", () => {
    for (const h of heroes) {
      const s = us.typed[h.id];
      if (s.on || us.ids.includes(h.id)) s.skills = s.skills.map((v) => v || byId("bulk").value);
    }
    changed();
    renderSide(us); renderBench();
  });
  applyLang();
  fetch("/api/meta").then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); }).then((meta) => {
    heroes = meta.heroes.filter((h) => DATA.HEROES[h.id]);
    byHero = Object.fromEntries(heroes.map((h) => [h.id, h]));
    for (const h of heroes) {
      us.typed[h.id] = { on: false, atk: "", def: "", hp: "", skills: ["", "", ""], gear: "0" };
      them.typed[h.id] = { atk: "", def: "", hp: "", skills: ["5", "5", "5"], gear: "0" };
    }
    applyLang();
  }).catch(() => { byId("loadErr").textContent = t("ar_e_load"); byId("loadErr").hidden = false; });
})();
