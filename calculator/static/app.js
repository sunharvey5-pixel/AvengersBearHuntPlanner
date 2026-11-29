"use strict";
// Member inputs live only in page memory; this interface uses no localStorage or cookies.
// Generate plan submits a saved calculation; /api/whatif performs unsaved slider replanning.
// Profile, Plan, and What-if tabs preserve all inputs when switching views.
(() => {
  const TYPES = ["inf", "cav", "arc"];
  const CIRCLED = ["", "①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧"];
  const BM = window.BearModel;
  const WIDE = window.matchMedia("(min-width: 1100px)");

  const T = {
    zh: {
      pin_show: "显示", pin_hide: "隐藏", pin_show_label: "显示提交口令", pin_hide_label: "隐藏提交口令",
      bulk_s1: "批量设置首技能", bulk_apply: "补齐未填等级", bulk_hint: "只补齐已选英雄的空等级，保留单独设置的等级。",
      number_hint: "百分比支持 8.1、8,1 和 34+34；千分位按输入时的语言解析。",
      title: "AvengersBearHuntPlanner", sub: "{alliance} 联盟 · {server} 服", langBtn: "EN", lang_aria: "Switch to English", tabs_label: "步骤",
      tab_form: "填写资料", tab_plan: "分兵方案", tab_whatif: "试算", tab_locked: "先在「填写资料」生成方案",
      s_who: "你是谁", name: "游戏名", gid: "游戏 ID", pin: "提交口令", req: "必填", opt: "选填",
      pin_help: "口令用来防冒名：第一次填就设好了，之后用这个游戏名或 ID 提交都要填同一个（4～12 位数字或字母，忘了找管理员重置）。",
      s_troops: "兵力和出征", troops_legend: "兵力", troops_hint: "出征页每种兵右边「/」后面的总数，至少填一种。",
      inf: "盾兵", cav: "骑兵", arc: "弓兵", inf_s: "盾", cav_s: "骑", arc_s: "弓", inf_h: "盾兵英雄", cav_h: "骑兵英雄", arc_h: "弓兵英雄",
      march_legend: "出征条件", base: "不带英雄时的出征容量", base_hint: "出征页一个英雄都不放时，顶部人数「/」后面的数。",
      marches: "这次出几队", marches_opt: "{n} 队",
      self_rally: "我自己也开车（X0）", top_access: "我能进最强车",
      s_heroes: "我的英雄", all_heroes: "全选", no_heroes_btn: "全不选",
      heroes_hint: "默认全选，点卡片取消你没有的英雄。能当首位的英雄要选首技能等级：英雄 → 技能 → 远征技能第一个。",
      hc_sel: "已选 {n} / {total} 名", hc_need: "还有 {n} 名没选首技能等级", hc_done: "首技能等级都选好了",
      x0_reset: "{hero}取消了，自开队{type}英雄改回「自动」。",
      tag_lead: "可当首位", tag_unverified: "技能未核实", s1_pick: "首技能等级", s1_short: "选等级", s1_opt: "Lv{n}",
      cap_title: "英雄增加的容量（不是 80 级才要改）",
      cap_hint: "默认每名 {cap}（80 级）。不确定时，在出征页放上这名英雄，看容量涨了多少。",
      adv_title: "自开队与属性", adv_note: "选填，未填项目按管理员配置估算", adv_filled: "已填 {n} 项",
      adv_noself: "选填 · 没自己开车，只用狩猎本能",
      s_x0: "自开队英雄（X0）", x0_hint: "自己开车时三名英雄的技能都生效。「自动」会挑你较强的英雄，但不拿参加队需要的首位。",
      auto: "自动", none: "不放",
      stats_noself: "你没勾「我自己也开车」：自开队的英雄、装备、宝石、大师攻击、宠物都用不上，下面只剩所有队伍都算的狩猎本能。已填的内容会留着，重新勾上就能用。",
      s_stats: "自开队属性",
      st_rules: "集结的攻击、杀伤加成只看发起集结的人，所以这些只影响你自己开的车（X0）。不填的按管理员的数值。",
      st_tips: "鞋子默认和头盔一样，不一样再改；领主装备攻击填两件相加，可以写成 34+34；宝石选好第一颗，其余自动填成一样。",
      st_excl_hint: "已核对数值的专属：{names}。",
      st_col: "{type}英雄", st_gear: "英雄装备", helmet: "头盔", boots: "鞋子", st_rarity: "品质",
      r_blank: "不填", r_none: "没有", r_epic: "史诗（紫）", r_legend: "传说（金）", st_plus: "强化 +", st_mastery: "精通 Lv",
      st_excl: "专属装备", excl_blank: "不填", excl_opt: "+{n}", st_lord: "领主装备攻击 %",
      st_gems: "宝石（{n} 颗）", gem_n: "第 {n} 颗", gem_blank: "—", gem_empty: "空", gem_opt: "Lv{n}", eg: "例如 {v}",
      st_global: "全兵种", st_set: "领主装备套装攻击 %", st_set_hint: "6 件稀有 3 星 = 4.5，6 件史诗 = 5，没有填 0。",
      st_master: "大师部队攻击力 %", st_master_hint: "大师 → 属性加成详情 → 部队攻击力合计。",
      st_hunt: "维拉「狩猎本能」", st_hunt_hint: "所有队伍都算。", st_gaze: "宠物「恐怖凝视」", st_gaze_hint: "「恐怖咆哮」只在急袭时生效，不用填。",
      lv_blank: "不填", lv_opt: "Lv{n}（{p}%）",
      calc: "生成分兵方案", calculating: "正在计算…（约 3 秒）",
      sb_dirty: "资料改过了，重新生成后方案才会更新。",
      sb_err: "还有 {n} 处要改", sb_goto: "查看",
      e_sum: "还有 {n} 处要改：", e_name: "请填写游戏名。", e_req: "必填", e_gid: "只能填数字。", e_pin: "要 4～12 位数字或字母。",
      e_troops: "至少填一种兵的数量。", e_int: "要填整数，例如 {v}。", e_base: "请填写不带英雄时的出征容量。",
      e_s1: "还有 {n} 名可当首位的英雄没选首技能等级：{names}。没有的英雄点卡片取消。", e_s1_item: "{hero}：选首技能等级",
      e_range: "要填 {min}～{max} 的整数。", e_num: "要填数字（可以写成 34+34）。", e_cap: "容量要填整数。",
      e_network: "连不上服务器，请稍后再试。", e_server: "出错了，请稍后再试。",
      r_title: "推荐分兵方案 · {name}", r_summary: "{n} 队 · 共派 {used} 兵", r_idle: " · 闲置 {idle}",
      copy: "复制方案", copied: "已复制，可以直接粘贴到聊天里。", copy_fail: "复制失败，请截图。", edit: "调整资料",
      saved_pin: "提交口令已设置：以后用这个游戏名 / ID 提交都要填同一个口令。",
      plan_dirty: "「填写资料」里改过了，还没重新生成；下面还是上次的方案。", plan_dirty_go: "去重新生成",
      col_march: "队伍 / 去向", col_total: "合计", strongest: "最强", self_tag: "自开", lead: "首位", no_heroes: "不带英雄",
      total: "合计 {total} / 上限 {limit}", ingame: "游戏里显示 {inf}% · {cav}% · {arc}%（÷ 出征容量 {cap}）",
      expand_all: "展开全部队伍详情", collapse_all: "收起全部队伍详情", row_toggle: "{name} 的英雄和容量",
      dispatch: "每波怎么出", notes: "注意", info: "说明", tips: "在游戏里怎么设", model: "关于算法",
      warn_jump: "有 {n} 条要注意 ↓", to_whatif: "试算：多练兵、换装备会怎样 →",
      copy_head: "【打熊分兵】{name}", copy_hypo: "【试算方案：没有保存，不是推荐方案】", copy_changes: "试算改了：{list}",
      w_title: "试算", w_intro: "拖动轴看兵力、装备、宝石等变化对伤害的影响。试算不保存，也不会改「分兵方案」里的推荐方案。",
      p_dmg: "预计伤害（和推荐方案比）", p_index: "伤害指数 {v}（推荐方案 = 100）",
      st_base: "现在是推荐方案。拖动下面的轴试试。",
      st_est: "即时估算：已按新数据在浏览器里重新分兵。松手后服务器精确重算。",
      st_pending: "正在按新数据重新分兵…", st_exact: "已按新数据重新分兵（只是试算，没有保存）。", st_err: "重新分兵没成功：{msg}",
      reset: "恢复原方案",
      w_plan: "试算方案", w_plan_same: "现在和推荐方案一样。拖动轴并松手后，这里显示重新分兵的结果。",
      w_plan_wait: "正在重新分兵…", w_plan_hypo: "试算方案（没有保存）：数字下面是和推荐方案比的变化。",
      w_plan_stale: "下面是上一次重算的结果；松手后会更新。", w_copy: "复制试算方案",
      p_shares: "各队贡献（估算）",
      g_troops: "兵力", g_hero: "自开队 · 英雄装备", g_lord: "自开队 · 领主装备和宝石", g_master: "大师和宠物",
      x0_coef: "自开队系数：盾 {a} · 骑 {b} · 弓 {c}（管理员 = 1）",
      sl_plus: "{hero} 头盔、鞋子强化", sl_excl: "{hero} 专属装备", sl_excl_ref: "未填（按管理员）",
      sl_gems: "{type}宝石整体升降", sl_gems_v: "{d} 级 · 杀伤 {a}% → {b}%",
      sl_lord: "{type}领主装备攻击", sl_master: "大师部队攻击", sl_hunt: "狩猎本能（伤害积分）", sl_gaze: "恐怖凝视（敌方生命）",
      no_excl: "{hero}的专属还没核对，没法拖。",
      p_noself: "你没自己开车：装备、宝石、大师攻击、宠物对你的伤害没有影响（集结只看发起人的属性）。",
      p_note: "伤害是模型估算：车头强弱、属性换算都是估计值，看涨跌和大概幅度就好。自开队英雄自己的技能还没算进伤害。",
      cv_title: "伤害曲线",
      cv_formula: "伤害公式：每队伤害 = 车头倍率 × Σ兵种（兵种系数 × 属性系数 × 兵数^α），α 按 0.5 和 1 两种假设取稳健平均。",
      cv_axes: "纵轴：伤害指数（推荐方案 = 100）　横轴：这一种兵的总数",
      cv_now: "圆点 = 现在（{v}）", cv_ghost: "虚线 = 推荐方案时", cv_ref: "灰线 = 100",
      cv_tip_x: "{n} 兵时（其余不变）",
      cv_marg: "再多练 1 万兵，伤害指数：{list}。", cv_marg_best: "按模型，多练{type}最划算。",
      cv_marg_flat: "再多练兵，估算伤害基本不变：多的兵派不出去，也换不下更弱的兵。",
      cv_break: "线断开的地方：兵多到每队都能放够联盟推荐的 {n}，从这里起按推荐下限分兵，伤害估算会往下跳一截（联盟规则，不是算错）。",
      cv_hint: "每条线：只改这一种兵的总数、其他兵力和属性不变，每个点都重新分兵后的伤害。往右越来越平 = 每多一兵加的伤害越来越少；容量满了以后，多练强的兵会换下弱的兵，所以还会慢慢涨。拖兵力轴时圆点沿着自己那条线走，另外两条线跟着变。",
      cv_table: "查看数值", cv_tcol: "兵数", cv_more: "怎么看这张图",
      cv_aria: "伤害曲线。横轴是某一种兵的总数，纵轴是伤害指数（推荐方案 = 100），盾兵、骑兵、弓兵各一条线。现在的伤害指数 {v}。",
      fb_title: "意见和建议", fb_hint: "哪里不好用、哪里算得不对、想加什么功能，都可以写在这里，管理员会看到。",
      fb_name: "游戏名", fb_kind: "类型", fb_idea: "功能建议", fb_bug: "算得不对 / 出错了", fb_other: "其他",
      fb_text: "内容", fb_ph: "例如：希望能……／X2 的兵数好像不对……", fb_count: "{n} / {max} 字",
      fb_send: "提交意见", fb_sending: "正在提交…", fb_ok: "已收到，谢谢！管理员会看到你的意见。", fb_e_short: "请至少写 2 个字。",
    },
    en: {
      pin_show: "Show", pin_hide: "Hide", pin_show_label: "Show save code", pin_hide_label: "Hide save code",
      bulk_s1: "Set first skills together", bulk_apply: "Fill missing levels", bulk_hint: "Only fills selected heroes with no level set. Existing levels are kept.",
      number_hint: "Percentages accept 8.1, 8,1 and 34+34; grouping follows the language used when entering the value.",
      title: "AvengersBearHuntPlanner", sub: "{alliance} alliance · server {server}", langBtn: "中文", lang_aria: "切换到中文", tabs_label: "Steps",
      tab_form: "Your info", tab_plan: "March plan", tab_whatif: "What-if", tab_locked: "Generate a plan under “Your info” first",
      s_who: "About you", name: "Game name", gid: "Game ID", pin: "Save code", req: "Required", opt: "Optional",
      pin_help: "Protects your data from impersonation: the first code you enter is set, and every later save with this name or ID needs the same code (4–12 letters or digits; ask the admin to reset a forgotten code).",
      s_troops: "Troops & marches", troops_legend: "Troops", troops_hint: "The total after “/” next to each troop type on the march screen. Enter at least one.",
      inf: "Infantry", cav: "Cavalry", arc: "Archers", inf_s: "Inf", cav_s: "Cav", arc_s: "Arc",
      inf_h: "Infantry heroes", cav_h: "Cavalry heroes", arc_h: "Archer heroes",
      march_legend: "March settings", base: "March capacity without heroes",
      base_hint: "On the march screen with no heroes placed, the number after “/” at the top.",
      marches: "How many marches", marches_opt: "{n} marches",
      self_rally: "I start my own rally (X0)", top_access: "I can get into the strongest rally",
      s_heroes: "My heroes", all_heroes: "Select all", no_heroes_btn: "Clear all",
      heroes_hint: "All heroes start selected; tap a card to remove a hero you don't have. Heroes that can lead also need their first skill level: Hero → Skills → first expedition skill.",
      hc_sel: "{n} / {total} selected", hc_need: "{n} still need a first skill level", hc_done: "All first skill levels set",
      x0_reset: "{hero} was removed, so your rally's {type} hero is back to “Auto”.",
      tag_lead: "Can lead", tag_unverified: "Skill unverified", s1_pick: "1st skill level", s1_short: "Level", s1_opt: "Lv{n}",
      cap_title: "Capacity each hero adds (only change if not level 80)",
      cap_hint: "Default {cap} per hero (level 80). If unsure, put the hero on the march screen and see how much the capacity goes up.",
      adv_title: "Your rally & stats", adv_note: "Optional; blanks use the admin's values", adv_filled: "{n} filled",
      adv_noself: "Optional · no own rally, only Hunting Instinct counts",
      s_x0: "Heroes for your own rally (X0)",
      x0_hint: "In your own rally all three heroes' skills apply. “Auto” picks your stronger heroes without taking leads your joining marches need.",
      auto: "Auto", none: "None",
      stats_noself: "“I start my own rally” is unchecked, so your rally heroes, gear, gems, master attack and pets don't apply. Only Hunting Instinct (counts for all marches) is left below. What you entered is kept for when you check it again.",
      s_stats: "Your rally's stats",
      st_rules: "A rally uses the attack and lethality bonuses of the player who starts it, so these only affect the rally you start (X0). Blanks use the admin's values.",
      st_tips: "Boots copy the helmet until you change them; lord gear attack is the two pieces added up (you can type 34+34); after the first gem, the rest copy it.",
      st_excl_hint: "Exclusive values verified for: {names}.",
      st_col: "{type} hero", st_gear: "Hero gear", helmet: "Helmet", boots: "Boots", st_rarity: "Quality",
      r_blank: "Blank", r_none: "None", r_epic: "Epic (purple)", r_legend: "Legendary (gold)", st_plus: "Enhance +", st_mastery: "Mastery Lv",
      st_excl: "Exclusive gear", excl_blank: "Blank", excl_opt: "+{n}", st_lord: "Lord gear attack %",
      st_gems: "Gems ({n})", gem_n: "Gem {n}", gem_blank: "—", gem_empty: "Empty", gem_opt: "Lv{n}", eg: "e.g. {v}",
      st_global: "All troop types", st_set: "Lord gear set attack %", st_set_hint: "6 rare 3★ = 4.5, 6 epic = 5; 0 if none.",
      st_master: "Master troop attack %", st_master_hint: "Masters → stat bonus details → total troop attack.",
      st_hunt: "Vera's Hunting Instinct", st_hunt_hint: "Counts for all marches.", st_gaze: "Pet gaze skill", st_gaze_hint: "The roar skill only works in raids, so it isn't asked.",
      lv_blank: "Blank", lv_opt: "Lv{n} ({p}%)",
      calc: "Generate plan", calculating: "Calculating… (about 3 seconds)",
      sb_dirty: "You changed your info; generate again to update the plan.", sb_err: "{n} to fix", sb_goto: "Show",
      e_sum: "{n} to fix:", e_name: "Please enter your game name.", e_req: "required", e_gid: "Digits only.", e_pin: "Use 4–12 letters or digits.",
      e_troops: "Enter at least one troop count.", e_int: "Enter a whole number, e.g. {v}.", e_base: "Please enter your march capacity without heroes.",
      e_s1: "{n} lead-capable heroes still need a first skill level: {names}. Tap a hero to remove it if you don't have it.",
      e_s1_item: "{hero}: pick the first skill level",
      e_range: "Enter a whole number from {min} to {max}.", e_num: "Enter a number (you can type 34+34).", e_cap: "Capacity must be a whole number.",
      e_network: "Can't reach the server; please try again later.", e_server: "Something went wrong; please try again later.",
      r_title: "Recommended plan · {name}", r_summary: "{n} marches · {used} troops sent", r_idle: " · {idle} idle",
      copy: "Copy plan", copied: "Copied — paste it into chat.", copy_fail: "Copy failed; please take a screenshot.", edit: "Edit info",
      saved_pin: "Your save code is set: later submissions with this name / ID need the same code.",
      plan_dirty: "You changed “Your info” but haven't generated again; this is still the previous plan.", plan_dirty_go: "Generate again",
      col_march: "March / where", col_total: "Total", strongest: "Strongest", self_tag: "Own", lead: "Lead", no_heroes: "No heroes",
      total: "Total {total} / max {limit}", ingame: "In game: {inf}% · {cav}% · {arc}% (of march capacity {cap})",
      expand_all: "Show all march details", collapse_all: "Hide all march details", row_toggle: "{name}: heroes and capacity",
      dispatch: "Each wave", notes: "Check these", info: "Notes", tips: "Setting it up in game", model: "About the model",
      warn_jump: "{n} to check ↓", to_whatif: "What-if: more troops or better gear →",
      copy_head: "[Bear hunt plan] {name}", copy_hypo: "[What-if plan: not saved, not the recommended plan]", copy_changes: "What-if changes: {list}",
      w_title: "What-if", w_intro: "Drag the sliders to see how troops, gear, gems and more change your damage. Trials aren't saved and don't change the recommended plan.",
      p_dmg: "Estimated damage (vs. recommended plan)", p_index: "Damage index {v} (recommended plan = 100)",
      st_base: "Showing the recommended plan. Try dragging a slider.",
      st_est: "Instant estimate: re-planned in your browser with the new numbers. Release for the server's exact re-plan.",
      st_pending: "Re-planning with the new numbers…", st_exact: "Re-planned with the new numbers (a trial only, not saved).",
      st_err: "Re-planning failed: {msg}", reset: "Back to the recommended plan",
      w_plan: "What-if plan", w_plan_same: "Same as the recommended plan. Drag a slider and release to see the re-planned marches here.",
      w_plan_wait: "Re-planning…", w_plan_hypo: "What-if plan (not saved): the change vs. the recommended plan is under each number.",
      w_plan_stale: "This is the previous re-plan; release a slider to update.", w_copy: "Copy what-if plan",
      p_shares: "Share of damage by march (estimate)",
      g_troops: "Troops", g_hero: "Your rally · hero gear", g_lord: "Your rally · lord gear & gems", g_master: "Masters & pet",
      x0_coef: "Your rally factor: inf {a} · cav {b} · arc {c} (admin = 1)",
      sl_plus: "{hero} helmet & boots enhance", sl_excl: "{hero} exclusive gear", sl_excl_ref: "Blank (admin's value)",
      sl_gems: "{type} gems, all up/down", sl_gems_v: "{d} lv · lethality {a}% → {b}%",
      sl_lord: "{type} lord gear attack", sl_master: "Master troop attack", sl_hunt: "Hunting Instinct (damage points)", sl_gaze: "Pet gaze (enemy health)",
      no_excl: "{hero}'s exclusive gear isn't verified yet, so it has no slider.",
      p_noself: "You're not starting a rally: gear, gems, master attack and pets don't affect your damage (a rally uses the starter's stats).",
      p_note: "Damage is a model estimate: rally strengths and stat conversions are estimates, so read it for direction and rough size. Your rally heroes' own skills aren't modeled yet.",
      cv_title: "Damage curve",
      cv_formula: "Formula: damage per march = rally multiplier × Σ troop types (type factor × stats factor × troops^α), averaging the α = 0.5 and α = 1 assumptions.",
      cv_axes: "Up: damage index (recommended plan = 100)   Across: total of that troop type",
      cv_now: "Dot = now ({v})", cv_ghost: "Dashed = recommended plan", cv_ref: "Gray line = 100",
      cv_tip_x: "At {n} troops (rest unchanged)",
      cv_marg: "10,000 more troops, damage index: {list}.", cv_marg_best: "By the model, training more {type} pays off most.",
      cv_marg_flat: "More troops barely change the estimate: they can't be sent and don't replace weaker troops.",
      cv_break: "Where a line breaks: from there on you have enough troops for every march to reach the alliance's recommended {n}, so that minimum applies and the estimate drops a step (an alliance rule, not an error).",
      cv_hint: "Each line: the damage if only that troop type's total changes, everything else stays the same, and the marches are re-planned at every point. Flatter to the right = each extra troop adds less; once capacity is full, stronger troops replace weaker ones, so it still rises slowly. Drag a troop slider and its dot moves along its line while the other two lines shift.",
      cv_table: "Show values", cv_tcol: "Troops", cv_more: "How to read this chart",
      cv_aria: "Damage curve. Across: total of one troop type; up: damage index (recommended plan = 100). One line each for infantry, cavalry and archers. Current damage index {v}.",
      fb_title: "Feedback & suggestions", fb_hint: "Tell us what's hard to use, what looks wrong, or what you'd like added. The admin will read it.",
      fb_name: "Game name", fb_kind: "Type", fb_idea: "Suggestion", fb_bug: "Something's wrong", fb_other: "Other",
      fb_text: "Message", fb_ph: "e.g. I'd like… / X2's troops look wrong…", fb_count: "{n} / {max}",
      fb_send: "Send feedback", fb_sending: "Sending…", fb_ok: "Received, thank you! The admin will see your feedback.", fb_e_short: "Please write at least 2 characters.",
    },
  };

  const I18N = window.BearI18n;
  const NI = window.BearNumbers;
  Object.assign(T, I18N.ui);
  T.zh.language = "语言";
  T.en.language = "Language";
  let lang = I18N.detect(navigator.languages || [navigator.language]);
  let meta = null;
  // Profile state, held in memory only.
  let owned = {};                                   // id -> { s1: "", cap: "" }
  let x0 = { inf: "auto", cav: "auto", arc: "auto" };
  let statsIn = emptyStats();
  const numberLocales = {};  // Remember the input language across UI language changes.
  const gearLinked = { inf: true, cav: true, arc: true };   // Boots follow the helmet until edited independently.
  const s1Missing = new Set();                      // Heroes missing a first-skill level at the last validation.
  let errList = [];                                 // [{ id, text }]
  let errSeq = 0, srvErr = "", x0Msg = null;
  let srvErrSource = null, errMsgSource = null, fbNotice = null;
  let dirty = false;                                // Inputs changed after generating the plan.
  let tab = "form";
  // Recommended plan and What-if state.
  let base = null;         // { payload, result, d0, sv, A }
  let saveInfo = null;     // Save status returned by the server.
  let exact = null;        // Latest server plan { result, sv, inv, eff, A }; the recommendation until What-if replanning.
  let cur = null;          // Current slider values { sv, inv, eff }.
  let mode = "base";       // base | estimate | pending | exact | error
  let errMsg = "";
  let seq = 0, timer = null, ctrl = null, lastPlan = null, estMemo = null;
  const cache = new Map();  // Slider JSON -> server result; reuse previously calculated positions.
  const openRows = new Set(), wiRows = new Set();
  let wiBuilt = false, sliders = [];
  // Damage curves.
  let cvY = null, cvState = null, cvTimer = 0, cvLast = 0, cvHoverPx = null;
  const cvCache = new Map();
  const cvRO = typeof ResizeObserver === "function" ? new ResizeObserver(() => scheduleCurve()) : null;
  const FB_MAX = 1000;
  let fbNameTouched = false;

  const $ = (s) => document.querySelector(s);
  const byId = (id) => document.getElementById(id);
  const numberLocale = () => ({ zh: "zh-CN", en: "en-US", es: "es-ES", id: "id-ID", de: "de-DE", ru: "ru-RU" }[lang]);
  const fmt = (n) => Math.round(Number(n || 0)).toLocaleString(numberLocale());
  const digits = (v) => NI.integer(v) ?? String(v ?? "").normalize("NFKC").trim();
  const L = (o) => I18N.message(o, lang);
  // Use verified English hero names for non-Chinese locales; don't invent game names.
  const hname = (h) => I18N.heroName(h, lang);
  const pct = (v) => Number(v).toLocaleString(numberLocale(), { maximumFractionDigits: 2, useGrouping: false });
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const sgn = (n, f) => (n > 0 ? "+" + f(n) : n < 0 ? "−" + f(-n) : "±0");
  const paren = (s) => (lang === "zh" ? "（" + s + "）" : " (" + s + ")");
  const listJoin = (arr) => arr.join(lang === "zh" ? "、" : ", ");
  const enh = (p) => !!p && (p.rarity === "epic" || p.rarity === "legend");
  const colon = () => (lang === "zh" ? "：" : ": ");

  function t(key, vars) {
    let s = (T[lang] && T[lang][key]) || T.zh[key] || key;
    for (const k in vars || {}) s = s.split("{" + k + "}").join(String(vars[k]));
    return s;
  }

  const labelMessage = (key) => Object.fromEntries(Object.entries(T).map(([code, dict]) => [code, dict[key]]));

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

  function select(opts, value, onchange, attrs) {
    const s = el("select", Object.assign({ onchange: (e) => onchange(e.target.value, e.target) }, attrs || {}));
    for (const [v, label] of opts) s.append(el("option", { value: v, text: label }));
    s.value = value;
    return s;
  }

  // Field builder: label above control, with optional help.
  function fld(id, label, control, hint, cls) {
    control.id = id;
    const kids = [el("label", { for: id }, label), control];
    if (hint) {
      const hid = id + "-hint";
      kids.push(el("p", { class: "help", id: hid, text: hint }));
      control.setAttribute("aria-describedby", hid);
    }
    return el("div", { class: "fld" + (cls ? " " + cls : ""), "data-f": id }, kids);
  }

  // ---------- Static copy and language
  function applyLang() {
    document.documentElement.lang = lang;
    document.title = t("title");
    document.querySelectorAll("[data-i18n]").forEach((n) => { n.textContent = t(n.dataset.i18n); });
    $("#tabs").setAttribute("aria-label", t("tabs_label"));
    const lb = $("#languageSelect");
    lb.value = lang;
    lb.setAttribute("aria-label", t("language"));
    $("#base").placeholder = fmt(86000);   // Format example numbers for the selected locale too.
    updatePinToggle();
    const bulk = $("#bulkS1"), bulkLevel = bulk.value;
    bulk.textContent = "";
    bulk.append(el("option", { value: "", text: t("s1_short") }));
    for (let n = 5; n >= 1; n--) bulk.append(el("option", { value: n, text: t("s1_opt", { n }) }));
    bulk.value = bulkLevel;
    if (srvErrSource) srvErr = L(srvErrSource);
    if (errMsgSource) errMsg = L(errMsgSource);
    updateTabs();
    if (meta) {
      $("#allianceLine").textContent = t("sub", { alliance: meta.alliance, server: meta.server });
      $("#topLabel").textContent = t("top_access");
      $("#capHint").textContent = t("cap_hint", { cap: fmt(meta.default_hero_capacity) });
      fillMarches();
      renderHeroes();
      renderCaps();
      renderAdvanced();
      relabelErrors();
    }
    fillFeedback();
    if (fbNotice) fbMessage(fbNotice.message, fbNotice.ok);
    if ($("#go").disabled) $("#go").textContent = t("calculating");
    if ($("#fbGo").disabled) $("#fbGo").textContent = t("fb_sending");
    if (srvErr) renderErrSum();
    updateSubmitStatus();
    if (base) {
      renderPlan();
      if (wiBuilt) buildWhatif();
    }
  }

  function fillMarches() {
    const sel = $("#marches");
    const keep = sel.value || "6";
    sel.textContent = "";
    for (let n = 1; n <= meta.max_marches; n++) sel.append(el("option", { value: n, text: t("marches_opt", { n }) }));
    sel.value = Math.min(Number(keep) || 6, meta.max_marches);
  }

  // ---------- Tabs
  const TABS = ["form", "plan", "whatif"];

  function updateTabs() {
    for (const n of TABS) {
      const b = byId("tab-" + n);
      const locked = n !== "form" && !base;
      b.setAttribute("aria-disabled", String(locked));
      if (locked) b.title = t("tab_locked"); else b.removeAttribute("title");
    }
  }

  function setTab(name, focusTab) {
    if (name !== "form" && !base) return;
    tab = name;
    for (const n of TABS) {
      const on = n === name;
      const b = byId("tab-" + n);
      b.setAttribute("aria-selected", String(on));
      b.tabIndex = on ? 0 : -1;
      byId("view-" + n).hidden = !on;
    }
    if (name === "whatif") {
      if (!wiBuilt) buildWhatif();
      scheduleCurve(true);
    }
    if (focusTab) byId("tab-" + name).focus();
    window.scrollTo(0, 0);
  }

  function initTabs() {
    $("#tabs").addEventListener("click", (e) => {
      const b = e.target.closest("[role=tab]");
      if (!b || b.getAttribute("aria-disabled") === "true") return;
      setTab(b.id.slice(4));
    });
    $("#tabs").addEventListener("keydown", (e) => {
      const curId = document.activeElement && document.activeElement.id;
      if (!curId || !curId.startsWith("tab-")) return;
      const en = TABS.filter((n) => byId("tab-" + n).getAttribute("aria-disabled") !== "true");
      let j = en.indexOf(curId.slice(4));
      if (e.key === "ArrowRight") j = (j + 1) % en.length;
      else if (e.key === "ArrowLeft") j = (j - 1 + en.length) % en.length;
      else if (e.key === "Home") j = 0;
      else if (e.key === "End") j = en.length - 1;
      else return;
      e.preventDefault();
      setTab(en[j], true);
    });
  }

  // ---------- Heroes
  function renderHeroes() {
    const box = $("#heroGroups");
    box.textContent = "";
    for (const type of TYPES) {
      const list = meta.heroes.filter((x) => x.type === type);
      box.append(el("section", { class: "hgroup", "aria-labelledby": "hg-" + type },
        el("h3", { class: "hgtitle", id: "hg-" + type },
          el("span", { class: "tmark " + type, "aria-hidden": "true" }), t(type + "_h"),
          el("span", { class: "hgcount", id: "hgc-" + type })),
        el("div", { class: "hgrid" }, list.map(heroCard))));
    }
    renderHeroCount();
  }

  function heroCard(h) {
    const on = !!owned[h.id];
    const card = el("div", { class: "hero" + (on ? " on" : ""), "data-id": h.id });
    // The full card is a toggle button; the first-skill selector sits above it.
    card.append(el("button", { type: "button", class: "pick", "aria-pressed": String(on), onclick: () => toggleHero(h.id) },
      el("span", { class: "vh", text: hname(h) })));
    card.append(el("span", { class: "av", "aria-hidden": "true" },
      el("img", { src: "/static/heroes/" + h.id + ".png", alt: "", width: 104, height: 132, loading: "lazy" }),
      el("span", { class: "ck" })));
    card.append(el("span", { class: "hn", "aria-hidden": "true", text: hname(h) }));
    const slot = el("span", { class: "slot" });
    if (h.can_lead && on) {
      const id = "s1_" + h.id;
      const s = el("select", {
        id, class: "s1" + (owned[h.id].s1 ? "" : " empty"), "aria-label": hname(h) + " · " + t("s1_pick"),
        onchange: (e) => {
          owned[h.id].s1 = e.target.value;
          e.target.classList.toggle("empty", !e.target.value);
          if (e.target.value) { s1Missing.delete(h.id); fixError(id); renderS1Error(); }
          renderHeroCount();
          markDirty();
        },
      });
      s.append(el("option", { value: "", text: t("s1_short") }));
      for (let n = 5; n >= 1; n--) s.append(el("option", { value: n, text: t("s1_opt", { n }) }));
      s.value = owned[h.id].s1 || "";
      if (s1Missing.has(h.id) && !owned[h.id].s1) {
        s.setAttribute("aria-invalid", "true");
        s.setAttribute("aria-describedby", "heroes-err");
      }
      slot.append(s);
    } else if (h.can_lead) {
      slot.append(el("span", { class: "slotnote", "aria-hidden": "true", text: t("tag_lead") }));
    } else if (h.s1.offensive === null && h.rarity !== "R") {
      slot.append(el("span", { class: "slotnote", "aria-hidden": "true", text: t("tag_unverified") }));
    }
    card.append(slot);
    return card;
  }

  function toggleHero(id) {
    if (owned[id]) { delete owned[id]; s1Missing.delete(id); fixError("s1_" + id); }
    else owned[id] = { s1: "", cap: "" };
    const h = meta.heroes.find((x) => x.id === id);
    const old = document.querySelector('.hero[data-id="' + id + '"]');
    const card = heroCard(h);
    old.replaceWith(card);
    card.querySelector(".pick").focus();
    afterHeroChange();
  }

  function setAll(on) {
    for (const h of meta.heroes) {
      if (on && !owned[h.id]) owned[h.id] = { s1: "", cap: "" };
      if (!on) delete owned[h.id];
    }
    if (!on) { s1Missing.clear(); errList = errList.filter((e) => !e.id.startsWith("s1_")); }
    renderHeroes();
    afterHeroChange();
  }

  function updateBulkState() {
    const missing = meta && meta.heroes.some(h => h.can_lead && owned[h.id] && !owned[h.id].s1);
    $("#bulkApply").setAttribute("aria-disabled", String(!missing || !$("#bulkS1").value));
  }

  function fillMissingSkills() {
    const level = $("#bulkS1").value;
    if (!/^[1-5]$/.test(level) || $("#bulkApply").getAttribute("aria-disabled") === "true") return;
    for (const h of meta.heroes) {
      if (!h.can_lead || !owned[h.id] || owned[h.id].s1) continue;
      owned[h.id].s1 = level;
      s1Missing.delete(h.id);
      fixError("s1_" + h.id);
    }
    renderHeroes();
    renderS1Error();
    renderErrSum();
    markDirty();
  }

  function updatePinToggle() {
    const visible = $("#pin").type === "text", button = $("#pinToggle");
    button.textContent = t(visible ? "pin_hide" : "pin_show");
    button.setAttribute("aria-label", t(visible ? "pin_hide_label" : "pin_show_label"));
    button.setAttribute("aria-pressed", String(visible));
  }

  // Deselecting a hero updates own-rally choices, capacities, and first-skill validation.
  function afterHeroChange() {
    x0Msg = null;
    for (const ty of TYPES) {
      const v = x0[ty];
      if (v !== "auto" && v !== "none" && !owned[v]) {
        const h = meta.heroes.find((x) => x.id === v);
        x0[ty] = "auto";
        x0Msg = { hero: h || { zh: v, en: v }, type: ty };
      }
    }
    renderHeroCount();
    renderCaps();
    renderX0($("#self_rally").checked);   // Only own-rally hero options depend on the owned-hero selection.
    updateAdvNote();
    renderS1Error();
    renderErrSum();
    markDirty();
  }

  function renderHeroCount() {
    updateBulkState();
    const all = meta.heroes.length;
    const mine = meta.heroes.filter((h) => owned[h.id]);
    const leads = mine.filter((h) => h.can_lead);
    const need = leads.filter((h) => !owned[h.id].s1).length;
    const parts = [t("hc_sel", { n: mine.length, total: all })];
    if (leads.length) parts.push(need ? t("hc_need", { n: need }) : t("hc_done"));
    const box = $("#heroCount");
    box.textContent = "";
    box.append(el("span", { class: "hc-main", text: parts[0] }));
    if (parts[1]) box.append(el("span", { class: "hc-sep", "aria-hidden": "true", text: " · " }), el("span", { class: need ? "hc-need" : "hc-done", text: parts[1] }));
    if (x0Msg) box.append(el("span", { class: "hc-x0", text: " " + t("x0_reset", { hero: hname(x0Msg.hero), type: t(x0Msg.type) }) }));
    for (const ty of TYPES) {
      const c = byId("hgc-" + ty);
      if (!c) continue;
      const list = meta.heroes.filter((h) => h.type === ty);
      c.textContent = list.filter((h) => owned[h.id]).length + "/" + list.length;
    }
  }

  function renderCaps() {
    const list = $("#capList");
    list.textContent = "";
    const mine = meta.heroes.filter((h) => owned[h.id]);
    $("#capsBox").hidden = mine.length === 0;
    for (const h of mine) {
      const id = "cap_" + h.id;
      const inp = el("input", {
        id, inputmode: "numeric", autocomplete: "off", placeholder: fmt(meta.default_hero_capacity), value: owned[h.id].cap || "",
        oninput: (e) => { owned[h.id].cap = digits(e.target.value); fixError(id); markDirty(); },
      });
      list.append(el("div", { class: "fld capfld", "data-f": id }, el("label", { for: id, text: hname(h) }), inp));
    }
  }

  // ---------- Own-rally heroes and stats (optional, collapsed initially)
  function emptyStats() {
    const s = { gear: {}, excl: {}, lord: {}, gems: {}, set: "", master: "", hunt: "", gaze: "" };
    for (const ty of TYPES) {
      s.gear[ty] = [{ rarity: "", plus: "", mastery: "" }, { rarity: "", plus: "", mastery: "" }];   // Helmet and boots.
      s.excl[ty] = "";
      s.lord[ty] = "";
      s.gems[ty] = ["", "", "", "", "", ""];
    }
    return s;
  }

  function renderAdvanced() {
    const self = $("#self_rally").checked;
    $("#noSelfNote").hidden = self;
    renderX0(self);
    renderStats(self);
    updateAdvNote();
  }

  function updateAdvNote() {
    const self = $("#self_rally").checked;
    let n = 0;
    if (self) TYPES.forEach((ty) => { if (x0[ty] !== "auto") n++; });
    for (const ty of TYPES) {
      if (self) {
        statsIn.gear[ty].forEach((p) => { if (p.rarity) n++; });
        if (statsIn.excl[ty] !== "") n++;
        if (String(statsIn.lord[ty]).trim()) n++;
        if (statsIn.gems[ty].some((x) => x !== "")) n++;
      }
    }
    for (const k of self ? ["set", "master", "hunt", "gaze"] : ["hunt"]) if (String(statsIn[k]).trim()) n++;
    $("#advNote").textContent = (self ? t("adv_note") : t("adv_noself")) + (n ? " · " + t("adv_filled", { n }) : "");
  }

  function renderX0(self) {
    const box = $("#x0Block");
    box.textContent = "";
    if (!self) return;   // Hide inactive own-rally controls while retaining their selections.
    box.append(el("h3", { class: "subtitle", text: t("s_x0") }), el("p", { class: "help", text: t("x0_hint") }));
    const grid = el("div", { class: "grid three" });
    for (const type of TYPES) {
      const opts = [["auto", t("auto")], ["none", t("none")]];
      for (const h of meta.heroes.filter((x) => x.type === type && owned[x.id])) opts.push([h.id, hname(h)]);
      const sel = select(opts, x0[type], (v) => { x0[type] = v; x0Msg = null; renderHeroCount(); updateAdvNote(); markDirty(); });
      grid.append(fld("x0_" + type, [el("span", { class: "tmark " + type, "aria-hidden": "true" }), t(type + "_h")], sel, null, "tfld " + type));
    }
    box.append(grid);
  }

  function textInput(value, oninput, attrs) {
    return el("input", Object.assign({ value, inputmode: "decimal", autocomplete: "off", oninput: (e) => oninput(e.target.value, e.target) }, attrs || {}));
  }

  function renderStats(self) {
    const box = $("#statsForm");
    box.textContent = "";
    const ms = meta.stats;
    if (self) {
      const exclNames = listJoin(meta.heroes.filter((h) => h.excl).map(hname));
      box.append(el("h3", { class: "subtitle", text: t("s_stats") }));
      box.append(el("ul", { class: "helplist" }, [t("st_rules"), t("st_tips"), t("number_hint"), t("st_excl_hint", { names: exclNames })].map((x) => el("li", { text: x }))));
      const cols = el("div", { class: "statcols" });
      for (const ty of TYPES) cols.append(statCol(ty, ms));
      box.append(cols);
    }
    const lvOpts = (arr) => [["", t("lv_blank")]].concat(arr.map((p, n) => [String(n), t("lv_opt", { n, p })]));
    const glob = el("div", { class: "statglobal" });
    if (self) glob.append(el("h3", { class: "subtitle", text: t("st_global") }));
    const grid = el("div", { class: "grid four" });
    const touch = (k) => (v, node) => { statsIn[k] = v; numberLocales[k] = lang; fixError(node.id); updateAdvNote(); markDirty(); };
    if (self) {
      grid.append(fld("st_set", t("st_set"), textInput(statsIn.set, touch("set"), { placeholder: t("eg", { v: pct(4.5) }) }), t("st_set_hint")));
      grid.append(fld("st_master", t("st_master"), textInput(statsIn.master, touch("master"), { placeholder: t("eg", { v: pct(8.1) }) }), t("st_master_hint")));
    }
    grid.append(fld("st_hunt", t("st_hunt"), select(lvOpts(ms.hunt_pct), statsIn.hunt, (v, n) => touch("hunt")(v, n)), t("st_hunt_hint")));
    if (self) grid.append(fld("st_gaze", t("st_gaze"), select(lvOpts(ms.gaze_pct), statsIn.gaze, (v, n) => touch("gaze")(v, n)), t("st_gaze_hint")));
    glob.append(grid);
    box.append(glob);
  }

  function statCol(ty, ms) {
    const col = el("section", { class: "statcol", "aria-labelledby": "sc-" + ty });
    col.append(el("h4", { class: "sctitle", id: "sc-" + ty }, el("span", { class: "tmark " + ty, "aria-hidden": "true" }), t("st_col", { type: t(ty) })));
    // One row per gear piece: rarity, enhancement, and mastery.
    const gear = el("div", { class: "gear", role: "group", "aria-labelledby": "gl-" + ty, id: "gear_" + ty });
    gear.append(el("div", { class: "gearlabel", id: "gl-" + ty, text: t("st_gear") }));
    gear.append(el("div", { class: "gearhead", "aria-hidden": "true" },
      el("span"), el("span", { text: t("st_rarity") }), el("span", { text: t("st_plus") }), el("span", { text: t("st_mastery") })));
    const ctl = [];
    const rarOpts = [["", t("r_blank")], ["none", t("r_none")], ["epic", t("r_epic")], ["legend", t("r_legend")]];
    [0, 1].forEach((k) => {
      const g = statsIn.gear[ty][k];
      const part = t(k ? "boots" : "helmet");
      const idp = "g_" + ty + "_" + k;
      const sync = () => {
        c.plus.disabled = !enh(g);
        c.mast.disabled = g.rarity !== "legend";
      };
      const edited = () => {
        if (k === 1) gearLinked[ty] = false;
        else if (gearLinked[ty]) {   // Boots follow the helmet until edited independently.
          Object.assign(statsIn.gear[ty][1], g);
          const b = ctl[1];
          if (b) { b.rar.value = g.rarity; b.plus.value = g.plus; b.mast.value = g.mastery; b.sync(); }
        }
        updateAdvNote();
        markDirty();
      };
      const c = {};
      c.rar = select(rarOpts, g.rarity, (v) => { g.rarity = v; sync(); edited(); },
        { id: idp + "_r", "aria-label": t(ty) + " " + part + " · " + t("st_rarity") });
      c.plus = el("input", { id: idp + "_p", inputmode: "numeric", autocomplete: "off", value: g.plus, "aria-label": t(ty) + " " + part + " · " + t("st_plus"),
        oninput: (e) => { g.plus = digits(e.target.value); fixError(e.target.id); edited(); } });
      c.mast = el("input", { id: idp + "_m", inputmode: "numeric", autocomplete: "off", value: g.mastery, "aria-label": t(ty) + " " + part + " · " + t("st_mastery"),
        oninput: (e) => { g.mastery = digits(e.target.value); fixError(e.target.id); edited(); } });
      c.sync = sync;
      ctl.push(c);
      sync();
      gear.append(el("div", { class: "gearrow" }, el("span", { class: "gname", "aria-hidden": "true", text: part }), c.rar,
        el("label", { class: "gearfield" }, el("span", { text: t("st_plus") }), c.plus),
        el("label", { class: "gearfield" }, el("span", { text: t("st_mastery") }), c.mast)));
    });
    col.append(gear);
    const exOpts = [["", t("excl_blank")]];
    for (let n = 0; n <= ms.excl_max; n++) exOpts.push([String(n), t("excl_opt", { n })]);
    col.append(fld("excl_" + ty, t("st_excl"), select(exOpts, statsIn.excl[ty], (v) => { statsIn.excl[ty] = v; updateAdvNote(); markDirty(); })));
    col.append(fld("lord_" + ty, t("st_lord"), textInput(statsIn.lord[ty], (v, n) => { statsIn.lord[ty] = v; numberLocales["lord_" + ty] = lang; fixError(n.id); updateAdvNote(); markDirty(); },
      { placeholder: t("eg", { v: "34+34" }) })));
    const gemOpts = [["", t("gem_blank")], ["0", t("gem_empty")]];
    for (let n = 1; n <= ms.gem_levels; n++) gemOpts.push([String(n), t("gem_opt", { n })]);
    const gemBox = el("div", { class: "gems" });
    const gemSel = [];
    statsIn.gems[ty].forEach((v, k) => {
      const s = select(gemOpts, v, (val) => {
        const arr = statsIn.gems[ty];
        const others = arr.filter((_, j) => j !== k);
        arr[k] = val;
        if (val !== "" && others.every((x) => x === "")) {  // Selecting the first gem fills the others only when all are empty.
          arr.forEach((_, j) => { arr[j] = val; gemSel[j].value = val; });
        }
        updateAdvNote();
        markDirty();
      }, { id: "gem_" + ty + "_" + k, "aria-label": t(ty) + " · " + t("gem_n", { n: k + 1 }) });
      gemSel.push(s);
      gemBox.append(s);
    });
    col.append(el("fieldset", { class: "gemset" }, el("legend", { text: t("st_gems", { n: ms.gems_per_type }) }), gemBox));
    return col;
  }

  // "34+34" -> 68; empty -> ""; invalid -> NaN.
  function sumText(v, code = lang) {
    return NI.sum(v, code);
  }

  // ---------- Field errors and linked summary; preserve all inputs
  function descAdd(ctl, id) {
    const ids = (ctl.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean);
    if (!ids.includes(id)) ids.push(id);
    ctl.setAttribute("aria-describedby", ids.join(" "));
  }
  function descRemove(ctl, id) {
    const ids = (ctl.getAttribute("aria-describedby") || "").split(/\s+/).filter((x) => x && x !== id);
    if (ids.length) ctl.setAttribute("aria-describedby", ids.join(" ")); else ctl.removeAttribute("aria-describedby");
  }

  // holder is the error-message container, defaulting to the control's field.
  function addErr(id, msg, sumText_, holder) {
    const ctl = byId(id);
    errList.push({ id, text: sumText_ || msg, msg });
    if (!ctl) return;
    ctl.setAttribute("aria-invalid", "true");
    holder = holder || ctl.closest(".fld") || ctl.parentNode;
    let p = holder.querySelector(":scope > .ferr.dyn");
    if (!p) {
      p = el("p", { class: "ferr dyn", id: "ferr" + (++errSeq) });
      holder.append(p);
    }
    p.dataset.for = ((p.dataset.for || "") + " " + id).trim();
    if (!p.textContent.includes(msg)) p.textContent = p.textContent ? p.textContent + " " + msg : msg;
    descAdd(ctl, p.id);
  }

  function clearErrs() {
    document.querySelectorAll(".ferr.dyn").forEach((p) => {
      (p.dataset.for || "").split(" ").forEach((id) => { const c = byId(id); if (c) descRemove(c, p.id); });
      p.remove();
    });
    document.querySelectorAll("#form [aria-invalid='true']").forEach((c) => c.removeAttribute("aria-invalid"));
    errList = [];
    srvErr = "";
    srvErrSource = null;
    s1Missing.clear();
    renderS1Error();
    document.querySelectorAll("select.s1").forEach((s) => { s.removeAttribute("aria-invalid"); descRemove(s, "heroes-err"); });
  }

  // Clear a field's existing error as soon as it is edited.
  function fixError(id) {
    if (!errList.some((e) => e.id === id)) return;
    errList = errList.filter((e) => e.id !== id);
    const ctl = byId(id);
    if (ctl) ctl.removeAttribute("aria-invalid");
    document.querySelectorAll(".ferr.dyn").forEach((p) => {
      const ids = (p.dataset.for || "").split(" ").filter(Boolean);
      if (!ids.includes(id)) return;
      if (ctl) descRemove(ctl, p.id);
      const rest = ids.filter((x) => x !== id && errList.some((e) => e.id === x));
      if (!rest.length) p.remove();
      else {
        p.dataset.for = rest.join(" ");
        p.textContent = Array.from(new Set(errList.filter((e) => rest.includes(e.id)).map((e) => e.msg))).join(" ");
      }
    });
    renderErrSum();
  }

  function renderS1Error() {
    const p = $("#heroes-err");
    const miss = meta ? meta.heroes.filter((h) => s1Missing.has(h.id) && owned[h.id] && !owned[h.id].s1) : [];
    p.hidden = !miss.length;
    p.textContent = miss.length ? t("e_s1", { n: miss.length, names: listJoin(miss.map(hname)) }) : "";
  }

  // Refresh existing errors after language/render changes without moving focus or adding new errors.
  function relabelErrors() {
    if (!errList.length || srvErr) return;
    const keep = new Set(errList.map((e) => e.id));
    collect(false);
    for (const e of errList.slice()) {
      if (keep.has(e.id)) continue;
      if (e.id.startsWith("s1_")) {
        s1Missing.delete(e.id.slice(3));
        const sel = byId(e.id);
        if (sel) descRemove(sel, "heroes-err");
      }
      fixError(e.id);
    }
    renderS1Error();
  }

  function renderErrSum() {
    const box = $("#errSum");
    const list = $("#errList");
    list.textContent = "";
    const items = errList.filter((e) => byId(e.id));
    if (srvErr) list.append(el("li", { text: srvErr }));
    for (const e of items) {
      list.append(el("li", {}, el("button", { type: "button", class: "linkbtn", text: e.text, onclick: () => focusField(e.id) })));
    }
    const n = items.length + (srvErr ? 1 : 0);
    box.hidden = n === 0;
    $("#errSumTitle").textContent = items.length ? t("e_sum", { n }) : "";
    if (!srvErr) box.removeAttribute("role");
    updateSubmitStatus();
  }

  function focusField(id) {
    const c = byId(id);
    if (!c) return;
    for (let d = c.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;
    c.focus({ preventScroll: true });
    c.scrollIntoView({ block: "center", behavior: "smooth" });
  }

  function updateSubmitStatus() {
    const st = $("#sbStatus");
    if (!st) return;
    st.textContent = "";
    const n = errList.filter((e) => byId(e.id)).length;
    st.className = "sbstatus" + (n || srvErr ? " bad" : dirty && base ? " dirty" : "");
    if (n) {
      st.append(el("span", { text: t("sb_err", { n }) + " " }),
        el("button", { type: "button", class: "linkbtn", text: t("sb_goto"), onclick: () => { const b = $("#errSum"); b.scrollIntoView({ block: "center", behavior: "smooth" }); b.focus({ preventScroll: true }); } }));
    } else if (srvErr) {
      st.textContent = srvErr;   // Server/network failures have no field to fix; show their reason directly.
    } else if (dirty && base) {
      st.textContent = t("sb_dirty");
    }
    st.hidden = !st.textContent;
  }

  function markDirty() {
    if (!base || dirty) return;
    dirty = true;
    updateSubmitStatus();
    const pd = byId("planDirty");
    if (pd) pd.hidden = false;
  }

  // ---------- Collect, validate, and submit
  // focus=true moves focus to the first invalid field.
  function collect(focus) {
    clearErrs();
    const name = $("#name").value.trim();
    if (!name) addErr("name", t("e_name"), t("name") + colon() + t("e_req"));
    const gid = digits($("#gid").value);
    if (gid && !/^\d{1,20}$/.test(gid)) addErr("gid", t("e_gid"), t("gid") + colon() + t("e_gid"));
    const pin = $("#pin").value.normalize("NFKC").trim();
    if (pin && !/^[0-9A-Za-z]{4,12}$/.test(pin)) addErr("pin", t("e_pin"), t("pin") + colon() + t("e_pin"));
    const inv = {};
    let anyTroop = false, badTroop = false;
    for (const ty of TYPES) {
      const d = digits($("#inv_" + ty).value);
      if (d && !/^\d+$/.test(d)) { addErr("inv_" + ty, t("e_int", { v: "214,678" }), t(ty) + colon() + t("e_int", { v: "214,678" })); badTroop = true; }
      inv[ty] = d || "0";
      if (/^\d+$/.test(d) && Number(d) > 0) anyTroop = true;
    }
    if (!anyTroop && !badTroop) addErr("inv_inf", t("e_troops"), t("troops_legend") + colon() + t("e_troops"), $("#troopSet"));
    const baseCap = digits($("#base").value);
    if (!baseCap) addErr("base", t("e_base"), t("base") + colon() + t("e_req"));
    else if (!/^\d+$/.test(baseCap)) addErr("base", t("e_int", { v: fmt(86000) }), t("base") + colon() + t("e_int", { v: fmt(86000) }));
    const heroes = {};
    const mine = meta.heroes.filter((h) => owned[h.id]);
    for (const h of mine) {   // Validate skill selectors before collapsed capacities to match page order.
      if (!h.can_lead || owned[h.id].s1) continue;
      s1Missing.add(h.id);
      errList.push({ id: "s1_" + h.id, text: t("e_s1_item", { hero: hname(h) }), msg: "" });
      const s = byId("s1_" + h.id);
      if (s) { s.setAttribute("aria-invalid", "true"); descAdd(s, "heroes-err"); }
    }
    for (const h of mine) {
      const cap = owned[h.id].cap;
      if (cap && !/^\d+$/.test(cap)) addErr("cap_" + h.id, t("e_cap"), hname(h) + colon() + t("e_cap"));
      if (s1Missing.has(h.id)) continue;
      heroes[h.id] = { cap: cap || meta.default_hero_capacity };
      if (h.can_lead) heroes[h.id].s1 = Number(owned[h.id].s1);
    }
    renderS1Error();
    const stats = collectStats();
    renderErrSum();
    if (errList.length) {
      if (focus) focusField(errList[0].id);
      return null;
    }
    const player = { name, gid };
    if (pin) player.pin = pin;
    return {
      lang, player, inventory: inv, base_capacity: baseCap,
      marches: Number($("#marches").value), self_rally: $("#self_rally").checked, top_access: $("#top_access").checked,
      x0: Object.assign({}, x0), heroes, stats,
    };
  }

  function collectStats() {
    const ms = meta.stats;
    const out = { gear: {}, excl: {}, lord: {}, gems: {} };
    const self = $("#self_rally").checked;
    if (!self) return { hunt: statsIn.hunt };
    for (const ty of TYPES) {
      const pieces = statsIn.gear[ty].map((g, k) => {
        if (!g.rarity) return null;
        const part = t(k ? "boots" : "helmet");
        let ok = true;
        const chk = (key, v, max) => {
          if (v === "" || (/^\d+$/.test(v) && Number(v) <= max)) return;
          ok = false;
          if (!self) return;   // Hidden own-rally fields are neither validated nor submitted.
          const id = "g_" + ty + "_" + k + "_" + key;
          const label = t(ty) + " " + part + " " + (key === "p" ? t("st_plus") : t("st_mastery"));
          addErr(id, label + colon() + t("e_range", { min: 0, max }), null, byId("gear_" + ty));
        };
        if (enh(g)) chk("p", g.plus, ms.gear_max_plus);
        if (g.rarity === "legend") chk("m", g.mastery, ms.gear_max_mastery);
        // Submit only applicable gear fields; keep inactive values in memory for later rarity changes.
        return ok ? { rarity: g.rarity, plus: enh(g) ? g.plus : "", mastery: g.rarity === "legend" ? g.mastery : "" } : null;
      });
      out.gear[ty] = pieces.every((p) => p === null) ? null : pieces;
      out.excl[ty] = statsIn.excl[ty];
      const lv = sumText(statsIn.lord[ty], numberLocales["lord_" + ty] || lang);
      if (Number.isNaN(lv)) {
        if (self) addErr("lord_" + ty, t("e_num"), t(ty) + " " + t("st_lord") + colon() + t("e_num"));
        out.lord[ty] = "";
      } else out.lord[ty] = lv;
      out.gems[ty] = statsIn.gems[ty].every((x) => x === "") ? null : statsIn.gems[ty].map((x) => (x === "" ? 0 : Number(x)));
    }
    for (const k of ["set", "master"]) {
      const v = sumText(statsIn[k], numberLocales[k] || lang);
      if (Number.isNaN(v)) {
        if (self) addErr("st_" + k, t("e_num"), t("st_" + k) + colon() + t("e_num"));
        out[k] = "";
      } else out[k] = v;
    }
    out.hunt = statsIn.hunt;
    out.gaze = statsIn.gaze;
    return out;
  }

  function busy(on) {
    const btn = $("#go");
    btn.disabled = on;
    btn.textContent = on ? t("calculating") : t("calc");
    $("#form").setAttribute("aria-busy", String(on));
  }

  async function submit(ev) {
    ev.preventDefault();
    if ($("#go").disabled) return;
    const body = collect(true);
    if (!body) return;
    busy(true);
    try {
      const r = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      let data = {};
      try { data = await r.json(); } catch (e) { /* Non-JSON response. */ }
      if (!r.ok) { serverError(data.error || labelMessage("e_server")); return; }
      saveInfo = { saved: !!data.saved, pinSet: !!data.pin_set, msg: data.save_msg || null };
      setBase(body, data.result);
      dirty = false;
      updateTabs();
      renderPlan();
      updateSubmitStatus();
      setTab("plan");
      byId("planTitle").focus({ preventScroll: true });
    } catch (e) {
      serverError(labelMessage("e_network"));
    } finally {
      busy(false);
    }
  }

  function serverError(msg) {
    srvErrSource = msg;
    srvErr = L(msg);
    renderErrSum();
    const box = $("#errSum");
    box.setAttribute("role", "alert");
    box.scrollIntoView({ block: "center", behavior: "smooth" });
    box.focus({ preventScroll: true });   // The disabled submit button loses focus; move it to the error summary on failure.
  }

  // ---------- Recommended plan
  const planOf = (res) => res.marches.map((x) => TYPES.map((ty) => x.troops[ty]));

  function setBase(body, result) {
    if (ctrl) ctrl.abort();
    clearTimeout(timer);
    cache.clear();
    cvCache.clear();
    openRows.clear();
    wiRows.clear();
    const sim = result.sim;
    const d0 = BM.dvals(sim, planOf(result), sim.S);
    const A = BM.anchor(sim, d0, { sim, plan: planOf(result), inv: sim.inventory, S0: sim.S, P0: sim.P });
    base = { payload: body, result, d0, sv: null, A };
    base.sv = initialSv(result);
    cur = derive(clone(base.sv));
    exact = { result, sv: clone(base.sv), inv: clone(cur.inv), eff: clone(cur.eff), A };
    mode = "base";
    errMsg = "";
    lastPlan = null;
    estMemo = null;
    cvY = null;
    wiBuilt = false;
    $("#view-whatif").textContent = "";
  }

  // Highlight the strongest accessible rally; destination text also identifies it.
  function strongestIndex(res) {
    const i = res.marches.findIndex((x) => x.role === "top");
    return i >= 0 ? i : res.marches.findIndex((x) => x.role === "second");
  }

  // Split a parenthetical suffix onto its own mobile line rather than wrapping within words.
  function roleParts(x) {
    const label = L(x.role_label) + (x.leaders ? paren(x.leaders) : "");
    const m = label.match(/^(.*?)(\s*[（(].*)$/);   // Keep the preceding English space with the suffix.
    return m && m[1] ? [m[1], m[2]] : [label, ""];
  }

  function summaryText(res) {
    const used = TYPES.reduce((a, k) => a + res.used[k], 0);
    const idle = TYPES.reduce((a, k) => a + res.idle[k], 0);
    return t("r_summary", { n: res.marches.length, used: fmt(used) }) + (idle ? t("r_idle", { idle: fmt(idle) }) : "");
  }

  function renderPlan() {
    const v = $("#view-plan");
    const res = base.result;
    v.textContent = "";
    const copyBtn = el("button", { type: "button", class: "btn primary", id: "copyBtn", text: t("copy") });
    const copyMsg = el("p", { class: "copymsg", id: "copyMsg", role: "status", "aria-live": "polite" });
    copyBtn.addEventListener("click", () => copyPlan(copyBtn, copyMsg, res, null));
    v.append(el("div", { class: "planhead" },
      el("div", { class: "ph-text" },
        el("h2", { id: "planTitle", tabindex: "-1", text: t("r_title", { name: res.player.name }) }),
        el("p", { class: "ph-sum", text: summaryText(res) })),
      el("div", { class: "ph-actions" }, copyBtn,
        el("button", { type: "button", class: "btn", id: "editBtn", text: t("edit"), onclick: () => setTab("form", true) }))));
    v.append(copyMsg);
    // Show actionable save failures or a newly configured save code only.
    if (saveInfo && !saveInfo.saved) v.append(el("p", { class: "callout warn", text: L(saveInfo.msg) || t("e_server") }));
    else if (saveInfo && saveInfo.pinSet) v.append(el("p", { class: "saveline", text: t("saved_pin") }));
    v.append(el("p", { class: "callout", id: "planDirty", hidden: !dirty },
      t("plan_dirty") + " ", el("button", { type: "button", class: "linkbtn", text: t("plan_dirty_go"), onclick: () => setTab("form", true) })));
    const warns = res.notes.filter((n) => n.level === "warn");
    if (warns.length) {
      v.append(el("p", { class: "warnjump" }, el("button", { type: "button", class: "linkbtn", text: t("warn_jump", { n: warns.length }), onclick: () => {
        const n = byId("notesBox");
        n.scrollIntoView({ behavior: "smooth", block: "start" });
        n.focus({ preventScroll: true });
      } })));
    }
    v.append(marchTable(res, null, "pm", openRows));
    v.append(el("section", { class: "psec", "aria-labelledby": "h-dispatch" },
      el("h3", { id: "h-dispatch", text: t("dispatch") }),
      el("ol", { class: "steps" }, res.dispatch.map((n) => el("li", { text: L(n) })))));
    const infos = res.notes.filter((n) => n.level !== "warn");
    if (res.notes.length) {
      const sec = el("section", { class: "psec", id: "notesBox", tabindex: "-1", "aria-labelledby": "h-notes" });
      sec.append(el("h3", { id: "h-notes", text: warns.length ? t("notes") : t("info") }));
      if (warns.length) sec.append(el("ul", { class: "callout warn notelist" }, warns.map((n) => el("li", { text: L(n) }))));
      if (infos.length) sec.append(el("ul", { class: "notelist info" }, infos.map((n) => el("li", { text: L(n) }))));
      v.append(sec);
    }
    v.append(el("details", { class: "more psec" }, el("summary", { text: t("tips") }),
      el("ul", { class: "tips" }, res.tips.map((n) => el("li", { text: L(n) })))));
    v.append(el("details", { class: "more psec" }, el("summary", { text: t("model") }), el("p", { class: "model", text: L(res.model) })));
    v.append(el("p", { class: "towhatif" }, el("button", { type: "button", class: "btn", text: t("to_whatif"), onclick: () => setTab("whatif", true) })));
  }

  // One row per march; expand the destination for heroes, capacity, and in-game percentages.
  function marchTable(res, ref, pre, open) {
    const top = strongestIndex(res);
    // Explicit table roles preserve screen-reader structure when mobile CSS changes display layout.
    const tbl = el("table", { class: "mtable" + (ref ? " withdelta" : ""), role: "table" });
    tbl.append(el("thead", { role: "rowgroup" }, el("tr", { role: "row" },
      el("th", { scope: "col", role: "columnheader", class: "c-march", text: t("col_march") }),
      TYPES.map((ty) => el("th", { scope: "col", role: "columnheader", class: "num" }, el("span", { class: "tmark " + ty, "aria-hidden": "true" }),
        el("span", { class: "full", text: t(ty) }), el("span", { class: "short", "aria-hidden": "true", text: t(ty + "_s") }))),
      el("th", { scope: "col", role: "columnheader", class: "num c-tot", text: t("col_total") }))));
    const tb = el("tbody", { role: "rowgroup" });
    res.marches.forEach((x, i) => {
      const did = pre + "-d" + i;
      const isOpen = open.has(i);
      const r0 = ref ? ref.marches[i] : null;
      const [rMain, rSub] = roleParts(x);
      const btn = el("button", { type: "button", class: "mtoggle", "aria-expanded": String(isOpen), "aria-controls": did },
        el("span", { class: "mname", text: x.name }),
        el("span", { class: "mrole" }, el("span", { class: "rl-main", text: rMain }), rSub ? el("span", { class: "rl-sub", text: rSub }) : null),
        el("span", { class: "msub", text: t("col_total") + " " + fmt(x.total) }),
        el("span", { class: "chev", "aria-hidden": "true" }));
      btn.addEventListener("click", () => {
        const now = btn.getAttribute("aria-expanded") !== "true";
        btn.setAttribute("aria-expanded", String(now));
        byId(did).hidden = !now;
        if (now) open.add(i); else open.delete(i);
        syncExpandAll(tbl, open, res.marches.length);
      });
      const cell = (ty) => {
        const dv = r0 ? x.troops[ty] - r0.troops[ty] : 0;
        return el("td", { class: "num", role: "cell" }, el("span", { class: "nv", text: fmt(x.troops[ty]) }),
          ref ? el("span", { class: "dl" + (dv > 0 ? " up" : dv < 0 ? " down" : ""), text: dv ? sgn(dv, fmt) : "±0" }) : null);
      };
      tb.append(el("tr", { class: "mrow" + (i === top ? " top" : "") + (x.role === "self" ? " self" : ""), role: "row" },
        el("th", { scope: "row", role: "rowheader", class: "c-march" }, btn), TYPES.map(cell),
        el("td", { class: "num c-tot", role: "cell" }, el("span", { class: "nv", text: fmt(x.total) }))));
      tb.append(el("tr", { class: "mdetail", id: did, hidden: !isOpen, role: "row" }, el("td", { colspan: 5, role: "cell" }, marchDetail(x))));
    });
    tbl.append(tb);
    const wrap = el("div", { class: "mwrap" }, tbl);
    const all = el("button", { type: "button", class: "linkbtn expandall", onclick: () => {
      const openAll = open.size < res.marches.length;
      res.marches.forEach((_, i) => { if (openAll) open.add(i); else open.delete(i); });
      tbl.querySelectorAll(".mtoggle").forEach((b, i) => { b.setAttribute("aria-expanded", String(openAll)); byId(pre + "-d" + i).hidden = !openAll; });
      syncExpandAll(tbl, open, res.marches.length);
    } });
    tbl._all = all;
    syncExpandAll(tbl, open, res.marches.length);
    wrap.append(el("div", { class: "mtools" }, all));
    return wrap;
  }

  function syncExpandAll(tbl, open, n) {
    if (tbl._all) tbl._all.textContent = open.size < n ? t("expand_all") : t("collapse_all");
  }

  function marchDetail(x) {
    const box = el("div", { class: "mdet" });
    const hs = el("div", { class: "mheroes" });
    if (!x.heroes.length) hs.append(el("span", { class: "chip none", text: t("no_heroes") }));
    for (const h of x.heroes) {
      hs.append(el("span", { class: "chip" },
        el("img", { src: "/static/heroes/" + h.id + ".png", alt: "", width: 26, height: 33 }),
        el("span", { class: "tmark " + h.type, "aria-hidden": "true" }),
        el("span", { text: hname(h) }),
        h.lead ? el("span", { class: "badge", text: t("lead") }) : null));
    }
    box.append(hs);
    box.append(el("p", { class: "mfacts" },
      el("span", { text: t("total", { total: fmt(x.total), limit: fmt(x.limit) }) }),
      el("span", { text: t("ingame", { inf: x.game_pct.inf, cav: x.game_pct.cav, arc: x.game_pct.arc, cap: fmt(x.capacity) }) })));
    if (L(x.advice)) box.append(el("p", { class: "advice", text: L(x.advice) }));
    return box;
  }

  function sliderChanges(sv) {
    return sliders.filter(({ d }) => d.key in sv && sv[d.key] !== base.sv[d.key]).map(({ d }) => d.label + " " + d.text(sv[d.key]));
  }

  function planText(res, hypoSv) {
    const lines = [t("copy_head", { name: res.player.name }) + (hypoSv ? " " + t("copy_hypo") : "")];
    if (hypoSv) {
      const ch = sliderChanges(hypoSv);
      if (ch.length) lines.push(t("copy_changes", { list: ch.join(lang === "zh" ? "；" : "; ") }));
    }
    for (const x of res.marches) {
      const hs = x.heroes.map((h) => hname(h) + (h.lead ? "*" : "")).join("+") || t("no_heroes");
      const leaders = x.leaders ? paren(x.leaders) : "";   // Match the page's locale-specific parentheses and spacing.
      lines.push(x.name + " " + L(x.role_label) + leaders + colon() + hs + " | " +
        t("inf") + " " + fmt(x.troops.inf) + " " + t("cav") + " " + fmt(x.troops.cav) + " " + t("arc") + " " + fmt(x.troops.arc) +
        " = " + fmt(x.total));
    }
    lines.push("* = " + t("lead"));
    return lines.join("\n");
  }

  async function copyPlan(btn, msg, res, hypoSv) {
    const text = planText(res, hypoSv);
    let ok = false;
    try { await navigator.clipboard.writeText(text); ok = true; } catch (e) {
      const ta = el("textarea", { readonly: true, class: "offscreen" });
      ta.value = text;
      document.body.append(ta);
      ta.select();
      try { ok = document.execCommand("copy"); } catch (e2) { ok = false; }
      ta.remove();
    }
    msg.textContent = ok ? t("copied") : t("copy_fail");
    msg.className = "copymsg " + (ok ? "ok" : "bad");
    btn.classList.toggle("done", ok);
    clearTimeout(btn._t);
    btn._t = setTimeout(() => { msg.textContent = ""; btn.classList.remove("done"); }, 4000);
  }

  // ---------- What-if state
  function initialSv(result) {
    const s = result.sim, sv = {};
    for (const ty of TYPES) {
      sv["inv_" + ty] = 0;
      sv["gems_" + ty] = 0;
      sv["lord_" + ty] = 0;
      sv["plus_" + ty] = 0;      // Shared enhancement adjustment for helmet and boots.
      sv["excl_" + ty] = s.eff.excl[ty] === null ? -1 : s.eff.excl[ty];
    }
    sv.master = 0;
    sv.hunt = s.eff.hunt;
    sv.gaze = s.eff.gaze;
    return sv;
  }

  const clampPlus = (v) => Math.min(meta.stats.gear_max_plus, Math.max(0, v));

  // Slider values -> inventory and effective stats.
  function derive(sv) {
    const s = base.result.sim;
    const inv = {}, eff = clone(s.eff);
    const top = s.tables.gems.length - 1;
    for (const ty of TYPES) {
      inv[ty] = Math.max(0, s.inventory[ty] + sv["inv_" + ty]);
      eff.gear[ty] = s.eff.gear[ty].map((p) => (enh(p) ? Object.assign({}, p, { plus: clampPlus((p.plus || 0) + sv["plus_" + ty]) }) : Object.assign({}, p)));
      eff.excl[ty] = sv["excl_" + ty] < 0 ? null : sv["excl_" + ty];
      eff.gems[ty] = s.eff.gems[ty].map((l) => Math.min(top, Math.max(0, l + sv["gems_" + ty])));
      eff.lord[ty] = Math.max(0, Math.round((Number(s.eff.lord[ty]) + sv["lord_" + ty]) * 10000) / 10000);
    }
    eff.master = Math.max(0, Math.round((Number(s.eff.master) + sv.master) * 10000) / 10000);
    eff.hunt = sv.hunt;
    eff.gaze = sv.gaze;
    return { sv, inv, eff };
  }

  function effPayload(eff) {
    const out = { gear: {}, excl: {}, lord: {}, gems: {} };
    for (const ty of TYPES) {
      out.gear[ty] = eff.gear[ty].map((g) => ({ rarity: g.rarity, plus: g.plus || 0, mastery: g.mastery || 0 }));
      out.excl[ty] = eff.excl[ty] === null ? "" : eff.excl[ty];
      out.lord[ty] = eff.lord[ty];
      out.gems[ty] = eff.gems[ty].slice();
    }
    out.set = eff.set;
    out.master = eff.master;
    out.hunt = eff.hunt;
    out.gaze = eff.gaze;
    return out;
  }

  // Use the latest server plan as the estimation anchor.
  const anchorNow = () => (exact && exact.A) || base.A;

  // Current per-march S and Hunting Instinct P; reuse server factors when stats are unchanged.
  function curSP() {
    const s0 = base.result.sim;
    if (mode === "exact" && exact.result !== base.result) return { Sm: exact.result.sim.S, P: exact.result.sim.P, key: "x" + exact.A.id };
    const statSame = Object.keys(cur.sv).every((k) => k.startsWith("inv_") || cur.sv[k] === base.sv[k]);
    if (statSame) return { Sm: s0.S, P: s0.P, key: "base" };
    const st = BM.stats(cur.eff, s0);
    return { Sm: BM.sMatrix(s0, st.S), P: st.P, key: JSON.stringify([TYPES.map((ty) => st.S[ty].toFixed(10)), st.P.toFixed(10)]) };
  }

  // Cache damage for the current slider state (recommended plan = 1).
  function currentEstimate() {
    const A = anchorNow();
    const sp = curSP();
    const key = A.id + "|" + TYPES.map((ty) => cur.inv[ty]).join(",") + "|" + sp.key;
    if (estMemo && estMemo.key === key) return estMemo;
    const e = BM.estimate(A, cur.inv, sp.Sm, sp.P, lastPlan);
    lastPlan = e.plan;
    estMemo = { key, r: e.r, plan: e.plan, A, sp };
    return estMemo;
  }

  function onSlide() {
    if (same(cur.sv, base.sv)) mode = "base";
    else if (same(cur.sv, exact.sv) && exact.result !== base.result) mode = "exact";
    else mode = "estimate";
    renderReadout();
  }

  function onRelease() {
    clearTimeout(timer);
    const key = JSON.stringify(cur.sv);
    if (same(cur.sv, base.sv)) { backToBase(); return; }
    if (cache.has(key)) { useExact(cache.get(key), clone(cur.sv)); return; }
    timer = setTimeout(runWhatif, 250);
  }

  function backToBase() {
    if (ctrl) ctrl.abort();
    clearTimeout(timer);
    seq++;
    const d = derive(clone(base.sv));
    exact = { result: base.result, sv: clone(base.sv), inv: d.inv, eff: d.eff, A: base.A };
    mode = "base";
    lastPlan = null;
    renderWhatifPlan();
    renderReadout();
  }

  function useExact(result, sv) {
    const d = derive(clone(sv));
    const A = BM.anchor(base.result.sim, base.d0, { sim: result.sim, plan: planOf(result), inv: result.sim.inventory, S0: result.sim.S, P0: result.sim.P });
    exact = { result, sv, inv: d.inv, eff: d.eff, A };
    mode = same(cur.sv, sv) ? "exact" : "estimate";
    lastPlan = null;
    renderWhatifPlan();
    renderReadout();
  }

  async function runWhatif() {
    const my = ++seq;
    const sv = clone(cur.sv);
    const body = clone(base.payload);
    if (body.player) delete body.player.pin;      // Unsaved What-if requests do not need a save code.
    body.inventory = { inf: String(cur.inv.inf), cav: String(cur.inv.cav), arc: String(cur.inv.arc) };
    body.stats = effPayload(cur.eff);
    if (ctrl) ctrl.abort();
    ctrl = new AbortController();
    mode = "pending";
    renderReadout();
    renderWhatifPlan();
    try {
      const r = await fetch("/api/whatif", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: ctrl.signal });
      let data = {};
      try { data = await r.json(); } catch (e) { /* Non-JSON response. */ }
      if (my !== seq) return;
      if (!r.ok) { mode = "error"; errMsgSource = data.error || labelMessage("e_server"); errMsg = L(errMsgSource); renderReadout(); renderWhatifPlan(); return; }
      cache.set(JSON.stringify(sv), data.result);
      if (cache.size > 30) cache.delete(cache.keys().next().value);
      useExact(data.result, sv);
    } catch (e) {
      if (e.name === "AbortError" || my !== seq) return;
      mode = "error";
      errMsgSource = labelMessage("e_network");
      errMsg = L(errMsgSource);
      renderReadout();
      renderWhatifPlan();
    }
  }

  // ---------- What-if interface
  const invRoom = (inv0) => Math.max(100000, Math.ceil(inv0 * 0.6 / 1000) * 1000);  // Maximum upward range of each troop-count slider.

  function plusText(gear, d) {
    const vals = gear.filter(enh).map((p) => "+" + clampPlus((p.plus || 0) + d));
    return vals.length > 1 && vals[0] !== vals[1] ? vals.join(" / ") : vals[0];
  }

  function sliderDefs() {
    const s = base.result.sim, e0 = s.eff, defs = [];
    const hasSelf = s.self >= 0;
    for (const ty of TYPES) {
      const inv0 = s.inventory[ty];
      defs.push({
        key: "inv_" + ty, group: "troops", label: t(ty), cls: ty,
        min: -Math.ceil(inv0 / 1000) * 1000, max: invRoom(inv0), step: 1000,
        text: (v) => fmt(Math.max(0, inv0 + v)) + paren(sgn(Math.max(-inv0, v), fmt)),
      });
    }
    if (hasSelf) {
      for (const ty of TYPES) {
        const slot = s.slot[ty];
        if (!slot) continue;
        const ps = e0.gear[ty].filter(enh).map((p) => p.plus || 0);
        if (ps.length) {
          const topP = Math.max(100, ...ps);
          defs.push({
            key: "plus_" + ty, group: "hero", label: t("sl_plus", { hero: hname(slot) }), cls: ty,
            min: -Math.max(...ps), max: topP - Math.min(...ps), step: 1,
            text: (v) => (v ? plusText(e0.gear[ty], 0) + " → " + plusText(e0.gear[ty], v) : plusText(e0.gear[ty], 0)),
          });
        }
        if (slot.excl) {
          defs.push({
            key: "excl_" + ty, group: "hero", label: t("sl_excl", { hero: hname(slot) }), cls: ty,
            min: e0.excl[ty] === null ? -1 : 0, max: s.tables.max_excl, step: 1,
            text: (v) => (v < 0 ? t("sl_excl_ref") : "+" + v),
          });
        } else {
          defs.push({ key: "noexcl_" + ty, group: "hero", note: t("no_excl", { hero: hname(slot) }) });
        }
      }
      const top = s.tables.gems.length - 1;
      for (const ty of TYPES) {
        const lv = e0.gems[ty];
        const sum = (arr) => arr.reduce((a, l) => a + s.tables.gems[l], 0);
        defs.push({
          key: "gems_" + ty, group: "lord", label: t("sl_gems", { type: t(ty) }), cls: ty,
          min: -Math.max(...lv), max: top - Math.min(...lv), step: 1,
          text: (v) => t("sl_gems_v", { d: sgn(v, String), a: pct(sum(lv)), b: pct(sum(lv.map((l) => Math.min(top, Math.max(0, l + v))))) }),
        });
      }
      for (const ty of TYPES) {
        const a0 = Number(e0.lord[ty]);
        defs.push({
          key: "lord_" + ty, group: "lord", label: t("sl_lord", { type: t(ty) }), cls: ty,
          min: -Math.floor(a0 * 2) / 2, max: 60, step: 0.5, text: (v) => pct(a0) + "% → " + pct(Math.max(0, a0 + v)) + "%",
        });
      }
      const m0 = Number(e0.master);
      defs.push({ key: "master", group: "master", label: t("sl_master"), min: -Math.floor(m0 * 4) / 4, max: 20, step: 0.25,
        text: (v) => pct(m0) + "% → " + pct(Math.max(0, m0 + v)) + "%" });
    }
    defs.push({ key: "hunt", group: "master", label: t("sl_hunt"), min: 0, max: s.tables.hunt.length - 1, step: 1,
      text: (v) => "Lv" + v + paren("+" + pct(s.tables.hunt[v]) + "%") });
    if (hasSelf) {
      defs.push({ key: "gaze", group: "master", label: t("sl_gaze"), min: 0, max: s.tables.gaze.length - 1, step: 1,
        text: (v) => "Lv" + v + paren("−" + pct(s.tables.gaze[v]) + "%") });
    }
    return defs;
  }

  function sliderRow(d) {
    if (d.note) return el("p", { class: "snote", text: d.note });
    const id = "sl_" + d.key;
    const out = el("output", { for: id, class: "sval" });
    const inp = el("input", { type: "range", id, min: d.min, max: d.max, step: d.step, class: d.cls ? "r-" + d.cls : null });
    inp.value = cur.sv[d.key];
    const show = () => {
      const v = Number(inp.value);
      out.textContent = d.text(v);
      inp.setAttribute("aria-valuetext", d.text(v));
      out.classList.toggle("changed", v !== base.sv[d.key]);
    };
    inp.addEventListener("input", () => {
      cur = derive(Object.assign(clone(cur.sv), { [d.key]: Number(inp.value) }));
      show();
      onSlide();
    });
    inp.addEventListener("change", onRelease);
    show();
    sliders.push({ d, inp, show });
    return el("div", { class: "srow" }, el("div", { class: "shead" },
      el("label", { for: id }, d.cls ? el("span", { class: "tmark " + d.cls, "aria-hidden": "true" }) : null, d.label), out), inp);
  }

  function buildWhatif() {
    const v = $("#view-whatif");
    v.textContent = "";
    sliders = [];
    const s = base.result.sim;
    v.append(el("div", { class: "wihead" },
      el("h2", { id: "wiTitle", tabindex: "-1", text: t("w_title") }),
      el("p", { class: "help", text: t("w_intro") })));
    v.append(el("div", { class: "readout", id: "readout" },
      el("div", { class: "ro-num" },
        el("span", { class: "ro-label", text: t("p_dmg") }),
        el("span", { class: "rbig", id: "rbig" }),
        el("span", { class: "rsub", id: "rsub" })),
      el("p", { class: "rstatus", id: "rstatus", role: "status" }),
      // Use aria-disabled at the recommendation so keyboard focus remains on the reset control.
      el("button", { type: "button", class: "btn small", id: "wiReset", text: t("reset"),
        onclick: (e) => { if (e.currentTarget.getAttribute("aria-disabled") !== "true") resetSliders(); } })));
    const sl = el("div", { class: "wisliders" });
    const defs = sliderDefs();
    const groups = [["troops", t("g_troops"), true], ["hero", t("g_hero"), WIDE.matches], ["lord", t("g_lord"), WIDE.matches],
      ["master", t("g_master"), WIDE.matches]];
    for (const [g, title, open] of groups) {
      const items = defs.filter((d) => d.group === g);
      if (!items.length) continue;
      const det = el("details", { class: "sgroup", open: open || null }, el("summary", { text: title }));
      if (g === "hero") det.append(el("p", { class: "x0coef", id: "x0coef" }));
      items.forEach((d) => det.append(sliderRow(d)));
      sl.append(det);
    }
    if (s.self < 0) sl.append(el("p", { class: "snote", text: t("p_noself") }));
    sl.append(el("p", { class: "pnote", text: t("p_note") }));
    v.append(el("div", { class: "wigrid" }, el("div", { class: "wicurve" }, buildCurve()), sl));
    v.append(el("section", { class: "wiplan", id: "wiPlan", "aria-labelledby": "h-wiplan" }));
    v.append(el("details", { class: "more" }, el("summary", { text: t("p_shares") }), el("div", { class: "shares", id: "shares" })));
    wiBuilt = true;
    renderWhatifPlan();
    renderReadout();
  }

  function resetSliders() {
    cur = derive(clone(base.sv));
    sliders.forEach(({ d, inp, show }) => { inp.value = cur.sv[d.key]; show(); });
    backToBase();
  }

  function renderReadout() {
    if (!wiBuilt || !base) return;
    const ev = currentEstimate();
    const d = (ev.r - 1) * 100;
    const flat = Math.abs(d) < 0.05;
    const big = $("#rbig");
    big.textContent = flat ? "±0.0%" : (d > 0 ? "+" : "−") + Math.abs(d).toFixed(1) + "%";
    big.className = "rbig " + (flat ? "flat" : d > 0 ? "up" : "down");
    $("#rsub").textContent = t("p_index", { v: (ev.r * 100).toFixed(1) });
    const status = { base: t("st_base"), estimate: t("st_est"), pending: t("st_pending"), exact: t("st_exact"),
      error: t("st_err", { msg: errMsg }) }[mode];
    const st = $("#rstatus");
    st.textContent = status;
    st.className = "rstatus " + mode;
    const rb = $("#wiReset");
    rb.setAttribute("aria-disabled", String(mode === "base"));
    const sh = $("#shares");
    sh.textContent = "";
    const shares = BM.shares(ev.A.ctx.sim, ev.plan, ev.sp.Sm);
    const mx = Math.max(...shares, 1e-9);
    base.result.marches.forEach((x, i) => {
      const fill = el("span", { class: "sfill" });
      fill.style.width = Math.round(shares[i] / mx * 100) + "%";
      sh.append(el("div", { class: "share" }, el("span", { class: "sname", text: x.name }), el("span", { class: "sbar" }, fill),
        el("span", { class: "spct", text: (shares[i] * 100).toFixed(1) + "%" })));
    });
    const coef = $("#x0coef");
    if (coef && base.result.sim.self >= 0) {
      const S = BM.stats(cur.eff, base.result.sim).S;
      coef.textContent = t("x0_coef", { a: S.inf.toFixed(2), b: S.cav.toFixed(2), c: S.arc.toFixed(2) });
    }
    scheduleCurve();
  }

  function renderWhatifPlan() {
    const box = byId("wiPlan");
    if (!box) return;
    box.textContent = "";
    box.append(el("h3", { id: "h-wiplan", text: t("w_plan") }));
    const hypo = exact.result !== base.result;
    if (!hypo) {
      box.append(el("p", { class: "help", text: mode === "pending" ? t("w_plan_wait") : t("w_plan_same") }));
      return;
    }
    const stale = mode !== "exact";
    box.append(el("p", { class: "callout" + (stale ? "" : " hypo"), text: stale ? (mode === "pending" ? t("w_plan_wait") : t("w_plan_stale")) : t("w_plan_hypo") }));
    box.append(el("p", { class: "ph-sum", text: summaryText(exact.result) }));
    if (!stale && exact.result.notes.length) {
      const warnings = exact.result.notes.filter(n => n.level === "warn");
      const info = exact.result.notes.filter(n => n.level !== "warn");
      const notes = el("section", { class: "trial-notes", id: "wiNotes", "aria-label": t("notes") });
      if (warnings.length) notes.append(el("ul", { class: "callout warn notelist" }, warnings.map(n => el("li", { text: L(n) }))));
      if (info.length) notes.append(el("ul", { class: "notelist info" }, info.map(n => el("li", { text: L(n) }))));
      box.append(notes);
    }
    const tblWrap = marchTable(exact.result, base.result, "wm", wiRows);
    if (stale) tblWrap.classList.add("stale");
    box.append(tblWrap);
    const msg = el("p", { class: "copymsg", role: "status", "aria-live": "polite" });
    const btn = el("button", { type: "button", class: "btn", text: t("w_copy") });
    const res = exact.result, sv = clone(exact.sv);
    btn.addEventListener("click", () => copyPlan(btn, msg, res, sv));
    box.append(el("div", { class: "wiactions" }, btn, el("button", { type: "button", class: "btn", text: t("reset"),
      onclick: () => { resetSliders(); byId("wiReset").focus({ preventScroll: true }); } })), msg);   // This reset button disappears; restore focus to the persistent readout reset control.
  }

  // ---------- Damage curves: replan each point while varying one troop type
  const SVGNS = "http://www.w3.org/2000/svg";
  function svgEl(tag, attrs, text) {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v !== null && v !== undefined) e.setAttribute(k, String(v));
    if (text !== undefined) e.textContent = text;
    return e;
  }
  const compact = (v) => (v === 0 ? "0" : lang === "zh" ? Math.round(v / 1000) / 10 + "万" : Math.round(v / 1000) + "K");
  const signed = (g) => (Math.abs(g) < 0.05 ? "±0" : (g > 0 ? "+" : "−") + Math.abs(g).toFixed(1));
  const stepFor = (span, most, steps) => steps.find((x) => span / x <= most) || steps[steps.length - 1];

  function buildCurve() {
    const c = el("section", { class: "curve", id: "curveCard", "aria-labelledby": "cvTitle" });
    c.append(el("h3", { id: "cvTitle", text: t("cv_title") }));
    c.append(el("div", { class: "clegend" }));
    c.append(el("p", { class: "caxes", text: t("cv_axes") }));
    const plot = el("div", { class: "cplot" }, el("div", { class: "ctip", hidden: true }));
    c.append(plot);
    c.append(el("p", { class: "cmarg" }));
    c.append(el("p", { class: "cbreak help", hidden: true }));
    const det = el("details", { class: "more ctable" }, el("summary", { text: t("cv_table") }), el("div", { class: "tablewrap cvtable" }));
    det.addEventListener("toggle", renderCurveTable);
    c.append(det);
    c.append(el("details", { class: "more" }, el("summary", { text: t("cv_more") }),
      el("p", { class: "help", text: t("cv_hint") }), el("p", { class: "help", text: t("cv_formula") })));
    if (cvRO) { cvRO.disconnect(); cvRO.observe(plot); }
    cvState = null;
    return c;
  }

  // Redraw at most every 120 ms during dragging; update readouts immediately.
  // Avoid requestAnimationFrame, which can leave curves stale in hidden/background views.
  function scheduleCurve(now) {
    if (cvTimer) return;
    const wait = now ? 0 : Math.max(0, 120 - (Date.now() - cvLast));
    cvTimer = setTimeout(renderCurve, wait);
  }

  // A cached curve depends on the anchor, other troop counts, and stats, not its own current count.
  function curveLine(A, inv, sp, ty, xs) {
    const others = TYPES.filter((o) => o !== ty).map((o) => inv[o]).join(",");
    const key = A.id + "|" + ty + "|" + others + "|" + sp.key + "|" + xs.length + "|" + xs[xs.length - 1];
    let v = cvCache.get(key);
    if (!v) {
      const ys = BM.curve(A, inv, sp.Sm, sp.P, ty, xs);
      const lbs = xs.map((x) => (BM.limits(A.ctx.sim, Object.assign({}, inv, { [ty]: x })).lbs ? 1 : 0));
      v = { xs, ys, lbs };
      cvCache.set(key, v);
      if (cvCache.size > 90) cvCache.delete(cvCache.keys().next().value);
    }
    return v;
  }

  function curveData() {
    const s0 = base.result.sim, inv0 = s0.inventory;
    const ev = currentEstimate();
    const changed = !same(cur.sv, base.sv);
    const xmax = {};
    TYPES.forEach((ty) => { xmax[ty] = inv0[ty] + invRoom(inv0[ty]); });
    const XM = Math.max(...TYPES.map((ty) => xmax[ty]));
    const N = 72;
    const grid = Array.from({ length: N + 1 }, (_, k) => Math.round(XM * k / N));
    const xsFor = (ty) => grid.filter((x) => x < xmax[ty]).concat([xmax[ty]]);
    const lines = {}, ghosts = {};
    for (const ty of TYPES) {
      lines[ty] = curveLine(ev.A, cur.inv, ev.sp, ty, xsFor(ty));
      if (changed) ghosts[ty] = curveLine(base.A, inv0, { Sm: s0.S, P: s0.P, key: "base" }, ty, xsFor(ty));
    }
    return { ev, changed, xmax, XM, inv0, lines, ghosts, now: 100 * ev.r };
  }

  // Break curves at transitions where the recommended march minimum becomes feasible.
  function segments(L) {
    const out = [];
    let seg = [];
    L.xs.forEach((x, k) => {
      if (k && L.lbs[k] !== L.lbs[k - 1]) { out.push(seg); seg = []; }
      seg.push(k);
    });
    out.push(seg);
    return out;
  }

  function interp(L, x) {
    const { xs, ys } = L;
    if (x <= xs[0]) return ys[0];
    for (let k = 1; k < xs.length; k++) {
      if (x <= xs[k]) {
        if (L.lbs[k] !== L.lbs[k - 1]) return x - xs[k - 1] < xs[k] - x ? ys[k - 1] : ys[k];
        return ys[k - 1] + (ys[k] - ys[k - 1]) * (x - xs[k - 1]) / (xs[k] - xs[k - 1]);
      }
    }
    return ys[ys.length - 1];
  }

  function renderCurve() {
    cvTimer = 0;
    cvLast = Date.now();
    const card = byId("curveCard");
    if (!card || !base || !card.isConnected || tab !== "whatif") return;
    const plot = card.querySelector(".cplot");
    const W = Math.floor(plot.clientWidth);
    if (W < 160) return;
    const H = W < 520 ? 220 : 270;
    const d = curveData();
    // Expand but do not shrink the y-axis during dragging to keep movements readable.
    let lo = Math.min(100, d.now), hi = Math.max(100, d.now);
    for (const set of [d.lines, d.ghosts]) for (const ty in set) for (const y of set[ty].ys) { lo = Math.min(lo, y); hi = Math.max(hi, y); }
    let y0 = Math.max(0, Math.floor((lo - 2) / 10) * 10), y1 = Math.ceil((hi + 2) / 10) * 10;
    if (cvY) { y0 = Math.min(y0, cvY[0]); y1 = Math.max(y1, cvY[1]); }
    cvY = [y0, y1];
    const m = { l: 38, r: 12, t: 10, b: 24 };
    const X = (v) => m.l + (W - m.l - m.r) * v / d.XM;
    const Y = (v) => m.t + (H - m.t - m.b) * (1 - (v - y0) / (y1 - y0));
    const svg = svgEl("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, class: "cvsvg", role: "img",
      "aria-label": t("cv_aria", { v: d.now.toFixed(1) }) });
    const ys = stepFor(y1 - y0, 6, [5, 10, 20, 25, 50]);
    for (let v = Math.ceil(y0 / ys) * ys; v <= y1 + 1e-9; v += ys) {
      svg.append(svgEl("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: "cv-grid" }));
      svg.append(svgEl("text", { x: m.l - 6, y: Y(v) + 4, class: "cv-tick", "text-anchor": "end" }, String(v)));
    }
    const xs = stepFor(d.XM, Math.max(2, Math.floor((W - m.l - m.r) / 64)), [10000, 20000, 25000, 50000, 100000, 200000, 500000]);
    for (let v = 0; v <= d.XM + 1e-9; v += xs) {
      svg.append(svgEl("text", { x: X(v), y: H - 6, class: "cv-tick", "text-anchor": v === 0 ? "start" : "middle" }, compact(v)));
    }
    if (y0 <= 100 && 100 <= y1) svg.append(svgEl("line", { x1: m.l, x2: W - m.r, y1: Y(100), y2: Y(100), class: "cv-ref" }));
    let broken = false;
    const draw = (L, cls) => {
      const segs = segments(L);
      if (segs.length > 1) broken = true;
      for (const seg of segs) {
        const dd = seg.map((k, j) => (j ? "L" : "M") + X(L.xs[k]).toFixed(1) + " " + Y(L.ys[k]).toFixed(1)).join(" ");
        svg.append(svgEl("path", { d: dd, class: cls }));
      }
    };
    if (d.changed) TYPES.forEach((ty) => draw(d.ghosts[ty], "cv-ghost " + ty));
    TYPES.forEach((ty) => draw(d.lines[ty], "cv-line " + ty));
    if (d.changed) TYPES.forEach((ty) => svg.append(svgEl("circle", { cx: X(d.inv0[ty]), cy: Y(100), r: 4, class: "cv-gdot " + ty })));
    TYPES.forEach((ty) => svg.append(svgEl("circle", { cx: X(cur.inv[ty]), cy: Y(d.now), r: 5, class: "cv-dot " + ty })));
    const xh = svgEl("line", { x1: 0, x2: 0, y1: m.t, y2: H - m.b, class: "cv-xhair", visibility: "hidden" });
    svg.append(xh);
    const hit = svgEl("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, class: "cv-hit" });
    hit.addEventListener("pointermove", onCurveHover);
    hit.addEventListener("pointerdown", onCurveHover);
    // Keep mobile readouts after finger release; dismiss on an outside pointerdown.
    hit.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch") hideCurveHover(); });
    svg.append(hit);
    const old = plot.querySelector("svg");
    if (old) old.replaceWith(svg); else plot.prepend(svg);
    cvState = { d, X, W, m, xh, svg };

    const lg = card.querySelector(".clegend");
    lg.textContent = "";
    TYPES.forEach((ty) => lg.append(el("span", { class: "lgi" }, el("span", { class: "lk " + ty }), t(ty))));
    lg.append(el("span", { class: "lgi" }, el("span", { class: "ldot" }), t("cv_now", { v: d.now.toFixed(1) })));
    if (d.changed) lg.append(el("span", { class: "lgi" }, el("span", { class: "lk ghost" }), t("cv_ghost")));
    lg.append(el("span", { class: "lgi" }, el("span", { class: "lk ref" }), t("cv_ref")));
    const br = card.querySelector(".cbreak");
    br.hidden = !broken;
    br.textContent = broken ? t("cv_break", { n: fmt(meta.join_min) }) : "";
    renderMarginal(d);
    renderCurveTable();
    if (cvHoverPx !== null) showCurveHover(cvHoverPx);
  }

  // Marginal damage from training 10,000 more troops of each type, with replanning.
  function renderMarginal(d) {
    const gain = {};
    for (const ty of TYPES) {
      const e = BM.estimate(d.ev.A, Object.assign({}, cur.inv, { [ty]: cur.inv[ty] + 10000 }), d.ev.sp.Sm, d.ev.sp.P, d.ev.plan);
      gain[ty] = 100 * e.r - d.now;
    }
    const best = TYPES.reduce((p, ty) => (gain[ty] > gain[p] ? ty : p), TYPES[0]);
    byId("curveCard").querySelector(".cmarg").textContent = gain[best] < 0.05 ? t("cv_marg_flat")
      : t("cv_marg", { list: TYPES.map((ty) => t(ty + "_s") + " " + signed(gain[ty])).join(" · ") }) + (gain[best] >= 0.1 ? " " + t("cv_marg_best", { type: t(best) }) : "");
  }

  function onCurveHover(ev) {
    if (!cvState) return;
    const r = cvState.svg.getBoundingClientRect();
    cvHoverPx = ev.clientX - r.left;
    showCurveHover(cvHoverPx);
  }

  function showCurveHover(px) {
    const { d, X, W, m, xh } = cvState;
    const frac = Math.min(1, Math.max(0, (px - m.l) / (W - m.l - m.r)));
    const v = Math.min(d.XM, Math.round(frac * d.XM / 1000) * 1000);
    xh.setAttribute("x1", X(v));
    xh.setAttribute("x2", X(v));
    xh.setAttribute("visibility", "visible");
    const tip = byId("curveCard").querySelector(".ctip");
    tip.textContent = "";
    tip.append(el("div", { class: "tiphead", text: t("cv_tip_x", { n: fmt(v) }) }));
    for (const ty of TYPES) {
      if (v > d.xmax[ty]) continue;
      tip.append(el("div", { class: "tiprow" }, el("span", { class: "lk " + ty }), el("strong", { text: interp(d.lines[ty], v).toFixed(1) }),
        el("span", { class: "tiplabel", text: t(ty) })));
    }
    tip.hidden = false;
    const tw = tip.offsetWidth;
    let left = X(v) + 12;
    if (left + tw > W) left = X(v) - 12 - tw;
    tip.style.left = Math.max(0, left) + "px";
    tip.style.top = m.t + "px";
  }

  document.addEventListener("pointerdown", (e) => {
    const card = byId("curveCard");
    if (cvHoverPx === null || !card) return;
    const plot = card.querySelector(".cplot");
    if (plot && !plot.contains(e.target)) hideCurveHover();
  });

  function hideCurveHover() {
    cvHoverPx = null;
    if (cvState) cvState.xh.setAttribute("visibility", "hidden");
    const card = byId("curveCard");
    const tip = card && card.querySelector(".ctip");
    if (tip) tip.hidden = true;
  }

  // Numeric curve table for screen readers and exact values; replan integer troop counts.
  function renderCurveTable() {
    const card = byId("curveCard");
    if (!card || !cvState) return;
    const det = card.querySelector("details.ctable");
    const box = card.querySelector(".cvtable");
    box.textContent = "";
    if (!det.open) return;
    const { d } = cvState;
    const step = d.XM > 300000 ? 50000 : 25000;
    const xs = [];
    for (let v = 0; v <= d.XM; v += step) xs.push(v);
    const vals = {};
    TYPES.forEach((ty) => { vals[ty] = curveLine(d.ev.A, cur.inv, d.ev.sp, ty, xs.filter((x) => x <= d.xmax[ty])).ys; });
    box.append(el("table", {},
      el("thead", {}, el("tr", {}, el("th", { class: "num", text: t("cv_tcol") }), TYPES.map((ty) => el("th", { class: "num", text: t(ty) })))),
      el("tbody", {}, xs.map((x, k) => el("tr", {}, el("td", { class: "num", text: fmt(x) }),
        TYPES.map((ty) => el("td", { class: "num", text: x <= d.xmax[ty] ? vals[ty][k].toFixed(1) : "—" })))))));
  }

  // ---------- Feedback submissions
  function fillFeedback() {
    const sel = $("#fbKind");
    const keep = sel.value || "idea";
    sel.textContent = "";
    for (const k of ["idea", "bug", "other"]) sel.append(el("option", { value: k, text: t("fb_" + k) }));
    sel.value = keep;
    $("#fbText").placeholder = t("fb_ph");
    updateFbCount();
  }

  function updateFbCount() {
    $("#fbCount").textContent = t("fb_count", { n: $("#fbText").value.length, max: FB_MAX });
  }

  function fbMessage(message, ok) {
    fbNotice = { message, ok };
    const msg = $("#fbMsg");
    msg.textContent = L(message);
    msg.className = "fbmsg " + (ok ? "ok" : "bad");
  }

  async function sendFeedback(ev) {
    ev.preventDefault();
    const text = $("#fbText").value.trim();
    if (text.length < 2) { fbMessage(labelMessage("fb_e_short"), false); $("#fbText").focus(); return; }
    const btn = $("#fbGo");
    btn.disabled = true;
    btn.textContent = t("fb_sending");
    try {
      const r = await fetch("/api/feedback", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: $("#fbName").value.trim(), kind: $("#fbKind").value, text, lang }) });
      let data = {};
      try { data = await r.json(); } catch (e) { /* Non-JSON response. */ }
      if (!r.ok) { fbMessage(data.error || labelMessage("e_server"), false); return; }
      $("#fbText").value = "";
      updateFbCount();
      fbMessage(labelMessage("fb_ok"), true);
    } catch (e) {
      fbMessage(labelMessage("e_network"), false);
    } finally {
      btn.disabled = false;
      btn.textContent = t("fb_send");
      if (!document.activeElement || document.activeElement === document.body) btn.focus();   // Restore focus after the feedback submit button was disabled.
    }
  }

  // ---------- Startup
  function prettify(input) {
    input.addEventListener("blur", () => { const d = digits(input.value); if (/^\d+$/.test(d)) input.value = fmt(d); });
  }

  async function start() {
    initTabs();
    $("#languageSelect").addEventListener("change", (event) => { lang = I18N.normalize(event.target.value) || "en"; applyLang(); });
    applyLang();
    try {
      const r = await fetch("/api/meta");
      meta = await r.json();
    } catch (e) { serverError(labelMessage("e_network")); return; }
    meta.heroes.forEach((h) => { owned[h.id] = { s1: "", cap: "" }; });  // Start with all heroes selected.
    applyLang();
    ["#inv_inf", "#inv_cav", "#inv_arc", "#base"].forEach((s) => prettify($(s)));
    $("#allHeroes").addEventListener("click", () => setAll(true));
    $("#noHeroes").addEventListener("click", () => setAll(false));
    $("#bulkS1").addEventListener("change", updateBulkState);
    $("#bulkApply").addEventListener("click", fillMissingSkills);
    $("#pinToggle").addEventListener("click", () => { $("#pin").type = $("#pin").type === "password" ? "text" : "password"; updatePinToggle(); });
    $("#self_rally").addEventListener("change", () => { renderAdvanced(); relabelErrors(); });
    $("#form").addEventListener("submit", submit);
    // Clear edited-field errors and mark an existing plan as outdated.
    $("#form").addEventListener("input", (e) => {
      const id = e.target.id;
      if (id === "bulkS1") return;
      if (id) fixError(id);
      if (/^inv_/.test(id) && errList.some((x) => x.id === "inv_inf" && x.msg === t("e_troops"))) fixError("inv_inf");
      markDirty();
    });
    $("#form").addEventListener("change", (e) => { if (e.target.id !== "bulkS1") markDirty(); });
    $("#fbForm").addEventListener("submit", sendFeedback);
    $("#fbText").addEventListener("input", updateFbCount);
    $("#fbName").addEventListener("input", () => { fbNameTouched = true; });
    $("#name").addEventListener("input", () => { if (!fbNameTouched) $("#fbName").value = $("#name").value; });
    const onWide = () => { if (wiBuilt) scheduleCurve(); };
    if (WIDE.addEventListener) WIDE.addEventListener("change", onWide); else WIDE.addListener(onWide);
  }

  document.addEventListener("DOMContentLoaded", start);
})();
