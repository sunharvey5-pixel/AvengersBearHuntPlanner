"use strict";
// ArenaAssistant, the second tool on the member page (/#arena). Inputs live only in page memory and every
// calculation runs in the browser. app.js owns the header, language menu and /api/meta request.
(function () {
  const T = {
    zh: {
      ar_sub: "针对对手的阵型，估算哪套阵容和站位更好",
      ar_note: "结果来自简化模拟，只是估算，不是游戏官方公式。技能冷却、攻击顺序等还没有在游戏里核对，请结合实战判断。",
      ar_mine: "我的英雄", ar_mine_hint: "点选你拥有的英雄，照抄英雄面板里的攻击、防御、生命和征服技能等级。至少选 5 个。",
      ar_count: "已选 {n} 个", ar_atk: "攻击", ar_def: "防御", ar_hp: "生命", ar_skill: "技能 {n}", ar_gear: "专属装备技能",
      ar_locked: "未解锁", ar_bulk: "批量设置技能等级", ar_apply: "补齐未填的等级",
      ar_foe: "对手阵型", ar_foe_hint: "左右以对手自己的阵容界面为准。前排 2 人，后排 3 人。",
      ar_slot0: "前排左", ar_slot1: "前排右", ar_slot2: "后排左", ar_slot3: "后排中", ar_slot4: "后排右",
      ar_pick: "选择英雄", ar_details: "属性和技能（可选）", ar_mypower: "我的阵容战力（可选）", ar_foepower: "对手阵容战力（可选）",
      ar_est_hint: "对手的攻击、防御、生命要么都填，要么都留空。留空时，按你最强 5 个英雄的水平和双方战力之比估算；没填战力就当作双方水平相同。",
      ar_run: "计算推荐阵容", ar_cancel: "取消", ar_progress: "正在计算… {p}%",
      ar_e_count: "至少选择 5 个你拥有的英雄。", ar_e_stats: "{hero}：请填写有效的攻击、防御和生命。", ar_e_skill: "{hero}：请选择每个技能的等级。",
      ar_e_foe: "请选满对手的 5 个英雄。", ar_e_dup: "对手阵型里有重复的英雄。", ar_e_power: "战力请填写有效数字，双方都填或都留空。",
      ar_e_load: "英雄数据加载失败，请刷新页面再试。",
      ar_plan: "方案 {n}", ar_win: "估算胜率", ar_range: "假设变化时：{a} 至 {b}",
      ar_unstable: "结果不稳定：换一种假设，胜率或名次就会明显变化。请先小范围试打再决定。",
      ar_low: "所有阵容的估算胜率都很低，建议换一个对手。", ar_stale: "输入已修改，请重新计算。",
      ar_estimated: "对手有 {n} 个英雄的属性是估算的，填上实际数值会更准。",
      ar_front: "前排平均坚持 {n} 秒", ar_control: "控制对手共 {n} 秒", ar_counter: "{n}% 的伤害来自兵种克制",
      ar_try: "换位试算", ar_try_hint: "点两个位置互换，或在下方更换英雄。", ar_use: "用这套试算", ar_diff: "与方案 1 相差 {d} 个百分点",
      ar_copy: "复制对局", ar_actual: "实际结果（胜 / 负）：", ar_us: "我方", ar_them: "对手", ar_est_tag: "估算",
      ar_assume: "计算用了哪些假设",
      ar_as1: "兵种克制：盾兵克骑兵、骑兵克弓兵、弓兵克盾兵，伤害 +10%。",
      ar_as2: "每个英雄每秒普攻一次；资料没有写冷却的技能，按 6 到 10 秒算。",
      ar_as3: "开局时前排右受到 3 人攻击，前排左受到 2 人攻击；前排都阵亡后，后排从右到左受到攻击。",
      ar_as4: "超过 90 秒没有分出胜负，算进攻方失败。",
      ar_as5: "技能数值来自玩家网站 kingshotguide.com（2026-12-30），还没有在游戏里核对。只包含第 1 到 3 代英雄。",
      copied: "已复制", copy_fail: "复制失败，请手动复制。", inf: "盾兵", cav: "骑兵", arc: "弓兵",
    },
    en: {
      ar_sub: "Estimate which heroes and positions work best against an opponent",
      ar_note: "Results come from a simplified simulation. They are estimates, not the game's official formula. Skill cooldowns and attack order haven't been checked in-game yet, so compare with real battles.",
      ar_mine: "My heroes", ar_mine_hint: "Tap the heroes you own and copy Attack, Defense, Health and Conquest skill levels from the hero screen. Choose at least 5.",
      ar_count: "{n} selected", ar_atk: "Attack", ar_def: "Defense", ar_hp: "Health", ar_skill: "Skill {n}", ar_gear: "Exclusive gear skill",
      ar_locked: "Locked", ar_bulk: "Set skill levels together", ar_apply: "Fill missing levels",
      ar_foe: "Opponent lineup", ar_foe_hint: "Left and right are as the opponent sees their own lineup: 2 heroes in front, 3 in back.",
      ar_slot0: "Front left", ar_slot1: "Front right", ar_slot2: "Back left", ar_slot3: "Back middle", ar_slot4: "Back right",
      ar_pick: "Choose a hero", ar_details: "Stats and skills (optional)", ar_mypower: "My lineup's Power (optional)", ar_foepower: "Opponent lineup's Power (optional)",
      ar_est_hint: "Fill in all three opponent stats or leave all three blank. Blank stats are estimated from your five strongest heroes and the ratio of the two Powers. Without Powers, both sides count as equally developed.",
      ar_run: "Find the best lineup", ar_cancel: "Cancel", ar_progress: "Calculating… {p}%",
      ar_e_count: "Choose at least 5 heroes you own.", ar_e_stats: "{hero}: enter valid Attack, Defense and Health.", ar_e_skill: "{hero}: choose a level for every skill.",
      ar_e_foe: "Choose all 5 opponent heroes.", ar_e_dup: "The opponent lineup contains the same hero twice.", ar_e_power: "Enter valid numbers for both Powers, or leave both blank.",
      ar_e_load: "Hero data could not be loaded. Refresh the page and try again.",
      ar_plan: "Option {n}", ar_win: "Estimated win rate", ar_range: "Under other assumptions: {a} to {b}",
      ar_unstable: "Unstable result: the win rate or ranking changes noticeably under other assumptions. Try it in a few battles before relying on it.",
      ar_low: "Every lineup has a low estimated win rate. Consider another opponent.", ar_stale: "Inputs changed. Calculate again.",
      ar_estimated: "Stats of {n} opponent heroes are estimated. Real numbers give a better result.",
      ar_front: "Front row lasts {n} s on average", ar_control: "Opponents disabled for {n} s in total", ar_counter: "{n}% of damage has a troop-type advantage",
      ar_try: "Try other positions", ar_try_hint: "Tap two positions to swap them, or change heroes below.", ar_use: "Try this lineup", ar_diff: "{d} percentage points compared with option 1",
      ar_copy: "Copy battle", ar_actual: "Actual result (win / loss):", ar_us: "Mine", ar_them: "Opponent", ar_est_tag: "estimated",
      ar_assume: "Assumptions used",
      ar_as1: "Troop types: Infantry beats Cavalry, Cavalry beats Archers, Archers beat Infantry, for +10% damage.",
      ar_as2: "Every hero makes one basic attack per second. Skills without a published cooldown use 6 to 10 seconds.",
      ar_as3: "At the start, three enemies attack the front right and two attack the front left. Once the front row falls, the back row is attacked from right to left.",
      ar_as4: "If neither side wins within 90 seconds, the attacker loses.",
      ar_as5: "Skill values come from the fan site kingshotguide.com (2026-12-30) and haven't been checked in-game. Only generation 1 to 3 heroes are included.",
      copied: "Copied", copy_fail: "Couldn't copy. Please copy it manually.", inf: "Infantry", cav: "Cavalry", arc: "Archers",
    },
  };

  const I18N = window.BearI18n, NI = window.BearNumbers, DATA = window.ArenaData, ENGINE = window.ArenaEngine;
  for (const code of Object.keys(I18N.ui)) T[code] = I18N.ui[code];
  T["zh-Hant"] = Object.fromEntries(Object.entries(T.zh).map(([k, v]) => [k, I18N.toHant(v)]));
  let lang = "en";                                   // Set by app.js through the tool-lang event.

  const TYPES = ["inf", "cav", "arc"], STATS = ["atk", "def", "hp"], SLOTS = [0, 1, 2, 3, 4];
  const RUNS = 400;
  let heroes = [], byHero = {};
  const mine = {};                                   // id -> { on, atk, def, hp, skills, gear }; text as typed.
  const foe = SLOTS.map(() => ({ id: "", atk: "", def: "", hp: "", skills: ["5", "5", "5"], gear: "0", open: false }));
  let errors = [], job = null, stale = false;
  let found = null;                                  // { pool, theirs, estimated, best, unstable }
  let trial = null;                                  // { ids, result, picked }

  const byId = (id) => document.getElementById("ar-" + id);
  const t = (key, args) => String(T[lang][key] ?? T.en[key]).replace(/\{(\w+)\}/g, (_, k) => args[k]);
  const name = (id) => I18N.heroName(byHero[id], lang);
  const locale = () => (lang === "ar" ? "ar-u-nu-latn" : lang === "zh-Hant" ? "zh-TW" : lang);
  const fmt = (n, digits = 0) => Number(n).toLocaleString(locale(), { maximumFractionDigits: digits });
  const pct = (v) => fmt(v * 100) + "%";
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
  function select(options, value, onchange, attrs) {
    const s = el("select", { ...attrs, onchange: (e) => onchange(e.target.value) }, options.map(([v, text]) => el("option", { value: v, text })));
    s.value = value;
    return s;
  }
  const levels = (blank) => (blank ? [["", "—"]] : []).concat([["0", t("ar_locked")]], [1, 2, 3, 4, 5].map((n) => [String(n), "Lv" + n]));
  const portrait = (id) => el("img", { src: `/static/heroes/${id}.png`, alt: "", width: 42, height: 53, loading: "lazy" });

  function changed() {
    stopJob();
    if (found && !stale) { stale = true; renderResult(); }
  }

  // ---------- Inputs
  function fields(id, state, blank) {
    const def = DATA.HEROES[id];
    const wrap = (label, control) => el("label", {}, label, control);
    return el("div", { class: "afields" },
      STATS.map((k) => {
        const input = el("input", { inputmode: "numeric", autocomplete: "off", maxlength: 14, oninput: (e) => { state[k] = e.target.value; changed(); } });
        input.value = state[k];
        return wrap(t("ar_" + k), input);
      }),
      def.skills.map((_, i) => wrap(t("ar_skill", { n: i + 1 }), select(levels(blank), state.skills[i], (v) => { state.skills[i] = v; changed(); }))),
      def.gear ? wrap(t("ar_gear"), select(levels(false), state.gear, (v) => { state.gear = v; changed(); })) : null);
  }
  function card(h) {
    const s = mine[h.id];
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
  function renderCount() { byId("mineCount").textContent = t("ar_count", { n: heroes.filter((h) => mine[h.id].on).length }); }
  function renderMine() {
    byId("mine").replaceChildren(...TYPES.map((ty) => el("div", { class: "hgroup " + ty },
      el("h3", { class: "hgtitle" }, el("span", { class: "tmark " + ty, "aria-hidden": "true" }), t(ty)),
      el("div", { class: "hgrid" }, heroes.filter((h) => h.type === ty).map(card)))));
    renderCount();
  }
  const heroOptions = (list) => list.map((id) => [id, name(id)]);
  function foeBox(slot) {
    const s = foe[slot], id = "ar-foe" + slot;
    const box = el("div", { class: "afoe" + (slot < 2 ? " front" : "") }, el("label", { for: id, text: t("ar_slot" + slot) }));
    box.append(select([["", t("ar_pick")], ...heroOptions(heroes.map((h) => h.id))], s.id, (v) => {
      Object.assign(s, { id: v, atk: "", def: "", hp: "", gear: "0" });  // Stats typed for another hero no longer apply.
      changed();
      const next = foeBox(slot);
      box.replaceWith(next);
      next.querySelector("select").focus();
    }, { id }));
    if (s.id) box.append(el("details", { class: "more", open: s.open, ontoggle: (e) => { s.open = e.target.open; } },
      el("summary", { text: t("ar_details") }), fields(s.id, s, false)));
    return box;
  }
  function renderFoe() { byId("foe").replaceChildren(...SLOTS.map(foeBox)); }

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
    const pool = [];
    const chosen = heroes.filter((h) => mine[h.id].on);
    if (chosen.length < 5) errors.push(["ar_e_count"]);
    for (const { id } of chosen) {
      const s = mine[id], stats = STATS.map((k) => number(s[k], 1e8));
      if (stats.includes(null)) errors.push(["ar_e_stats", id]);
      if (DATA.HEROES[id].skills.some((_, i) => s.skills[i] === "")) errors.push(["ar_e_skill", id]);
      pool.push(fighter(id, s, stats));
    }
    const powers = ["myPower", "foePower"].map((id) => byId(id).value.trim());
    const [myPower, foePower] = powers.map((v) => number(v, 1e12));
    if (powers.some(Boolean) && (!myPower || !foePower)) errors.push(["ar_e_power"]);
    const ids = foe.map((s) => s.id);
    if (ids.some((id) => !id)) errors.push(["ar_e_foe"]);
    if (new Set(ids.filter(Boolean)).size < ids.filter(Boolean).length) errors.push(["ar_e_dup"]);
    const estimated = [];
    const typed = foe.map((s) => {
      if (!s.id) return null;
      if (STATS.every((k) => !s[k].trim())) { estimated.push(s.id); return null; }
      const stats = STATS.map((k) => number(s[k], 1e8));
      if (stats.includes(null)) errors.push(["ar_e_stats", s.id]);
      return stats;
    });
    if (errors.length) return null;
    const theirs = foe.map((s, i) => fighter(s.id, s, typed[i] || ENGINE.estimateStats(s.id, pool, myPower, foePower)));
    return { pool, theirs, estimated };
  }
  function renderErrors() {
    byId("errs").hidden = !errors.length;
    byId("errList").replaceChildren(...errors.map(([key, id]) => el("li", { text: t(key, { hero: id ? name(id) : "" }) })));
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
    const it = ENGINE.search(input.pool, input.theirs, { finalRuns: RUNS });
    const me = job = { timer: 0 };
    const from = [0, 0, 70, 85], span = [0, 70, 15, 15];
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
      setTrial(found.best[0]);
      renderResult();
      byId("result").focus({ preventScroll: true });
      byId("result").scrollIntoView({ block: "start" });
    })();
  }

  // ---------- Results
  function setTrial(plan) { trial = { ids: plan.lineup.map((f) => f.id), result: plan.result, picked: null }; }
  const lineupOf = (ids) => ids.map((id) => found.pool.find((f) => f.id === id));
  function retry() {
    trial.picked = null;
    // Reuse the listed result for a listed lineup; the seed matches the final search runs for every other one.
    const listed = found.best.find((b) => b.lineup.every((f, i) => f.id === trial.ids[i]));
    trial.result = listed ? listed.result : ENGINE.evaluate(lineupOf(trial.ids), found.theirs, { runs: RUNS, seed: 500009 });
  }
  function board(ids, onpick) {
    return el("div", { class: "aboard" }, ids.map((id, slot) => el(onpick ? "button" : "div", {
      type: onpick ? "button" : null, class: `aslot s${slot} ${byHero[id].type}`, "data-slot": slot,
      "aria-pressed": onpick ? String(trial.picked === slot) : null, onclick: onpick ? () => onpick(slot) : null,
    }, portrait(id), el("b", { text: name(id) }), el("small", { text: t("ar_slot" + slot) }))));
  }
  const winLine = (r) => el("span", { class: "awin" }, el("small", { text: t("ar_win") + " " }), pct(r.win));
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
      ...found.theirs.map((f, i) => line(f, i, found.estimated.includes(f.id))), `${t("ar_win")}: ${pct(result.win)}`, t("ar_actual")].join("\n");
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
    const diff = Math.round((trial.result.win - found.best[0].result.win) * 100);
    const signed = (diff > 0 ? "+" : diff < 0 ? "−" : "") + fmt(Math.abs(diff));
    return el("article", { class: "aplan", id: "ar-trial" },
      el("div", { class: "ahead" }, el("h3", { text: t("ar_try") }), winLine(trial.result)),
      el("p", { class: "help", role: "status", text: t("ar_diff", { d: lang === "ar" ? "\u2066" + signed + "\u2069" : signed }) }),
      el("p", { class: "help", text: t("ar_try_hint") }),
      board(trial.ids, pick),
      el("div", { class: "aswap" }, SLOTS.map((slot) => el("label", {}, t("ar_slot" + slot),
        select(heroOptions(found.pool.map((f) => f.id)), trial.ids[slot], (v) => replace(slot, v), { id: "ar-swap" + slot })))),
      reasons(trial.result), el("div", { class: "abtns" }, copyButton(trial.ids.slice(), trial.result)));
  }
  function refreshTrial(focus) {
    byId("trial").replaceWith(renderTrial());
    if (focus) byId("trial").querySelector(focus).focus({ preventScroll: true });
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
      ...found.best.map((b, i) => el("article", { class: "aplan" + (i ? "" : " first") },
        el("div", { class: "ahead" }, el("h3", { text: t("ar_plan", { n: i + 1 }) }), winLine(b.result)),
        el("p", { class: "help", text: t("ar_range", { a: pct(b.range.low), b: pct(b.range.high) }) }),
        board(b.lineup.map((f) => f.id)), reasons(b.result),
        el("div", { class: "abtns" }, el("button", { type: "button", class: "btn small", text: t("ar_use"), onclick: () => {
          setTrial(b);
          refreshTrial();
          byId("trial").scrollIntoView({ block: "center" });
        } }), copyButton(b.lineup.map((f) => f.id), b.result)))),
      renderTrial(),
    ].filter(Boolean));
  }

  function applyLang() {
    document.querySelectorAll("[data-ar-i18n]").forEach((n) => { n.textContent = t(n.dataset.arI18n); });
    const bulk = byId("bulk"), level = bulk.value || "5";
    bulk.replaceChildren(...[1, 2, 3, 4, 5].map((n) => el("option", { value: n, text: "Lv" + n })));
    bulk.value = level;
    byId("assumeList").replaceChildren(...[1, 2, 3, 4, 5].map((n) => el("li", { text: t("ar_as" + n) })));
    if (byId("loadErr").textContent) byId("loadErr").textContent = t("ar_e_load");
    if (!heroes.length) return;
    renderMine(); renderFoe(); renderErrors(); renderResult();
  }

  document.addEventListener("tool-lang", (e) => { lang = e.detail; applyLang(); });
  byId("form").addEventListener("submit", (e) => { e.preventDefault(); if (heroes.length) start(); });
  byId("cancel").addEventListener("click", () => { stopJob(); byId("go").focus(); });
  for (const id of ["myPower", "foePower"]) byId(id).addEventListener("input", changed);
  byId("bulkGo").addEventListener("click", () => {
    for (const h of heroes) if (mine[h.id].on) mine[h.id].skills = mine[h.id].skills.map((v) => v || byId("bulk").value);
    changed();
    renderMine();
  });
  document.addEventListener("tool-heroes", (e) => {
    if (!e.detail) {
      byId("loadErr").textContent = t("ar_e_load");
      byId("loadErr").hidden = false;
      return;
    }
    heroes = e.detail.filter((h) => DATA.HEROES[h.id]);
    byHero = Object.fromEntries(heroes.map((h) => [h.id, h]));
    for (const h of heroes) mine[h.id] = { on: false, atk: "", def: "", hp: "", skills: ["", "", ""], gear: "0" };
    applyLang();
  });
})();
