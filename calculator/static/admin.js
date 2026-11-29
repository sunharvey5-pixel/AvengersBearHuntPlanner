"use strict";
(() => {
  const KEY = "bearcalc.admin";
  const LANG_ZH = { zh: "中文", en: "英文", es: "西班牙语", id: "印尼语", de: "德语", ru: "俄语" };
  const TYPE_ZH = { inf: "盾", cav: "骑", arc: "弓" };
  let token = "";
  let heroes = {};   // id -> meta
  let data = null;
  let feedback = null;
  let armed = null;  // 等第二次点击确认删除的按钮

  const $ = (s) => document.querySelector(s);
  const fmt = (n) => Number(n || 0).toLocaleString("en-US");

  function el(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "class") e.className = v;
      else if (k === "text") e.textContent = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : String(v));
    }
    for (const kid of kids.flat()) {
      if (kid === null || kid === undefined || kid === false) continue;
      e.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
    return e;
  }

  const hz = (id) => (heroes[id] ? heroes[id].zh : id);
  const TYPES = ["inf", "cav", "arc"];
  const RARITY = { none: "没有", epic: "史诗", legend: "传说" };
  const coef = (x) => (x && x.has_self && x.S ? TYPES.map((t) => x.S[t].toFixed(2)).join(" / ") : "—");

  async function api(path, opts) {
    const r = await fetch(path, Object.assign({ headers: { "X-Admin-Token": token, "Content-Type": "application/json" } }, opts || {}));
    if (r.status === 401) { logout("口令不对。"); throw new Error("401"); }
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r;
  }

  function logout(msg) {
    token = "";
    try { sessionStorage.removeItem(KEY); } catch (e) { /* 忽略 */ }
    $("#main").hidden = true;
    $("#login").hidden = false;
    $("#loginErr").textContent = msg || "";
  }

  async function load() {
    $("#status").textContent = "加载中…";
    try {
      const [r, f] = await Promise.all([api("/api/admin/summary"), api("/api/admin/feedback")]);
      data = await r.json();
      feedback = await f.json();
    } catch (e) {
      if (e.message !== "401") $("#status").textContent = "加载失败：" + e.message;
      return;
    }
    $("#login").hidden = true;
    $("#main").hidden = false;
    $("#status").textContent = "更新于 " + new Date().toLocaleTimeString();
    render();
  }

  function render() {
    const ms = data.members;
    $("#nMembers").textContent = fmt(ms.length);
    $("#nSubs").textContent = fmt(data.submissions);
    $("#nTroops").textContent = fmt(ms.reduce((a, m) => a + m.total, 0));
    $("#empty").hidden = ms.length > 0;
    const tb = $("#members");
    tb.textContent = "";
    for (const m of ms) {
      const leads = m.plan.filter((x) => x.lead).map((x) => x.name + " " + hz(x.lead)).join("，") || "—";
      const del = el("button", { type: "button", class: "linkbtn danger", text: "删除" });
      del.addEventListener("click", () => removeMember(m, del));
      tb.append(el("tr", { "data-id": m.id },
        el("td", {}, el("button", { type: "button", class: "linkbtn", text: m.name, onclick: () => showDetail(m.id) })),
        el("td", { text: m.gid || "—" }),
        identityCell(m),
        el("td", { text: m.ts }),
        el("td", { class: "num", text: m.times }),
        el("td", { class: "num", text: fmt(m.total) }),
        el("td", { class: "num", text: fmt(m.inventory.inf) + " / " + fmt(m.inventory.cav) + " / " + fmt(m.inventory.arc) }),
        el("td", { class: "num", text: fmt(m.base) }),
        el("td", { class: "num", text: m.marches + (m.self_rally ? "（含自开）" : "") }),
        el("td", { text: leads }),
        el("td", { class: "num", text: coef(m.x0_stats) }),
        el("td", { class: "num", text: m.stats && m.stats.hunt !== null && m.stats.hunt !== undefined ? "Lv" + m.stats.hunt : "—" }),
        el("td", {}, del)));
    }
    renderStats();
    renderMarches();
    renderFeedback();
  }

  function renderFeedback() {
    const fb = feedback || { items: [], total: 0, open: 0 };
    $("#nFeedback").textContent = fmt(fb.open);
    $("#fbSummary").textContent = "成员在页面底部意见栏提交的内容，共 " + fmt(fb.total) + " 条，未处理 " + fmt(fb.open) +
      " 条（排在前面）。数据库里是 feedback 表。";
    $("#fbEmpty").hidden = fb.items.length > 0;
    const body = $("#fbList");
    body.textContent = "";
    for (const it of fb.items) {
      const toggle = el("button", { type: "button", class: "linkbtn", text: it.done ? "改回未处理" : "标为已处理" });
      toggle.addEventListener("click", () => feedbackAction(it.id, it.done ? "open" : "done"));
      const del = el("button", { type: "button", class: "linkbtn danger", text: "删除" });
      del.addEventListener("click", () => removeFeedback(it, del));
      body.append(el("tr", { class: it.done ? "done" : null },
        el("td", { text: it.ts }), el("td", { text: it.name || "（没留名）" }),
        el("td", { text: it.kind_zh + (it.lang && it.lang !== "zh" ? " · " + (LANG_ZH[it.lang] || it.lang) : "") }),
        el("td", { class: "fbtext", text: it.text }),
        el("td", {}, el("span", { class: "pill" + (it.done ? "" : " open"), text: it.done ? "已处理" : "未处理" })),
        el("td", {}, toggle, del)));
    }
  }

  async function feedbackAction(id, action) {
    try {
      await api("/api/admin/feedback", { method: "POST", body: JSON.stringify({ id, action }) });
    } catch (e) { if (e.message !== "401") $("#status").textContent = "操作失败"; return; }
    load();
  }

  function removeFeedback(it, btn) {
    if (armed !== btn) {
      if (armed) armed.textContent = "删除";
      armed = btn;
      btn.textContent = "再点一次确认删除";
      setTimeout(() => { if (armed === btn) { btn.textContent = "删除"; armed = null; } }, 5000);
      return;
    }
    armed = null;
    feedbackAction(it.id, "delete");
  }

  function renderMarches() {
    const sum = new Map();
    const body = $("#allMarches");
    body.textContent = "";
    for (const m of data.members) {
      m.plan.forEach((x, i) => {
        const where = (x.role_zh || x.role) + (x.leaders ? "（" + x.leaders + "）" : "");
        const s = sum.get(where) || { n: 0, inf: 0, cav: 0, arc: 0, total: 0 };
        s.n += 1; s.total += x.total;
        TYPES.forEach((t) => { s[t] += x.troops[t]; });
        sum.set(where, s);
        body.append(el("tr", { class: i === 0 ? "grp" : null },
          el("td", { text: i === 0 ? m.name : "" }), el("td", { text: x.name }), el("td", { text: where }),
          el("td", { text: x.heroes.map((h) => hz(h) + (h === x.lead ? "*" : "")).join("+") || "无英雄" }),
          el("td", { class: "num", text: fmt(x.troops.inf) }), el("td", { class: "num", text: fmt(x.troops.cav) }),
          el("td", { class: "num", text: fmt(x.troops.arc) }), el("td", { class: "num", text: fmt(x.total) }),
          el("td", { class: "num", text: x.limit ? fmt(x.limit) : "—" })));
      });
    }
    const rs = $("#roleSum");
    rs.textContent = "";
    for (const [where, s] of sum) {
      rs.append(el("tr", {}, el("td", { text: where }), el("td", { class: "num", text: s.n }),
        el("td", { class: "num", text: fmt(s.inf) }), el("td", { class: "num", text: fmt(s.cav) }),
        el("td", { class: "num", text: fmt(s.arc) }), el("td", { class: "num", text: fmt(s.total) })));
    }
  }

  // 英雄装备：新记录是 [头盔, 鞋子]，旧记录是一个对象（两件一样）；两件一样只写一次
  function pieceText(g) {
    if (!g) return "—";
    if (g.rarity === "none") return "没有";
    return RARITY[g.rarity] + " +" + g.plus + (g.rarity === "legend" ? " 精通" + g.mastery : "");
  }
  function gearText(g) {
    if (!g) return "—";
    if (!Array.isArray(g)) return pieceText(g);
    const [a, b] = [g[0] || null, g[1] || null];
    return JSON.stringify(a) === JSON.stringify(b) ? pieceText(a) : "头盔 " + pieceText(a) + "；鞋子 " + pieceText(b);
  }

  // 身份提醒：成员识别方式不变（填了游戏 ID 按 ID，没填按游戏名）；这里只把可能被冒名、改名的情况标出来
  function identityCell(m) {
    const td = el("td", { class: "ident" });
    const flags = [];
    if (!m.gid) flags.push(el("span", { class: "pill", title: "没填游戏 ID：按游戏名识别，同名的人会互相覆盖", text: "没填 ID" }));
    if (m.same_name > 0) flags.push(el("span", { class: "pill open", title: "还有别的成员（不同 ID 或没填 ID）用同一个游戏名", text: "同名 " + (m.same_name + 1) + " 人" }));
    if (m.other_names && m.other_names.length) {
      flags.push(el("span", { class: "pill open", title: "同一个游戏 ID 以前用过的名字", text: "用过：" + m.other_names.join("、") }));
    }
    if (m.has_pin) {
      flags.push(el("span", { class: "pill", title: "设了提交口令：口令不对的提交不会保存", text: "已设口令" }));
      const btn = el("button", { type: "button", class: "linkbtn", text: "重置口令" });
      btn.addEventListener("click", () => resetPin(m, btn));
      flags.push(btn);
    }
    if (!flags.length) flags.push("—");
    flags.forEach((f, i) => { if (i) td.append(" "); td.append(f); });
    return td;
  }

  async function resetPin(m, btn) {
    if (armed !== btn) {
      if (armed) armed.textContent = armed.dataset.label || "删除";
      armed = btn;
      btn.dataset.label = "重置口令";
      btn.textContent = "再点一次确认重置 " + m.name + " 的口令";
      setTimeout(() => { if (armed === btn) { btn.textContent = "重置口令"; armed = null; } }, 5000);
      return;
    }
    armed = null;
    try {
      await api("/api/admin/pin", { method: "POST", body: JSON.stringify({ id: m.id }) });
    } catch (e) { $("#status").textContent = "重置口令失败"; return; }
    $("#status").textContent = "已重置 " + m.name + " 的提交口令，下次提交时可以重新设";
    load();
  }

  function statsBlock(st, x0) {
    if (!st) return null;
    const v = (x) => (x === null || x === undefined ? "—" : x);
    const rows = TYPES.map((t) => {
      const gear = gearText(st.gear && st.gear[t]);
      const gems = st.gems && st.gems[t] ? st.gems[t].join(" ") : "—";
      const A = x0 && x0.A ? x0.A[t].toFixed(1) + "%" : "—";
      const L = x0 && x0.L ? x0.L[t].toFixed(1) + "%" : "—";
      return el("tr", {}, el("td", { text: TYPE_ZH[t] }), el("td", { text: gear }), el("td", { text: v(st.excl && st.excl[t]) }),
        el("td", { class: "num", text: v(st.lord && st.lord[t]) }), el("td", { text: gems }),
        el("td", { class: "num", text: A }), el("td", { class: "num", text: L }),
        el("td", { class: "num", text: x0 && x0.has_self ? x0.S[t].toFixed(3) : "—" }));
    });
    const wrap = el("div", { class: "mt" });
    wrap.append(el("p", {}, el("strong", { text: "自开队属性" }),
      "（— = 没填，按管理员的数值算；攻击 / 杀伤是换算后的合计，系数 = 自开队伤害 ÷ 管理员）"));
    wrap.append(el("p", { class: "muted", text: "套装 " + v(st.set) + "　大师攻击 " + v(st.master) + "　狩猎本能 " +
      (st.hunt === null || st.hunt === undefined ? "—" : "Lv" + st.hunt) + "　恐怖凝视 " + (st.gaze === null || st.gaze === undefined ? "—" : "Lv" + st.gaze) +
      (x0 && x0.rally ? "　集结杀伤技能 +" + x0.rally + "%" : "") }));
    wrap.append(el("div", { class: "tablewrap" }, el("table", {},
      el("thead", {}, el("tr", {}, ["兵种", "头盔、鞋子", "专属", "领主装备攻击", "宝石", "攻击合计", "杀伤合计", "系数"]
        .map((h, i) => el("th", { class: i === 3 || i >= 5 ? "num" : null, text: h })))),
      el("tbody", {}, rows))));
    return wrap;
  }

  function renderStats() {
    const tb = $("#heroStats");
    tb.textContent = "";
    const ids = Object.keys(heroes).sort((a, b) => (data.hero_stats[b] ? data.hero_stats[b].owners : 0) - (data.hero_stats[a] ? data.hero_stats[a].owners : 0));
    for (const id of ids) {
      const s = data.hero_stats[id] || { owners: 0, levels: {}, leads: 0 };
      const lv = Object.keys(s.levels).sort((a, b) => b - a).map((k) => "Lv" + k + "×" + s.levels[k]).join("  ") || "—";
      tb.append(el("tr", {},
        el("td", { text: hz(id) }), el("td", { text: TYPE_ZH[heroes[id].type] || "" }),
        el("td", { class: "num", text: s.owners }), el("td", { text: lv }), el("td", { class: "num", text: s.leads })));
    }
  }

  async function showDetail(id) {
    document.querySelectorAll("#members tr").forEach((tr) => tr.classList.toggle("sel", tr.dataset.id === String(id)));
    const box = $("#detail");
    box.textContent = "加载中…";
    box.hidden = false;
    let d;
    try { d = await (await api("/api/admin/submission?id=" + encodeURIComponent(id))).json(); } catch (e) { box.textContent = "加载失败"; return; }
    const inp = d.input;
    const res = d.result;
    box.textContent = "";
    box.append(el("h2", { text: inp.name + (inp.gid ? "（ID " + inp.gid + "）" : "") + " · " + d.ts }));
    box.append(el("div", { class: "detail-grid" },
      el("div", { text: "盾 " + fmt(inp.inventory.inf) }), el("div", { text: "骑 " + fmt(inp.inventory.cav) }),
      el("div", { text: "弓 " + fmt(inp.inventory.arc) }), el("div", { text: "不带英雄容量 " + fmt(inp.base) }),
      el("div", { text: "队数 " + inp.marches }), el("div", { text: "自己开车 " + (inp.self_rally ? "是" : "否") }),
      el("div", { text: "能进最强车 " + (inp.top_access ? "是" : "否") }), el("div", { text: "语言 " + (LANG_ZH[inp.lang] || inp.lang || "中文") })));
    const owned = Object.entries(inp.owned).map(([hid, v]) => hz(hid) + (v.s1 ? " Lv" + v.s1 : "") +
      (v.cap && v.cap !== 13470 ? "（容量 " + fmt(v.cap) + "）" : ""));
    box.append(el("p", {}, el("strong", { text: "英雄：" }), owned.join("、") || "无"));
    const x0 = ["inf", "cav", "arc"].map((t) => TYPE_ZH[t] + "：" + (inp.x0[t] === "auto" ? "自动" : inp.x0[t] === "none" ? "不放" : hz(inp.x0[t]))).join("　");
    box.append(el("p", { class: "muted", text: "自开队选择 " + x0 }));
    box.append(statsBlock(inp.stats, res.x0_stats));
    const tbl = el("table", {}, el("thead", {}, el("tr", {},
      ["队", "去向", "英雄（*首位）", "盾", "骑", "弓", "合计", "上限"].map((h, i) => el("th", { class: i >= 3 ? "num" : null, text: h })))));
    const body = el("tbody");
    for (const x of res.marches) {
      body.append(el("tr", {},
        el("td", { text: x.name }), el("td", { text: x.role_label.zh + (x.leaders ? "（" + x.leaders + "）" : "") }),
        el("td", { text: x.heroes.map((h) => h.zh + (h.lead ? "*" : "")).join("+") || "无英雄" }),
        el("td", { class: "num", text: fmt(x.troops.inf) }), el("td", { class: "num", text: fmt(x.troops.cav) }),
        el("td", { class: "num", text: fmt(x.troops.arc) }), el("td", { class: "num", text: fmt(x.total) }),
        el("td", { class: "num", text: fmt(x.limit) })));
    }
    tbl.append(body);
    box.append(el("div", { class: "tablewrap" }, tbl));
    if (res.notes.length) box.append(el("ul", {}, res.notes.map((n) => el("li", { text: n.zh }))));
    box.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function removeMember(m, btn) {
    if (armed !== btn) {
      if (armed) armed.textContent = armed.dataset.label || "删除";
      armed = btn;
      btn.dataset.label = "删除";
      btn.textContent = "再点一次确认删除 " + m.name + " 的全部记录";
      setTimeout(() => { if (armed === btn) { btn.textContent = "删除"; armed = null; } }, 5000);
      return;
    }
    armed = null;
    try {
      await api("/api/admin/delete", { method: "POST", body: JSON.stringify({ id: m.id, whole_member: true }) });
    } catch (e) { $("#status").textContent = "删除失败"; return; }
    $("#detail").hidden = true;
    load();
  }

  async function exportCsv() {
    try {
      const r = await api("/api/admin/export.csv");
      const blob = await r.blob();
      const a = el("a", { href: URL.createObjectURL(blob), download: "bear_members_" + new Date().toISOString().slice(0, 10) + ".csv" });
      document.body.append(a);
      a.click();
      setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    } catch (e) { if (e.message !== "401") $("#status").textContent = "导出失败"; }
  }

  async function start() {
    const m = /(?:^|[#&])token=([^&]+)/.exec(location.hash);
    if (m) {
      token = decodeURIComponent(m[1]);
      try { sessionStorage.setItem(KEY, token); } catch (e) { /* 忽略 */ }
      history.replaceState(null, "", location.pathname);  // 口令不留在地址栏
    } else {
      try { token = sessionStorage.getItem(KEY) || ""; } catch (e) { token = ""; }
    }
    try {
      const meta = await (await fetch("/api/meta")).json();
      meta.heroes.forEach((h) => { heroes[h.id] = h; });
    } catch (e) { /* 统计表会少英雄名，不影响其他 */ }
    $("#loginForm").addEventListener("submit", (ev) => {
      ev.preventDefault();
      token = $("#token").value.trim();
      try { sessionStorage.setItem(KEY, token); } catch (e) { /* 忽略 */ }
      load();
    });
    $("#refresh").addEventListener("click", load);
    $("#export").addEventListener("click", exportCsv);
    if (token) load();
    else logout("");
  }

  document.addEventListener("DOMContentLoaded", start);
})();
