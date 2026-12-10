"use strict";
(() => {
  const KEY = "bearcalc.admin";
  const LANG_NAMES = { zh: "Simplified Chinese", "zh-Hant": "Traditional Chinese", en: "English", es: "Spanish", id: "Indonesian", de: "German", ru: "Russian",
    ja: "Japanese", ko: "Korean", pt: "Portuguese", ar: "Arabic" };
  const TYPE_NAMES = { inf: "Infantry", cav: "Cavalry", arc: "Archers" };
  let token = "";
  let roles = { self: "Your own rally", top: "Strongest rally", second: "2nd strongest rally", early: "Regular rally (join early)", late: "Regular rally (fill-in)" };
  let heroes = {};   // id -> meta
  let data = null;
  let feedback = null;
  let armed = null;  // Button awaiting a second click to confirm deletion.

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

  const hz = (id) => (heroes[id] ? heroes[id].en : id);
  const TYPES = ["inf", "cav", "arc"];
  const RARITY = { none: "None", epic: "Epic", legend: "Legendary" };
  const coef = (x) => (x && x.has_self && x.S ? TYPES.map((t) => x.S[t].toFixed(2)).join(" / ") : "—");

  async function api(path, opts) {
    const r = await fetch(path, Object.assign({ headers: { "X-Admin-Token": token, "Content-Type": "application/json" } }, opts || {}));
    if (r.status === 401) { logout("Incorrect token."); throw new Error("401"); }
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r;
  }

  function logout(msg) {
    token = "";
    try { sessionStorage.removeItem(KEY); } catch (e) { /* Storage may be unavailable. */ }
    $("#main").hidden = true;
    $("#login").hidden = false;
    $("#loginErr").textContent = msg || "";
  }

  async function load() {
    $("#status").textContent = "Loading…";
    try {
      const [r, f] = await Promise.all([api("/api/admin/summary"), api("/api/admin/feedback")]);
      data = await r.json();
      feedback = await f.json();
    } catch (e) {
      if (e.message !== "401") $("#status").textContent = "Could not load: " + e.message;
      return;
    }
    $("#login").hidden = true;
    $("#main").hidden = false;
    $("#status").textContent = "Updated at " + new Date().toLocaleTimeString();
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
      const leads = m.plan.filter((x) => x.lead).map((x) => x.name + " " + hz(x.lead)).join(", ") || "—";
      const del = el("button", { type: "button", class: "linkbtn danger", text: "Delete" });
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
        el("td", { class: "num", text: m.marches + (m.self_rally ? " (includes own rally)" : "") }),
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
    $("#fbSummary").textContent = "Member feedback: " + fmt(fb.total) + " total, " + fmt(fb.open) + " open (shown first).";
    $("#fbEmpty").hidden = fb.items.length > 0;
    const body = $("#fbList");
    body.textContent = "";
    for (const it of fb.items) {
      const toggle = el("button", { type: "button", class: "linkbtn", text: it.done ? "Reopen" : "Mark resolved" });
      toggle.addEventListener("click", () => feedbackAction(it.id, it.done ? "open" : "done"));
      const del = el("button", { type: "button", class: "linkbtn danger", text: "Delete" });
      del.addEventListener("click", () => removeFeedback(it, del));
      body.append(el("tr", { class: it.done ? "done" : null },
        el("td", { text: it.ts }), el("td", { text: it.name || "Anonymous" }),
        el("td", { text: ({ idea: "Suggestion", bug: "Calculation issue", other: "Other" }[it.kind] || it.kind) + (it.lang && it.lang !== "en" ? " · " + (LANG_NAMES[it.lang] || it.lang) : "") }),
        el("td", { class: "fbtext", text: it.text }),
        el("td", {}, el("span", { class: "pill" + (it.done ? "" : " open"), text: it.done ? "Resolved" : "Open" })),
        el("td", {}, toggle, del)));
    }
  }

  async function feedbackAction(id, action) {
    try {
      await api("/api/admin/feedback", { method: "POST", body: JSON.stringify({ id, action }) });
    } catch (e) { if (e.message !== "401") $("#status").textContent = "Action failed"; return; }
    load();
  }

  function removeFeedback(it, btn) {
    if (armed !== btn) {
      if (armed) armed.textContent = "Delete";
      armed = btn;
      btn.textContent = "Click again to confirm deletion";
      setTimeout(() => { if (armed === btn) { btn.textContent = "Delete"; armed = null; } }, 5000);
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
        const where = (roles[x.role] || x.role) + (x.leaders ? " (" + x.leaders + ")" : "");
        const s = sum.get(where) || { n: 0, inf: 0, cav: 0, arc: 0, total: 0 };
        s.n += 1; s.total += x.total;
        TYPES.forEach((t) => { s[t] += x.troops[t]; });
        sum.set(where, s);
        body.append(el("tr", { class: i === 0 ? "grp" : null },
          el("td", { text: i === 0 ? m.name : "" }), el("td", { text: x.name }), el("td", { text: where }),
          el("td", { text: x.heroes.map((h) => hz(h) + (h === x.lead ? "*" : "")).join("+") || "No heroes" }),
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

  // New gear records use [helmet, boots]; legacy records share one piece. Show matching pieces once.
  function pieceText(g) {
    if (!g) return "—";
    if (g.rarity === "none") return "None";
    return RARITY[g.rarity] + " +" + g.plus + (g.rarity === "legend" ? " Mastery " + g.mastery : "");
  }
  function gearText(g, names = ["Helmet", "Boots"]) {
    if (!g) return "—";
    if (!Array.isArray(g)) return pieceText(g);
    const [a, b] = [g[0] || null, g[1] || null];
    return JSON.stringify(a) === JSON.stringify(b) ? pieceText(a) : names[0] + " " + pieceText(a) + "; " + names[1] + " " + pieceText(b);
  }

  // Keep ID/name identity semantics; flag shared names and name changes for review.
  function identityCell(m) {
    const td = el("td", { class: "ident" });
    const flags = [];
    if (!m.gid) flags.push(el("span", { class: "pill", title: "No game ID: members sharing this name overwrite each other’s latest profile.", text: "No ID" }));
    if (m.same_name > 0) flags.push(el("span", { class: "pill open", title: "Other identities use this in-game name.", text: "Shared name: " + (m.same_name + 1) }));
    if (m.other_names && m.other_names.length) {
      flags.push(el("span", { class: "pill open", title: "Previous names used with this game ID.", text: "Previously: " + m.other_names.join(", ") }));
    }
    if (m.has_pin) {
      flags.push(el("span", { class: "pill", title: "Save code set: submissions with an incorrect code are not saved.", text: "Code set" }));
      const btn = el("button", { type: "button", class: "linkbtn", text: "Reset code" });
      btn.addEventListener("click", () => resetPin(m, btn));
      flags.push(btn);
    }
    if (!flags.length) flags.push("—");
    flags.forEach((f, i) => { if (i) td.append(" "); td.append(f); });
    return td;
  }

  async function resetPin(m, btn) {
    if (armed !== btn) {
      if (armed) armed.textContent = armed.dataset.label || "Delete";
      armed = btn;
      btn.dataset.label = "Reset code";
      btn.textContent = "Click again to reset the code for " + m.name + "";
      setTimeout(() => { if (armed === btn) { btn.textContent = "Reset code"; armed = null; } }, 5000);
      return;
    }
    armed = null;
    try {
      await api("/api/admin/pin", { method: "POST", body: JSON.stringify({ id: m.id }) });
    } catch (e) { $("#status").textContent = "Could not reset save code"; return; }
    $("#status").textContent = "Save code reset for " + m.name + ". They can set a new one on their next submission.";
    load();
  }

  function statsBlock(st, x0) {
    if (!st) return null;
    const v = (x) => (x === null || x === undefined ? "—" : x);
    const rows = TYPES.map((t) => {
      const gear = gearText(st.gear && st.gear[t]);
      const hp = gearText(st.gear_hp && st.gear_hp[t], ["Armor", "Gloves"]);   // Recorded only; not part of damage.
      const gems = st.gems && st.gems[t] ? st.gems[t].join(" ") : "—";
      const A = x0 && x0.A ? x0.A[t].toFixed(1) + "%" : "—";
      const L = x0 && x0.L ? x0.L[t].toFixed(1) + "%" : "—";
      return el("tr", {}, el("td", { text: TYPE_NAMES[t] }), el("td", { text: gear }), el("td", { text: hp }), el("td", { text: v(st.excl && st.excl[t]) }),
        el("td", { class: "num", text: v(st.lord && st.lord[t]) }), el("td", { text: gems }),
        el("td", { class: "num", text: A }), el("td", { class: "num", text: L }),
        el("td", { class: "num", text: x0 && x0.has_self ? x0.S[t].toFixed(3) : "—" }));
    });
    const wrap = el("div", { class: "mt" });
    wrap.append(el("p", {}, el("strong", { text: "Own-rally stats" }),
      " (— = reference value; attack/lethality are converted totals; factor = own-rally damage / reference)"));
    wrap.append(el("p", { class: "muted", text: "Set " + v(st.set) + " · Master attack " + v(st.master) + " · Hunting Instinct " +
      (st.hunt === null || st.hunt === undefined ? "—" : "Lv" + st.hunt) + " · Terrifying Gaze " + (st.gaze === null || st.gaze === undefined ? "—" : "Lv" + st.gaze) +
      (x0 && x0.rally ? " · Rally lethality skill +" + x0.rally + "%" : "") }));
    wrap.append(el("div", { class: "tablewrap" }, el("table", {},
      el("thead", {}, el("tr", {}, ["Troop type", "Helmet / boots", "Armor / gloves (not scored)", "Exclusive", "Lord gear attack", "Gems", "Total attack", "Total lethality", "Factor"]
        .map((h, i) => el("th", { class: i === 4 || i >= 6 ? "num" : null, text: h })))),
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
        el("td", { text: hz(id) }), el("td", { text: TYPE_NAMES[heroes[id].type] || "" }),
        el("td", { class: "num", text: s.owners }), el("td", { text: lv }), el("td", { class: "num", text: s.leads })));
    }
  }

  async function showDetail(id) {
    document.querySelectorAll("#members tr").forEach((tr) => tr.classList.toggle("sel", tr.dataset.id === String(id)));
    const box = $("#detail");
    box.textContent = "Loading…";
    box.hidden = false;
    let d;
    try { d = await (await api("/api/admin/submission?id=" + encodeURIComponent(id))).json(); } catch (e) { box.textContent = "Could not load"; return; }
    const inp = d.input;
    const res = d.result;
    box.textContent = "";
    box.append(el("h2", { text: inp.name + (inp.gid ? " (ID " + inp.gid + ")" : "") + " · " + d.ts }));
    box.append(el("div", { class: "detail-grid" },
      el("div", { text: "Infantry " + fmt(inp.inventory.inf) }), el("div", { text: "Cavalry " + fmt(inp.inventory.cav) }),
      el("div", { text: "Archers " + fmt(inp.inventory.arc) }), el("div", { text: "Capacity without heroes " + fmt(inp.base) }),
      el("div", { text: "Marches " + inp.marches }), el("div", { text: "Own rally " + (inp.self_rally ? "Yes" : "No") }),
      el("div", { text: "Joining cap " + (!("join_cap" in inp) ? "alliance default (older record)" : inp.join_cap === null ? "none" : fmt(inp.join_cap)) }),
      el("div", { text: "Strongest rally access " + (inp.top_access ? "Yes" : "No") }), el("div", { text: "Language " + (LANG_NAMES[inp.lang] || inp.lang || "Simplified Chinese") })));
    const owned = Object.entries(inp.owned).map(([hid, v]) => hz(hid) + (v.s1 ? " Lv" + v.s1 : "") +
      (v.cap && v.cap !== 13470 ? " (capacity " + fmt(v.cap) + ")" : ""));
    box.append(el("p", {}, el("strong", { text: "Heroes: " }), owned.join(", ") || "None"));
    const x0 = ["inf", "cav", "arc"].map((t) => TYPE_NAMES[t] + ": " + (inp.x0[t] === "auto" ? "Auto" : inp.x0[t] === "none" ? "None" : hz(inp.x0[t]))).join(" · ");
    box.append(el("p", { class: "muted", text: "Own-rally choices " + x0 }));
    box.append(statsBlock(inp.stats, res.x0_stats));
    const tbl = el("table", {}, el("thead", {}, el("tr", {},
      ["March", "Destination", "Heroes (* lead)", "Inf", "Cav", "Arc", "Total", "Limit"].map((h, i) => el("th", { class: i >= 3 ? "num" : null, text: h })))));
    const body = el("tbody");
    for (const x of res.marches) {
      body.append(el("tr", {},
        el("td", { text: x.name }), el("td", { text: x.role_label.en + (x.leaders ? " (" + x.leaders + ")" : "") }),
        el("td", { text: x.heroes.map((h) => h.en + (h.lead ? "*" : "")).join("+") || "No heroes" }),
        el("td", { class: "num", text: fmt(x.troops.inf) }), el("td", { class: "num", text: fmt(x.troops.cav) }),
        el("td", { class: "num", text: fmt(x.troops.arc) }), el("td", { class: "num", text: fmt(x.total) }),
        el("td", { class: "num", text: fmt(x.limit) })));
    }
    tbl.append(body);
    box.append(el("div", { class: "tablewrap" }, tbl));
    if (res.notes.length) box.append(el("ul", {}, res.notes.map((n) => el("li", { text: n.en }))));
    box.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function removeMember(m, btn) {
    if (armed !== btn) {
      if (armed) armed.textContent = armed.dataset.label || "Delete";
      armed = btn;
      btn.dataset.label = "Delete";
      btn.textContent = "Click again to delete all records for " + m.name + "";
      setTimeout(() => { if (armed === btn) { btn.textContent = "Delete"; armed = null; } }, 5000);
      return;
    }
    armed = null;
    try {
      await api("/api/admin/delete", { method: "POST", body: JSON.stringify({ id: m.id, whole_member: true }) });
    } catch (e) { $("#status").textContent = "Could not delete"; return; }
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
    } catch (e) { if (e.message !== "401") $("#status").textContent = "Could not export"; }
  }

  async function start() {
    const m = /(?:^|[#&])token=([^&]+)/.exec(location.hash);
    if (m) {
      token = decodeURIComponent(m[1]);
      try { sessionStorage.setItem(KEY, token); } catch (e) { /* Storage may be unavailable. */ }
      history.replaceState(null, "", location.pathname);  // Remove the token from the address bar.
    } else {
      try { token = sessionStorage.getItem(KEY) || ""; } catch (e) { token = ""; }
    }
    try {
      const meta = await (await fetch("/api/meta")).json();
      meta.heroes.forEach((h) => { heroes[h.id] = h; });
      roles.self = meta.self.en;
      meta.tiers.forEach((tier) => { roles[tier.id] = tier.en; });
    } catch (e) { /* IDs remain usable if hero metadata cannot be loaded. */ }
    $("#loginForm").addEventListener("submit", (ev) => {
      ev.preventDefault();
      token = $("#token").value.trim();
      try { sessionStorage.setItem(KEY, token); } catch (e) { /* Storage may be unavailable. */ }
      load();
    });
    $("#refresh").addEventListener("click", load);
    $("#export").addEventListener("click", exportCsv);
    if (token) load();
    else logout("");
  }

  document.addEventListener("DOMContentLoaded", start);
})();
