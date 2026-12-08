"use strict";
// Keep the parsing contract in sync with number_input.py (cross-runtime tests).
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.BearNumbers = api;
})(typeof self !== "undefined" ? self : this, function () {
  // NFKC leaves Arabic-Indic digits and Arabic separators alone; read them as 0-9, ".", "," and "%".
  const ARABIC = { "٫": ".", "٬": ",", "٪": "%", "،": "," };
  const arabic = ch => {
    const c = ch.charCodeAt(0);
    return c >= 0x0660 && c <= 0x0669 ? String(c - 0x0660) : c >= 0x06F0 && c <= 0x06F9 ? String(c - 0x06F0) : ARABIC[ch];
  };
  const clean = value => String(value ?? "").normalize("NFKC").replace(/[٠-٬۰-۹،]/g, arabic).replace(/−/g, "-").trim();
  const locale = code => String(code || "zh").toLowerCase().split(/[-_]/)[0];

  function integer(value) {
    if (typeof value === "number") return Number.isSafeInteger(value) ? String(value) : null;
    if (typeof value === "boolean" || (value !== null && typeof value === "object")) return null;
    const s = clean(value).replace(/\s+/g, " ");
    if (!s || /^-?\d+$/.test(s)) return s;
    if (/^-?\d{1,3}([., ])\d{3}(?:\1\d{3})*$/.test(s)) return s.replace(/[., ]/g, "");
    return null;
  }

  function decimal(value, code) {
    if (typeof value === "number") return Number.isFinite(value) ? value : NaN;
    if (typeof value !== "string") return NaN;
    const s = clean(value).replace(/%$/, "").trim();
    if (!s || /[^\d.,\s-]/.test(s)) return NaN;
    const comma = (s.match(/,/g) || []).length, dot = (s.match(/\./g) || []).length;
    const preferred = ["es", "id", "in", "de", "ru", "pt"].includes(locale(code)) ? "," : ".";
    let mark = null;
    if (comma && dot) {
      mark = s.lastIndexOf(",") > s.lastIndexOf(".") ? "," : ".";
      if ((mark === "," ? comma : dot) !== 1) return NaN;
    } else if (comma || dot) {
      const only = comma ? "," : ".", count = comma || dot;
      // A locale's decimal separator wins for a single separator. Otherwise,
      // accept only valid groups of three, or an unambiguous alternate decimal.
      if (only === preferred && count === 1) mark = only;
      else if (integer(s) !== null) return Number(integer(s));
      else if (count === 1) mark = only;
      else return NaN;
    }
    if (!mark) { const whole = integer(s); return whole === null ? NaN : Number(whole); }
    let [whole, fraction] = s.split(mark);
    if (!/^\d+$/.test(fraction)) return NaN;
    if (whole === "" || whole === "-") whole += "0";
    const normalized = integer(whole);
    return normalized === null ? NaN : Number(normalized + "." + fraction);
  }

  function sum(value, code) {
    if (typeof value === "number") return Number.isFinite(value) ? value : NaN;
    if (typeof value !== "string" && value != null) return NaN;
    const s = clean(value);
    if (!s) return "";
    const parts = s.split("+");
    if (parts.some(part => !part.trim())) return NaN;
    const values = parts.map(part => decimal(part, code));
    if (values.some(n => !Number.isFinite(n))) return NaN;
    const total = values.reduce((a, b) => a + b, 0);
    return Number.isFinite(total * 10000) ? Math.round(total * 10000) / 10000 : NaN;
  }
  return { integer, decimal, sum };
});
