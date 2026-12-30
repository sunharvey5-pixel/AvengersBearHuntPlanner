"use strict";
// Directory page: links to the two tools and keeps the chosen language.
(function () {
  const T = {
    zh: { home_bear: "安排打熊每一队的兵力和英雄", ar_sub: "算出打对手该用哪套阵容，也能推荐防守阵容", language: "语言" },
    en: { home_bear: "Plan troops and heroes for every bear hunt march", ar_sub: "Find the best lineup against an opponent, and a defense that is harder to beat", language: "Language" },
  };

  const I18N = window.BearI18n;
  Object.assign(T, I18N.ui);
  T["zh-Hant"] = Object.fromEntries(Object.entries(T.zh).map(([k, v]) => [k, I18N.toHant(v)]));
  let lang = I18N.pageLanguage();
  const select = document.getElementById("languageSelect");
  function apply() {
    document.documentElement.lang = lang;
    document.documentElement.dir = I18N.rtl(lang) ? "rtl" : "ltr";
    select.value = lang;
    document.querySelectorAll("[data-i18n]").forEach((n) => { n.textContent = T[lang][n.dataset.i18n]; });
    document.querySelectorAll("[data-path]").forEach((n) => { n.href = I18N.pageLink(n.dataset.path, lang); });
  }
  select.addEventListener("change", () => { lang = I18N.normalize(select.value) || "en"; apply(); });
  apply();
})();
