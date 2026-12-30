"use strict";
// ArenaAssistant inputs as one line of text. The page keeps it in this browser, and members can copy it to another device.
// Example: AA1 d=20261230 us=howard.zoe.jabel.marlin.quinn def=.... p=8744106/howard.zoe.jabel.marlin.quinn m=3.2.6 h=marlin/5200///543/7/1 vs=eric.zoe.jaeger.petra.amadeus/12100000/7.5.10
//   d    day of the last change; p: own Power and the lineup that it belongs to
//   m    own levels: Master Bonus for heroes.escorts, then the exclusive gear level of heroes without their own one, when given
//   us   own attack lineup in slot order; an empty slot stays empty between the dots
//   def  own defense lineup, left and right as on the page where the game sets it up
//   h    one own hero: id/Attack/Defense/Health/skill levels ("-" when not set)/exclusive gear/flags (1: reserve, 2: half developed)
//   vs   opponents met lately, newest first: lineup/Power/levels as in m; by: lineups that beat the own defense
(function (root, factory) {
  const api = factory(typeof module === "object" && module.exports ? require("./arena-data.js") : root.ArenaData);
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.ArenaStore = api;
})(typeof self !== "undefined" ? self : this, function (data) {
  const HEAD = "AA1", STATS = ["atk", "def", "hp"], LISTS = 8;
  const nobody = () => ["", "", "", "", ""];
  const hero = () => ({ on: false, half: false, atk: "", def: "", hp: "", skills: ["", "", ""], gear: "" });
  const side = () => ({ power: "", master: ["", ""], gear: "" });
  const empty = () => Object.assign({ day: "", us: nobody(), def: nobody(), of: nobody(), typed: {}, vs: [], by: [] }, side());

  // Text from another device or person: keep what is valid and ignore the rest.
  function lineup(text, full) {
    const ids = text.split(".");
    if (ids.length !== 5 || ids.some((id) => id && !Object.hasOwn(data.HEROES, id))) return null;
    const placed = ids.filter(Boolean);
    return new Set(placed).size === placed.length && (!full || placed.length === 5) ? ids : null;
  }
  const power = (text) => (/^\d{0,13}$/.test(text) ? text : "");
  function levels(text) {
    const [, heroes = "", escorts = "", gear = ""] = /^(10|\d|)\.(10|\d|)(?:\.(10|\d))?$/.exec(text) || [];
    return { master: [heroes, escorts], gear };
  }
  function decode(text) {
    const words = String(text || "").trim().split(/\s+/);
    if (words.shift() !== HEAD) return null;
    const state = empty();
    for (const word of words) {
      const at = word.indexOf("="), key = word.slice(0, at), value = word.slice(at + 1);
      if (key === "us" || key === "def") state[key] = lineup(value) || state[key];
      else if (key === "d" && /^20\d{6}$/.test(value)) state.day = value;
      else if (key === "p") {
        const [strength, who = ""] = value.split("/");
        state.power = power(strength);
        state.of = lineup(who, true) || state.of;
      }
      else if (key === "m") Object.assign(state, levels(value));
      else if ((key === "vs" || key === "by") && state[key].length < LISTS) {
        const [who, strength = "", marks = ""] = value.split("/"), ids = lineup(who, true);
        if (ids) state[key].push(key === "by" ? { ids } : { ids, power: power(strength), ...levels(marks) });
      } else if (key === "h") {
        const m = /^([a-z]+)\/(\d{0,9})\/(\d{0,9})\/(\d{0,9})\/([0-5-]{0,3})\/(10|\d|)\/([0-3])$/.exec(value);
        if (!m || !Object.hasOwn(data.HEROES, m[1])) continue;
        const skills = [0, 1, 2].map((i) => (m[5][i] || "-").replace("-", ""));
        state.typed[m[1]] = { on: (m[7] & 1) > 0, half: (m[7] & 2) > 0, atk: m[2], def: m[3], hp: m[4], skills, gear: m[6] };
      }
    }
    return state;
  }
  const packed = (x) => x.master.join(".") + (x.gear && "." + x.gear);
  const foe = (x) => [x.ids.join("."), x.power, packed(x)].join("/");
  // digits: turns a stat as typed ("4,700") into digits, or "" while it is not a number. Powers are digits already.
  function encode(state, digits) {
    const words = [HEAD, "d=" + state.day, "us=" + state.us.join("."), "def=" + state.def.join("."), "p=" + state.power + "/" + state.of.join("."), "m=" + packed(state)];
    for (const id of Object.keys(data.HEROES)) {
      const s = state.typed[id];
      if (!s || !(s.on || s.half || s.gear || STATS.some((k) => s[k]) || s.skills.some(Boolean))) continue;
      const stats = STATS.map((k) => String(digits(s[k]) || "").slice(0, 9));
      words.push(`h=${[id, ...stats, s.skills.map((v) => v || "-").join(""), s.gear, (s.on ? 1 : 0) + (s.half ? 2 : 0)].join("/")}`);
    }
    for (const x of state.vs) words.push("vs=" + foe(x));
    for (const x of state.by) words.push("by=" + x.ids.join("."));
    return words.join(" ");
  }
  // Newest first. The same lineup is another opponent only when both entries have a Power and the Powers differ.
  const same = (a, b) => a.ids.join() === b.ids.join() && !(a.power && b.power && a.power !== b.power);
  const remember = (list, item) => [item, ...list.filter((x) => !same(x, item))].slice(0, LISTS);
  return { nobody, hero, side, empty, decode, encode, foe, remember };
});
