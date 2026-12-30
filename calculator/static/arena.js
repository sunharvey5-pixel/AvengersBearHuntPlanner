"use strict";
// ArenaAssistant page. Every calculation runs in the browser, and inputs are kept only there (see arena-store.js).
(function () {
  const T = {
    zh: {
      ar_sub: "算出打对手该用哪套阵容，也能推荐防守阵容", ar_note_title: "显示 70%，实际可能只有 40%。为什么？", ar_note: "胜率来自简化模拟：出手节奏照 10 场真实回放量过，伤害公式没有官方资料。对手属性只比估算高 5%，结果就可能反过来。", ar_assume: "看看哪些地方可能不准", ar_hide: "收起", ar_attack: "攻打对手",
      ar_attack_sub: "针对一个对手排阵", ar_defend: "防守阵容", ar_defend_sub: "让别人更难打赢你", ar_tip_title: "想涨排名？每天 {time} 结算，最后几分钟再打",
      ar_tip1: "结算时间：每天 {time}（你的当地时间），奖励只看那一刻的名次。最后 10 分钟内打完当天次数，别人就更难把你挤下去；怕来不及，提前半小时也行。", ar_tip2: "挑对手：进攻输了不扣分，但会用掉一次机会。先打比你弱、积分又比你高的人；没有合适的就换一批（可能要花钻石）。别打自己联盟的人。",
      ar_tip3: "看大师增益：战力显示绿色，只代表战力比你低，不含大师增益。点开对手，看弹窗最下面那两个等级。自己也要升：罗曼的「勇者无惧」和「万众瞩目」每级 +2% 攻击和生命，另外两个技能不影响战斗。", ar_tip4: "摆好防守：防守被打赢会扣分（有成员两场分别扣了 4 分和 5 分）。换了进攻阵容，防守也要跟着更新。", ar_mine_attack: "我的进攻阵容", ar_mine_defend: "我的防守阵容",
      ar_mine_hint: "点头像，按顺序上阵，位置和游戏里摆阵容的页面一样。点两个位置可以互换。", ar_next: "点头像，放到：{slot}", ar_marked: "已选中{slot}：点另一个位置互换，或点头像换人", ar_full: "5 人已上阵。其他能用的英雄也点上，推荐时可以换上：点 1 下 ● 和主力一样强，2 下 ◐ 练了一半，3 下取消。",
      ar_full_foe: "5 个位置已选满。左右和弹窗不一样时，点两个位置互换。", ar_empty: "空", ar_again: "重新选", ar_extra: "备选", ar_drop: "移除", ar_main: "和主力一样强", ar_half: "练了一半", ar_numbers: "英雄攻击（选填，填了准很多）",
      ar_numbers_hint: "最省事的填法：每个英雄只抄英雄面板上的「攻击」，防御、生命和技能等级会自动推算。不想抄，就点名字下面的按钮选练度，但误差会大很多。", ar_more: "防御、生命、讨伐技能、专属装备（选填）", ar_auto: "自动", ar_saved: "已自动保存在这台设备上", ar_unsaved: "浏览器不允许保存，关闭页面后数据会丢失",
      ar_restored: "已恢复你 {date} 填的数据，有变化记得更新", ar_export: "复制我的数据", ar_import: "粘贴数据", ar_clear: "清空", ar_clear_sure: "再点一次，确认清空", ar_paste: "把另一台设备上复制的数据粘贴到这里", ar_paste_go: "载入", ar_pasted: "已载入",
      ar_paste_bad: "这段内容不是 ArenaAssistant 的数据", ar_atk: "攻击", ar_def: "防御", ar_hp: "生命", ar_skill: "技能 {n}", ar_gear: "专属装备等级", ar_locked: "未解锁", ar_foe: "对手阵容",
      ar_foe_hint: "点开对手，把弹窗里的 5 个英雄从左到右依次点上。战场上双方面对面，看起来左右相反；页面已经算进去了，不用自己调换。也可以先点下面的现成阵容，再照弹窗改左右。", ar_recent: "最近的对手", ar_recent_rates: "最近的对手（数字是方案 1 的估算胜率，先打高的）", ar_common: "竞技场里的真实阵容", ar_slot0: "前排左", ar_slot1: "前排右", ar_slot2: "后排左",
      ar_slot3: "后排中", ar_slot4: "后排右", ar_power: "阵容战力", ar_master_esc: "大师增益 1：护卫", ar_master_hero: "大师增益 2：英雄", ar_likeme: "和我一样", ar_versus_hint: "这四项很影响胜率。对手的都能在弹窗里查到：战力在上面；大师增益在最下面，从左到右是 1 和 2，没有的选 Lv0；专属装备要点放大镜，看每个英雄第一件装备上的「+数字」，选大概的平均值。自己的大师增益是大师罗曼的技能：1 是「勇者无惧」，2 是「万众瞩目」。",
      ar_details: "对手的技能、专属装备和属性（选填）", ar_raid: "会来打你的阵容", ar_raid_hint: "你的防守会和下面每套阵容对打，结果取平均。对手的练度按你练得最好的 5 个英雄算，而且会针对你调整左右站位。", ar_beaten: "加入打赢过你的阵容（选填）",
      ar_beaten_hint: "在竞技场「记录」里点摄像机图标看回放：画面下方、蓝色的一边是进攻你的人。照抄这 5 个英雄，选满后自动加入。别抄点头像看到的「防守阵容」，那不一定是打赢你的那套。", ar_beaten_list: "打赢过你的阵容", ar_run: "计算推荐阵容", ar_run_defend: "推荐防守阵容", ar_cancel: "取消", ar_progress: "正在计算… {p}%", ar_e_mine: "请选满自己的 5 个英雄。",
      ar_e_number: "{hero}：请填写有效的数字，或留空。", ar_e_foe: "请选满对手的 5 个英雄。", ar_e_power: "战力填得不对：请填有效数字（12.1M 可以照抄）。填了对手的，也要填自己的。", ar_e_load: "英雄数据加载失败，请刷新页面再试。", ar_plan: "方案 {n}", ar_win: "估算胜率",
      ar_hold: "同练度守住率", ar_near: "对手属性高 5% 时 {a}，低 5% 时 {b}", ar_range: "换不同假设时：{a} 至 {b}", ar_steady: "各组假设下都一样", ar_worst: "最怕这几套阵容", ar_go_yes: "可以打：对手属性就算比估算高 5%，估算胜率仍有 {a}。",
      ar_go_lean: "说不准，偏能赢：对手属性高 5% 时 {a}，低 5% 时 {b}。", ar_go_risk: "说不准，偏会输：对手属性高 5% 时 {a}，低 5% 时 {b}。", ar_go_no: "先别打：对手属性就算比估算低 5%，估算胜率也只有 {b}。换个对手，或换一批再看；快结算时还有次数，就挑胜率最高的打。",
      ar_go_unknown: "还不能判断打不打得过：没填双方战力，这里把对手当成和你一样强。站位建议仍可参考。", ar_go_defend: "把方案 1 照着摆到竞技场右下角的「防守」里，左右和这里一样。别人点开你的头像，看到的左右会反过来，这是正常的。", ar_no_master: "对手没填的大师增益或专属装备，按和你一样算。", ar_unusual: "前排不是两个盾兵，和多数攻略不同，请谨慎采用。",
      ar_unstable: "结果不稳定：换一种假设，胜率或名次就会明显变化。请先小范围试打再决定。", ar_stale: "输入已修改，请重新计算。", ar_guessed: "你有 {n} 个英雄没填攻击，只按练度粗略估算。填上攻击，推荐会准很多。", ar_front: "前排平均坚持 {n} 秒", ar_control: "控制对手共 {n} 秒", ar_try: "换位试算",
      ar_try_hint: "点两个位置互换，或在下方更换英雄。", ar_tap_hint: "点两个位置可以互换。", ar_restore: "恢复我的阵容", ar_keep: "你的阵容就是方案 1，不用换。", ar_same: "这就是方案 1。", ar_close: "和方案 1 差不多，相差不到 5 个百分点。", ar_diff: "与方案 1 相差 {d} 个百分点",
      ar_use: "用这套试算", ar_adopt: "设为我的阵容", ar_copy: "复制对局", ar_copied: "已复制。打完填上输赢，发给管理员，可以帮忙校准。", ar_actual: "实际结果（胜 / 负）：", ar_us: "我方", ar_them: "对手", ar_est_tag: "估算",
      ar_as1: "出手节奏和时限：游戏里没写，是照 10 场真实回放量的。大约每秒普攻一次；第一个技能开局 5 到 6 秒放（耶格尔约 9 秒），之后每 10 秒一次；盾兵和骑兵换目标时要先走约 2 秒。第二、三个技能只看清了马林的（约 5 秒一次），其他英雄照这个估算。时限没查到，这里 90 秒没打完，算进攻方输。", ar_as2: "先打谁：双方面对面，开局都先打正对面的前排。在你摆阵容的页面上看，进攻和防守都一样：前排右要挨 3 个人打；前排倒下后，后排从右边或中间开始挨打，后排左多半最后倒（10 场真实回放里，防守方有 7 场是这样）。对手的弹窗左右相反：你的 3 个人先打的是他的前排左。",
      ar_as3: "没填的数值：防御和生命按英雄的基础比例从攻击推算；技能等级按练度推算（练得好的 5 级，差一些的 3 级或 2 级）；「练了一半」按主力的 75% 算。对手没填，就当作和你练得最好的 5 个英雄一样；填了双方战力，就把战力换算成属性：战力高 10%，属性大约只高 6%。", ar_as4: "大师增益：罗曼的「勇者无惧」每级给护卫 +2% 攻击和生命，「万众瞩目」每级给英雄 +2%，只在竞技场战斗里生效，也不算在战力里。对手的没填，就当作和你一样。",
      ar_as5: "兵种克制：官方问答说竞技场里兵种没有优势，所以默认不算。有攻略说克制时伤害 +10%，只当作一种备选假设。", ar_as6: "护卫：每个英雄带 10 个（英雄 70 级起），攻击、防御、生命各是英雄的三分之一，不用另外填写。单体攻击打到谁，没有找到资料；这里让 1 个英雄分到的攻击和 6 个护卫一样多。护卫打出的伤害也比属性看上去小：这里盾兵和骑兵的护卫只算 25%，弓兵的算 60%。赫尔加会冲到护卫前面，常常最先倒，所以挨打按 3 倍算。这样算，和 10 场真实回放最接近。范围技能也会打到护卫。",
      ar_as7: "专属装备：1、3、5、7、9 级提升竞技场用的讨伐技能；2、4、6、8、10 级提升远征技能，不影响竞技场。", ar_as8: "来打你的阵容：都是 2026 年 12 月底在一个竞技场里看到的真实阵容，有第 1、2 名的，其余大多打赢过真实的防守。打你的人能先看到你的防守，所以每套都会换成最克你的左右站位。",
      ar_as9: "胜率和区间：胜率是 {n} 组假设的平均值，例如防御的作用更大或更小、英雄本人挨打更多或更少；区间是其中最低和最高的一组。胜率相差不到 3 个百分点时，优先推荐前排是两个盾兵的阵容。拿 10 场真实回放试算，胜方都算对了；但这些对局全是进攻方赢，还不能证明胜率的数字准。", ar_as10: "资料来源：技能和基础属性来自玩家网站 kingshotguide.com 和 kingshot.net。2026-12-30 在游戏里核对了全部 22 个英雄的技能，改正了 2 处；基础属性抽查了 9 个英雄，都对得上。只包含第 1 到 3 代英雄。",
      copied: "已复制", copy_fail: "复制失败，请手动复制。", inf: "盾兵", cav: "骑兵", arc: "弓兵",
    },
    en: {
      ar_sub: "Find the best lineup against an opponent, and a defense that is harder to beat", ar_note_title: "It says 70%, but it could be 40%. Why?",
      ar_note: "Win rates come from a simplified simulation. Its timing was measured in ten real replays, but no official source was found for the damage formula. If the opponent's stats are just 5% higher than estimated, the result can flip.",
      ar_assume: "See what could be wrong", ar_hide: "Hide", ar_attack: "Attack", ar_attack_sub: "Lineup against one opponent", ar_defend: "Defense", ar_defend_sub: "Make yourself harder to beat",
      ar_tip_title: "Climb the ranking: rewards are set at {time}, so fight in the last minutes",
      ar_tip1: "Timing: rewards follow your rank at {time} your local time every day, and only that moment counts. If you use your battles in the last 10 minutes, others have less time to push you down. Half an hour earlier also works if you are busy.",
      ar_tip2: "Choosing opponents: losing an attack costs no points, only one attempt. Pick opponents who are weaker than you but have more points. If there are none, refresh (this may cost gems). Don't attack your own alliance.",
      ar_tip3: "Master Bonus: green Power only means lower Power, and Power leaves out the Master Bonus. Open the opponent and check the two levels at the bottom of the window. Raise yours too: Roman's Teacher of Champions and One Desire add 2% Attack and Health per level. His other two skills don't affect battles.",
      ar_tip4: "Your defense: you lose points when someone beats it (one member lost 4 and 5 points in two battles). Update your defense whenever your attack lineup changes.",
      ar_mine_attack: "My attack lineup", ar_mine_defend: "My defense lineup", ar_mine_hint: "Tap portraits to place your heroes in order, in the same places as on the game's lineup screen. Tap two positions to swap them.",
      ar_next: "Tap a portrait to place at: {slot}", ar_marked: "{slot} selected: tap another position to swap, or a portrait to replace",
      ar_full: "All 5 are placed. Tap other heroes you can use, so the recommendation may swap them in: 1 tap ● as strong as my best, 2 taps ◐ half developed, 3 taps to remove.",
      ar_full_foe: "All 5 positions are filled. If left and right differ from the window, tap two positions to swap them.", ar_empty: "Empty", ar_again: "Start over", ar_extra: "Reserve", ar_drop: "Remove",
      ar_main: "As strong as my best", ar_half: "Half developed", ar_numbers: "Hero Attack (optional, but much more accurate)",
      ar_numbers_hint: "The quickest way: copy only Attack from each hero screen. Defense, Health and skill levels are worked out from it. If you'd rather not, tap the button under a name to say how developed the hero is, but that is far less accurate.",
      ar_more: "Defense, Health, Conquest skills, exclusive gear (optional)", ar_auto: "Auto", ar_saved: "Saved automatically on this device",
      ar_unsaved: "This browser doesn't allow saving. Your inputs are lost when the page closes", ar_restored: "Your inputs from {date} are back. Update them if anything changed", ar_export: "Copy my data",
      ar_import: "Paste data", ar_clear: "Clear all", ar_clear_sure: "Tap again to clear everything", ar_paste: "Paste the data you copied on another device", ar_paste_go: "Load", ar_pasted: "Loaded",
      ar_paste_bad: "This text isn't ArenaAssistant data", ar_atk: "Attack", ar_def: "Defense", ar_hp: "Health", ar_skill: "Skill {n}", ar_gear: "Exclusive gear level", ar_locked: "Locked",
      ar_foe: "Opponent lineup",
      ar_foe_hint: "Open the opponent and tap the 5 heroes in the Defensive Lineup window from left to right. In battle the two sides face each other, so left and right look reversed. The page already takes care of that. You can also start from a ready-made lineup below and correct left and right.",
      ar_recent: "Recent opponents", ar_recent_rates: "Recent opponents (estimated win rate of option 1; fight the highest first)", ar_common: "Real lineups from the arena", ar_slot0: "Front left",
      ar_slot1: "Front right", ar_slot2: "Back left", ar_slot3: "Back middle", ar_slot4: "Back right", ar_power: "Lineup Power", ar_master_esc: "Master Bonus 1: escorts",
      ar_master_hero: "Master Bonus 2: heroes", ar_likeme: "Same as me",
      ar_versus_hint: "These four matter a lot. The opponent's are all in their window. Power is at the top. The Master Bonus is at the bottom, 1 and 2 from left to right (Lv0 if one is missing). For exclusive gear, tap the magnifier: each hero's first item shows a number with a +, so choose the rough average. Your own Master Bonus comes from skills of Master Roman: 1 is Teacher of Champions, 2 is One Desire.",
      ar_details: "Opponent skills, exclusive gear and stats (optional)", ar_raid: "Lineups that attack you",
      ar_raid_hint: "Your defense fights each lineup below, and the results are averaged. The attackers count as developed as your five best heroes, and they rearrange left and right against you.",
      ar_beaten: "Add a lineup that beat you (optional)", ar_beaten_hint: "In your arena battle log, tap the camera icon to watch the replay. The blue side at the bottom is the attacker: copy those 5 heroes. The lineup is added once all 5 are chosen. Don't copy the Defensive Lineup window behind their portrait: they may have attacked with other heroes.",
      ar_beaten_list: "Lineups that beat you", ar_run: "Find the best lineup", ar_run_defend: "Find the best defense", ar_cancel: "Cancel", ar_progress: "Calculating… {p}%",
      ar_e_mine: "Choose all 5 of your own heroes.", ar_e_number: "{hero}: enter valid numbers, or leave them blank.", ar_e_foe: "Choose all 5 opponent heroes.",
      ar_e_power: "Check the Powers: enter valid numbers (12.1M is fine). If you enter the opponent's Power, enter your own too.", ar_e_load: "Hero data could not be loaded. Refresh the page and try again.",
      ar_plan: "Option {n}", ar_win: "Estimated win rate", ar_hold: "Holds against equals", ar_near: "{a} if the opponent's stats are 5% higher, {b} if 5% lower",
      ar_range: "Under other assumptions: {a} to {b}", ar_steady: "The same under every set of assumptions", ar_worst: "Holds worst against",
      ar_go_yes: "Go for it: even if the opponent's stats are 5% higher than estimated, the estimated win rate is still {a}.",
      ar_go_lean: "Uncertain, leaning towards a win: {a} if the opponent's stats are 5% higher, {b} if 5% lower.",
      ar_go_risk: "Uncertain, leaning towards a loss: {a} if the opponent's stats are 5% higher, {b} if 5% lower.",
      ar_go_no: "Not yet: even if the opponent's stats are 5% lower than estimated, the estimated win rate is only {b}. Choose another opponent or refresh. If you still have battles left near the end, take the one with the highest win rate.",
      ar_go_unknown: "Can't tell yet whether you can win: without both Powers, the opponent counts as strong as you. The positions are still useful.",
      ar_go_defend: "Set option 1 as your defense in the arena (bottom right), left and right exactly as shown here. Others see it mirrored when they tap your portrait. That is normal.", ar_no_master: "Master Bonus or exclusive gear levels left blank for the opponent count as the same as yours.",
      ar_unusual: "Without two infantry in front, this differs from most guides. Use it with care.",
      ar_unstable: "Unstable result: the win rate or ranking changes noticeably under other assumptions. Try it in a few battles before relying on it.", ar_stale: "Inputs changed. Calculate again.",
      ar_guessed: "{n} of your heroes have no Attack and are only roughly estimated. Enter Attack for a much better recommendation.", ar_front: "Front row lasts {n} s on average",
      ar_control: "Opponents disabled for {n} s in total", ar_try: "Try other positions", ar_try_hint: "Tap two positions to swap them, or change heroes below.",
      ar_tap_hint: "Tap two positions to swap them.", ar_restore: "Back to my lineup", ar_keep: "Your lineup is already option 1. No change needed.", ar_same: "This is option 1.",
      ar_close: "About the same as option 1: less than 5 percentage points apart.", ar_diff: "{d} percentage points compared with option 1", ar_use: "Try this lineup", ar_adopt: "Use as my lineup",
      ar_copy: "Copy battle", ar_copied: "Copied. After the battle, add the result and send it to the administrator to help calibrate this tool.", ar_actual: "Actual result (win / loss):", ar_us: "Mine",
      ar_them: "Opponent", ar_est_tag: "estimated",
      ar_as1: "Timing and time limit: the game doesn't show them, so ten real replays were measured. There is about one basic attack a second. The first skill comes after 5 to 6 seconds (Jaeger's after about 9) and then every 10 seconds. Infantry and cavalry walk for about 2 seconds to reach a new target. Of the second and third skills, only Marlin's could be timed (about every 5 seconds), and other heroes are assumed to be the same. No time limit was found. Here the attacker loses after 90 seconds.",
      ar_as2: "Who attacks whom: the two sides face each other, and everyone starts with the front hero opposite. On the screens where you set up your lineups, attack and defense work the same way: 3 enemies start on your front right. Once the front row falls, the back row is attacked from the right or from the middle, and back left usually lasts longest (it did for 7 of 10 defenders in real replays). The opponent's window is mirrored: there, 3 of your heroes start on the front left.",
      ar_as3: "Blank values: Defense and Health follow from Attack, in the ratio of the hero's base stats. Skill levels follow from development (5 for well-developed heroes, 3 or 2 for others), and half developed means 75% of your best. An opponent without numbers counts as developed as your five best heroes. When you enter both Powers, they are converted into stats: 10% more Power means only about 6% better stats.",
      ar_as4: "Master Bonus: two of Roman's skills. Each level gives +2% Attack and Health: Teacher of Champions to escorts, One Desire to heroes. They work in arena battles only, and Power doesn't include them. If the opponent's levels are blank, they count as the same as yours.",
      ar_as5: "Troop types: the official FAQ says no type has an advantage in the arena, so none is counted by default. Some guides say +10% damage, which is only one of the other assumptions tried.",
      ar_as6: "Escorts: every hero brings 10 (from hero level 70), each with a third of the hero's Attack, Defense and Health, so there is nothing extra to enter. No source says whom a single-target attack hits. Here a hero draws as many of these hits as 6 escorts. Escorts also deal less damage than their stats suggest: 25% is counted for infantry and cavalry, and 60% for archers. Helga rides ahead of her escorts and often falls first, so she draws three times as many hits. With these values the simulation comes closest to ten real replays. Area skills hit escorts too.",
      ar_as7: "Exclusive gear: levels 1, 3, 5, 7 and 9 raise the Conquest skill used in the arena. Levels 2, 4, 6, 8 and 10 raise the Expedition skill, which has no effect here.",
      ar_as8: "Lineups that attack you: real lineups seen in one arena at the end of December 2026. Two belong to ranks 1 and 2, and most of the others have beaten a real defense. Attackers can look at your defense first, so each lineup takes the left-right order that works best against you.",
      ar_as9: "Win rate and range: the win rate is the average over {n} sets of assumptions, such as Defense counting for more or less and heroes taking more or fewer of the hits. The range shows the lowest and highest of them. If win rates are less than 3 percentage points apart, a lineup with two infantry in front is recommended first. In ten real replays the winner was right every time. The attacker had won all of them, though, so this doesn't prove that the percentages are right.",
      ar_as10: "Sources: skills and base stats come from the fan sites kingshotguide.com and kingshot.net. On 2026-12-30 the skills of all 22 heroes were checked in the game and two details were corrected; the base stats of nine heroes were checked too, and all matched. Only generation 1 to 3 heroes are included.",
      copied: "Copied", copy_fail: "Couldn't copy. Please copy it manually.", inf: "Infantry", cav: "Cavalry", arc: "Archers",
    },
  };

  const I18N = window.BearI18n, NI = window.BearNumbers, DATA = window.ArenaData, ENGINE = window.ArenaEngine, STORE = window.ArenaStore;
  for (const code of Object.keys(I18N.ui)) T[code] = I18N.ui[code];
  T["zh-Hant"] = Object.fromEntries(Object.entries(T.zh).map(([k, v]) => [k, I18N.toHant(v)]));
  let lang = I18N.pageLanguage();
  const menu = document.getElementById("languageSelect");

  const TYPES = ["inf", "cav", "arc"], STATS = ["atk", "def", "hp"], SLOTS = [0, 1, 2, 3, 4], KEY = "arena", SEEN = "arena-assumptions-seen";
  let heroes = [], byHero = {};
  // Every lineup being entered works the same way. ids: heroes in slot order. picked: the marked position, or null.
  // typed: hero id -> numbers as typed, so they stay with a hero who moves; attack and defend share the member's own heroes.
  const lineup = (key, typed) => ({ key, ids: STORE.nobody(), picked: null, typed, open: new Set(), ...STORE.side() });
  // attack.of: the lineup that was placed when the own Power was typed. The Power still describes that one after a hero was swapped.
  const own = {}, attack = Object.assign(lineup("us", own), { of: STORE.nobody() }), defend = lineup("us", own), them = lineup("foe", {}), beat = lineup("beat", {});
  let defending = false, day = "";                   // day: when the own data last changed, as YYYYMMDD.
  let vs = [], by = [];                              // Opponents met lately, and lineups that beat the own defense.
  let errors = [], job = null, stale = false, saver = 0;
  const rates = new Map();                           // Best win rate per opponent, until the own data change.
  let found = null;                                  // { defending, pool, foes, guessed, estimated, best, current, unstable }
  let trial = null;                                  // { ids, result, picked }: the first card, which starts as the own lineup.
  const mine = () => (defending ? defend : attack);

  const byId = (id) => document.getElementById("ar-" + id);
  const t = (key, args) => String(T[lang][key] ?? T.en[key]).replace(/\{(\w+)\}/g, (_, k) => args[k]);
  const name = (id) => I18N.heroName(byHero[id], lang);
  const locale = () => (lang === "ar" ? "ar-u-nu-latn" : lang === "zh-Hant" ? "zh-TW" : lang);
  const fmt = (n, digits = 0) => Number(n).toLocaleString(locale(), { maximumFractionDigits: digits });
  const digitsOf = (text) => String(power(text) || ""), shown = (digits) => (digits ? fmt(digits) : "");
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
    e.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== false && x !== ""));
    return e;
  }
  const button = (text, onclick, attrs) => el("button", { type: "button", class: "btn small", text, onclick, ...attrs });
  // options: [value, text] pairs, or { group, list } for a titled group of pairs.
  function select(options, value, onchange, attrs) {
    const option = ([v, text]) => el("option", { value: v, text });
    const s = el("select", { ...attrs, onchange: (e) => onchange(e.target.value) },
      options.map((o) => (o.group ? el("optgroup", { label: o.group }, o.list.map(option)) : option(o))));
    s.value = value;
    return s;
  }
  const levels = (max, zero) => Array.from({ length: max + 1 }, (_, i) => [String(i), i ? "Lv" + i : zero]);
  const portrait = (id) => el("img", { src: `/static/heroes/${id}.png`, alt: "", width: 42, height: 53, decoding: "sync" });
  const mini = (ids) => el("span", { class: "amini", role: "img", "aria-label": ids.map(name).join(", ") },
    ids.map((id) => el("img", { src: `/static/heroes/${id}.png`, alt: "", title: name(id), width: 25, height: 32 })));
  const byType = (list) => TYPES.map((ty) => [ty, list.filter((h) => h.type === ty)]).filter(([, group]) => group.length);
  const heroOptions = (list) => byType(list).map(([ty, group]) => ({ group: t(ty), list: group.map((h) => [h.id, name(h.id)]) }));

  // ---------- Saved inputs: only in this browser, as the text that members can also copy
  const storage = (key, value) => {                  // Reads without a value, writes with one. Storage may be unavailable.
    try { return value === undefined ? localStorage.getItem(key) || "" : (localStorage.setItem(key, value), true); } catch (e) { return ""; }
  };
  const dataText = () => STORE.encode({ day, us: attack.ids, def: defend.ids, power: digitsOf(attack.power), of: attack.of, master: attack.master, gear: attack.gear, typed: own, vs, by }, NI.integer);
  function saveNow() {
    clearTimeout(saver);
    byId("saved").textContent = t(storage(KEY, dataText()) ? "ar_saved" : "ar_unsaved");
  }
  function load(text) {
    const state = STORE.decode(text);
    if (!state) return false;
    const known = (ids) => ids.map((id) => (byHero[id] ? id : "")), whole = (x) => x.ids.every((id) => byHero[id]);
    ({ day, vs, by } = state);
    attack.ids = known(state.us); defend.ids = known(state.def); vs = vs.filter(whole); by = by.filter(whole);
    attack.power = shown(state.power); attack.of = known(state.of); attack.master = state.master; attack.gear = state.gear;
    for (const h of heroes) own[h.id] = state.typed[h.id] || STORE.hero();
    attack.picked = defend.picked = null;
    byId("numbers").open = attack.ids.some((id) => !id || !typedAny(own[id]));  // Returning members see just their lineup.
    return true;
  }
  function changed(side) {
    if (isMine(side)) {
      const now = new Date(), two = (n) => String(n).padStart(2, "0");
      day = `${now.getFullYear()}${two(now.getMonth() + 1)}${two(now.getDate())}`;
      if (rates.size) { rates.clear(); renderQuick(); }
    }
    clearTimeout(saver);
    saver = setTimeout(saveNow, 400);
    stopJob();
    if (found && !stale) { stale = true; renderResult(); }
  }

  // ---------- Lineups: formation and portraits
  function board(ids, onpick, picked) {
    return el("div", { class: "aboard" }, SLOTS.map((slot) => {
      const id = ids[slot];
      return el(onpick ? "button" : "div", {
        type: onpick ? "button" : null, class: `aslot s${slot} ${id ? byHero[id].type : ""}`, "data-slot": slot,
        "aria-pressed": onpick ? String(picked === slot) : null, onclick: onpick ? () => onpick(slot) : null,
      }, id ? portrait(id) : el("span", { class: "anobody", text: "+" }), el("b", { text: id ? name(id) : t("ar_empty") }), el("small", { text: t("ar_slot" + slot) }));
    }));
  }
  // The first tap marks a position, the second trades places with it. Returns whether the lineup changed.
  function tapSlot(side, slot) {
    const a = side.picked;
    side.picked = a === null ? slot : null;
    if (a === null || a === slot) return false;
    [side.ids[a], side.ids[slot]] = [side.ids[slot], side.ids[a]];
    return true;
  }
  const isMine = (side) => side.typed === own;
  const typedAny = (s) => STATS.some((k) => s[k].trim());
  // Own heroes outside the current lineup who may be swapped in: chosen ones and those in the other own lineup.
  const isExtra = (id) => !mine().ids.includes(id) && (own[id].on || attack.ids.includes(id) || defend.ids.includes(id));
  function tapHero(side, id) {
    const { ids } = side, at = ids.indexOf(id), slot = side.picked, s = side.typed[id];
    // An own hero who leaves stays available when numbers were typed. Numbers of an opponent never carry over to the next one.
    const leave = (gone) => {
      if (!gone) return;
      if (isMine(side)) own[gone].on = typedAny(own[gone]); else side.typed[gone] = STORE.hero();
    };
    if (slot !== null) {
      if (at >= 0) ids[at] = ids[slot]; else leave(ids[slot]);  // Already placed: the two trade places.
      ids[slot] = id;
    } else if (at >= 0) { ids[at] = ""; leave(id); }
    else if (ids.includes("")) ids[ids.indexOf("")] = id;
    else if (!isMine(side)) return;
    else if (!isExtra(id)) { s.on = true; s.half = false; }     // Reserves: fully developed, half developed, not used.
    else if (!s.half && !typedAny(s)) s.half = true;
    else s.on = s.half = false;
    side.picked = null;
    placed(side, `[data-hero="${id}"]`);
  }
  function setFoe(x) {
    them.ids = x.ids.slice(); them.power = shown(x.power); them.master = x.master.slice(); them.gear = x.gear; them.picked = null;
    for (const h of heroes) them.typed[h.id] = STORE.hero();
    renderVersus();
  }
  function placed(side, focus) {
    if (side === beat) {
      if (beat.ids.includes("")) { renderSide(beat, focus); return; }
      by = STORE.remember(by, { ids: beat.ids });
      beat.ids = STORE.nobody();
      renderRaiders();
    }
    changed(side);
    renderSide(side, focus);
  }
  function hint(side) {
    if (side.picked !== null) return t("ar_marked", { slot: t("ar_slot" + side.picked) });
    const next = side.ids.indexOf("");
    return next >= 0 ? t("ar_next", { slot: t("ar_slot" + next) }) : t(isMine(side) ? "ar_full" : "ar_full_foe");
  }
  function picker(side) {
    return el("div", { class: "apicker" }, byType(heroes).flatMap(([, group]) => group).map((h) => {
      const on = side.ids.includes(h.id), extra = isMine(side) && isExtra(h.id), half = extra && !typedAny(own[h.id]) && own[h.id].half;
      return el("button", { type: "button", class: `ahero ${h.type}${on ? " on" : extra ? " extra" : ""}`, "data-hero": h.id,
        "aria-pressed": String(on || extra), onclick: () => tapHero(side, h.id) },
        portrait(h.id), el("span", { text: name(h.id) }), extra && el("span", { class: "vh", text: t(half ? "ar_half" : "ar_main") }),
        (on || extra) && el("small", { "aria-hidden": "true", text: on ? "✓" : half ? "◐" : "●" }));
    }));
  }
  function renderSide(side, focus) {
    const box = byId(side.key);
    const again = !isMine(side) && side.ids.some(Boolean) && el("button", { type: "button", class: "linkbtn", text: t("ar_again"), onclick: () => {
      if (side === them) setFoe({ ids: STORE.nobody(), ...STORE.side() }); else { side.ids = STORE.nobody(); side.picked = null; }
      placed(side, "[data-hero]");
    } });
    box.replaceChildren(el("p", { class: "ahint", role: "status" }, el("span", { text: hint(side) }), again),
      board(side.ids, (slot) => { const moved = tapSlot(side, slot); (moved ? placed : renderSide)(side, `[data-slot="${slot}"]`); }, side.picked), picker(side));
    if (side !== beat) renderRows(side);
    if (focus) box.querySelector(focus).focus({ preventScroll: true });
  }

  // ---------- Numbers
  function row(side, id, slot) {
    const s = side.typed[id], def = DATA.HEROES[id];
    const field = (label, control, wide) => el("label", { class: wide && "awide" }, label, control);
    // Without numbers, one tap says how developed an own hero is. The portraits show the same marks.
    const grade = isMine(side) && el("button", { type: "button", class: "agrade", onclick: () => { s.half = !s.half; mark(); changed(side); } });
    const show = () => { if (grade) { grade.textContent = t(s.half ? "ar_half" : "ar_main"); grade.hidden = typedAny(s); } };
    const mark = () => { show(); byId(side.key).querySelector(".apicker").replaceWith(picker(side)); };
    const number = (k) => {
      const input = el("input", { inputmode: "numeric", autocomplete: "off", maxlength: 14, "data-stat": k, oninput: (e) => { s[k] = e.target.value; if (grade && grade.hidden !== typedAny(s)) mark(); changed(side); } });
      input.value = s[k];
      return field(t("ar_" + k), input);
    };
    const level = (label, options, value, set, wide) => field(label, select(options, value, (v) => { set(v); changed(side); }), wide);
    // Blank gear: the level for all heroes from the comparison table. Without one, own gear counts as locked.
    const locked = isMine(side) && !attack.gear, gears = [["", t(locked ? "ar_locked" : "ar_auto")], ...levels(10, t("ar_locked")).slice(locked ? 1 : 0)];
    show();
    return el("div", { class: "arow " + byHero[id].type, "data-row": id }, portrait(id),
      el("div", { class: "awho" }, el("b", { text: name(id) }), slot >= 0 ? el("small", { text: t("ar_slot" + slot) })
        : el("small", {}, t("ar_extra") + " ", own[id].on && el("button", { type: "button", class: "linkbtn", text: t("ar_drop"), onclick: () => { own[id].on = false; placed(side, `[data-hero="${id}"]`); } })), grade),
      number("atk"),
      el("details", { class: "more", open: side.open.has(id), ontoggle: (e) => { if (e.target.open) side.open.add(id); else side.open.delete(id); } },
        el("summary", { text: t("ar_more") }),
        el("div", { class: "afields" }, number("def"), number("hp"),
          def.skills.map((_, i) => level(t("ar_skill", { n: i + 1 }), [["", t("ar_auto")], ...levels(5, t("ar_locked"))], s.skills[i], (v) => { s.skills[i] = v; })),
          def.gear && level(t("ar_gear"), gears, locked && s.gear === "0" ? "" : s.gear, (v) => { s.gear = v; }, true))));
  }
  function renderRows(side) {
    const extras = isMine(side) ? heroes.filter((h) => isExtra(h.id)).map((h) => h.id) : [];
    byId(side.key + "Rows").replaceChildren(...[...side.ids.filter(Boolean), ...extras].map((id) => row(side, id, side.ids.indexOf(id))));
  }
  // The figures from the opponent's Defensive Lineup window next to the member's own.
  // Master Bonus levels are stored as [hero, escort], but the game shows the icon for escorts first.
  const MASTERS = [["ar_master_esc", 1], ["ar_master_hero", 0]];
  function renderVersus() {
    const label = (key, side) => `${t(key)} · ${t(side === them ? "ar_them" : "ar_us")}`;
    const strength = (side) => {
      const input = el("input", { inputmode: "text", autocomplete: "off", maxlength: 18, placeholder: side === them ? "12.1M" : "", "aria-label": label("ar_power", side),
        oninput: (e) => { side.power = e.target.value; if (side === attack) attack.of = attack.ids.slice(); changed(side); } });
      input.value = side.power;
      return input;
    };
    const pick = (side, key, value, set) => select([["", side === them ? t("ar_likeme") : "—"], ...levels(10, "Lv0")], value, (v) => { set(v); changed(side); }, { "aria-label": label(key, side) });
    const bonus = (side, key, i) => pick(side, key, side.master[i], (v) => { side.master[i] = v; });
    const gear = (side) => pick(side, "ar_gear", side.gear, (v) => { side.gear = v; renderRows(side); });
    byId("versus").replaceChildren(el("span"), el("b", { text: t("ar_us") }), el("b", { text: t("ar_them") }),
      el("span", { text: t("ar_power") }), strength(attack), strength(them),
      ...MASTERS.flatMap(([key, i]) => [el("span", { text: t(key) }), bonus(attack, key, i), bonus(them, key, i)]),
      el("span", { text: t("ar_gear") }), gear(attack), gear(them));
  }

  // ---------- Opponents
  const chips = (title, list, more, ontap) => list.length > 0 && el("div", { class: "achips" }, el("span", { class: "help", text: title }), list.map((x) =>
    el(ontap ? "button" : "span", { type: ontap ? "button" : null, class: "achip", onclick: ontap ? () => ontap(x) : null }, mini(x.ids), more && more(x))));
  const COMMON = DATA.COMMON.map((ids) => ({ ids, ...STORE.side() }));
  function renderQuick() {
    const fill = (x) => { setFoe(x); placed(them, '[data-slot="0"]'); };
    const known = (x) => [x.power && fmt(x.power / 1e6, 1) + "M", rates.has(STORE.foe(x)) && el("b", { text: rate(rates.get(STORE.foe(x))) })];
    byId("quick").replaceChildren(...[chips(t(rates.size ? "ar_recent_rates" : "ar_recent"), vs, known, fill), chips(t("ar_common"), COMMON, null, fill)].filter(Boolean));
  }
  // Lineups that beat the own defense come first; common strong ones fill up the rest.
  const raiders = () => [...by, ...COMMON.filter((x) => !by.some((y) => y.ids.join() === x.ids.join()))].slice(0, 8);
  function renderRaiders() {
    const drop = (x) => el("button", { type: "button", class: "adrop", "aria-label": t("ar_drop"), text: "×", onclick: () => { by = by.filter((y) => y !== x); changed(beat); renderRaiders(); } });
    byId("raiders").replaceChildren(...[chips(t("ar_beaten_list"), by, drop), chips(t("ar_common"), raiders().slice(by.length))].filter(Boolean));
  }

  // ---------- Reading the form
  function number(text, max) {
    const d = NI.integer(text), n = d ? Number(d) : NaN;
    return n >= 1 && n <= max ? n : null;
  }
  // The game shortens the Power of opponents: "12.1M".
  const UNITS = { k: 1e3, m: 1e6, b: 1e9, "万": 1e4, "萬": 1e4, "만": 1e4, "亿": 1e8, "億": 1e8, "억": 1e8 };
  function power(text) {
    const [, digits, unit] = /^(.*?)\s*([kmb万萬만亿億억]?)$/i.exec(String(text).normalize("NFKC").trim());
    // With a unit, a single separator is a decimal point in every language.
    const n = unit ? NI.decimal(digits.replace(",", "."), "en") * UNITS[unit.toLowerCase()] : Number(NI.integer(digits) || NaN);
    return n > 0 && n <= 1e12 ? Math.round(n) : null;
  }
  // like: { skill, gear } for levels left blank; own blank skill levels stay open until the development is known.
  function fighter(side, id, like) {
    const s = side.typed[id], stats = STATS.map((k) => (s[k].trim() ? number(s[k], 1e8) : 0)), level = (v, blank) => (v === "" ? blank : Number(v));
    if (stats.includes(null)) { errors.push(["ar_e_number", id, isMine(side) ? "ar_us" : "ar_them"]); side.open.add(id); }
    return { id, type: byHero[id].type, atk: stats[0], def: stats[1], hp: stats[2], half: s.half, skills: DATA.HEROES[id].skills.map((_, i) => level(s.skills[i], like.skill)),
             gear: DATA.HEROES[id].gear ? level(s.gear, like.gear) : 0, master: attack.master.map((v, i) => Number((side === them && them.master[i]) || v)) };
  }
  const average = (list) => (list.length ? Math.round(list.reduce((sum, v) => sum + v, 0) / list.length) : 0);
  function read() {
    errors = [];
    const ours = mine().ids.slice(), full = !ours.includes("");
    if (!full) errors.push(["ar_e_mine"]);
    const typed = heroes.filter((h) => ours.includes(h.id) || isExtra(h.id)).map((h) => fighter(mine(), h.id, { skill: null, gear: Number(attack.gear) }));
    let powers = null;                               // Both lineup Powers, or null. of: whose Power the own one is.
    if (!defending) {
      const [us, foe] = [attack.power, them.power].map((text) => text.trim() && power(text));  // "": blank; null: not a number.
      if (us === null || foe === null || (foe && !(Math.abs(Math.log(foe / us)) < 3))) errors.push(["ar_e_power"]);
      else if (foe) {
        if (!attack.of.every((id) => typed.some((f) => f.id === id))) attack.of = ours.slice();
        powers = { us, foe, of: attack.of.slice() };
      }
      if (them.ids.includes("")) errors.push(["ar_e_foe"]);
    }
    const noNumber = (f) => !(f.atk || f.def || f.hp);
    const pool = ENGINE.fill(typed), guessed = typed.filter(noNumber).length;
    // Opponents without numbers are taken to be as developed as the member's five best heroes: stats, skill levels and exclusive gear.
    // Two Powers compare two lineups, so then it is the lineup with the own Power that counts, and lead says how the opponent's differs.
    const peers = powers && full ? powers.of.map((id) => pool.find((f) => f.id === id)) : ENGINE.strongest(pool);
    const develop = (list, total) => ENGINE.developed(list.map((id) => byHero[id]), total);
    const lead = powers && !errors.length ? develop(them.ids, powers.foe) / develop(powers.of, powers.us) : 1;
    const given = defending ? "" : them.gear, usual = average(peers.filter((f) => DATA.HEROES[f.id].gear).map((f) => f.gear));
    const like = { skill: average(peers.flatMap((f) => f.skills)), gear: given === "" ? usual : Number(given) };
    const ids = defending ? raiders().map((x) => x.ids) : [them.ids], blank = { typed: Object.fromEntries(heroes.map((h) => [h.id, STORE.hero()])) };
    const noGear = given === "" && them.ids.some((id) => id && DATA.HEROES[id].gear && them.typed[id].gear === "");
    let estimated = 0;
    const foes = ids.map((list) => list.filter(Boolean).map((id) => {
      const f = fighter(defending ? blank : them, id, like);
      if (!noNumber(f)) return errors.length ? f : ENGINE.fill([f])[0];
      estimated += defending ? 0 : 1;
      const [atk, def, hp] = peers.length ? ENGINE.estimateStats(id, peers, lead) : [1, 1, 1];
      return { ...f, atk, def, hp };
    }));
    if (errors.length) { renderRows(mine()); renderRows(them); return null; }
    return { defending, pool, ours, foes, guessed, estimated, powers, likeMe: !defending && (them.master.includes("") || noGear) };
  }
  function renderErrors() {
    byId("errs").hidden = !errors.length;
    byId("errList").replaceChildren(...errors.map(([key, id, side]) => el("li", { text: t(key, { hero: id ? `${t(side)} · ${name(id)}` : "" }) })));
    if (errors.some(([, id, side]) => id && side === "ar_us")) byId("numbers").open = true;
    if (errors.some(([, , side]) => side === "ar_them")) byId("foeNumbers").open = true;
  }

  // Own lineups are always shown the way the game shows them where they are set up. For a defense that is the mirror image of the order
  // that the engine works with. seen() turns one into the other, both ways.
  const seen = (team, defending) => (defending ? ENGINE.mirror(team) : team);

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
    const foe = { ids: them.ids.slice(), power: digitsOf(them.power), master: them.master.slice(), gear: them.gear };
    if (!input.defending) vs = STORE.remember(vs, foe);
    saveNow();
    const it = ENGINE.search(input.pool, input.foes, { lineup: seen(input.ours, input.defending), defending: input.defending });
    const me = job = { timer: 0 };
    const from = [0, 0, 40, 65], span = [0, 40, 25, 35];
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
      const plan = ({ lineup, result }) => ({ lineup: seen(lineup, input.defending), result });
      found = { ...input, ...r.value, best: r.value.best.map(plan), current: plan(r.value.current) };
      stale = false;
      if (!input.defending) { rates.set(STORE.foe(foe), found.best[0].result.win); renderQuick(); }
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
    const listed = [found.current, ...found.best].find(matches);
    trial.result = listed ? listed.result : ENGINE.assess(seen(lineupOf(trial.ids), found.defending), found.foes, found.defending);
  }
  const near = (r) => ({ a: rate(r.near[0]), b: rate(r.near[1]) });
  const winLine = (r) => el("span", { class: "awin" }, el("small", { text: t(found.defending ? "ar_hold" : "ar_win") + " " }), rate(r.win));
  const figures = (r) => [rate(r.near[0]) !== rate(r.near[1]) && el("p", { class: "help", text: t("ar_near", near(r)) }),
    el("p", { class: "help", text: rate(r.low) === rate(r.high) ? t("ar_steady") : t("ar_range", { a: rate(r.low), b: rate(r.high) }) })];
  // Defending: the attacking lineups that this one holds worst against.
  function worst(r) {
    const order = r.byFoe.map((v, i) => [v, found.foes[i].map((f) => f.id)]).sort((a, b) => a[0] - b[0]).slice(0, 3);
    return found.defending && el("div", { class: "achips" }, el("span", { class: "help", text: t("ar_worst") }), order.map(([v, ids]) => el("span", { class: "achip" }, mini(ids), rate(v))));
  }
  const reasons = (ids, r) => [ids.slice(0, 2).some((id) => byHero[id].type !== "inf") && el("p", { class: "callout warn", text: t("ar_unusual") }),
    el("ul", { class: "areasons" }, [t("ar_front", { n: fmt(r.front, 1) }), t("ar_control", { n: fmt(r.control, 1) })].map((text) => el("li", { text })))];
  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); return true; } catch (e) {
      const area = el("textarea", { readonly: true, class: "offscreen" });
      area.value = text;
      document.body.append(area);
      area.select();
      let ok = true;
      try { ok = document.execCommand("copy"); } catch (e2) { ok = false; }
      area.remove();
      return ok;
    }
  }
  function battleText(ids, result) {
    const line = (f, slot) => `${t("ar_slot" + slot)} · ${name(f.id)} · ${t("ar_atk")} ${fmt(f.atk)} · ${t("ar_def")} ${fmt(f.def)} · ${t("ar_hp")} ${fmt(f.hp)}` +
      ` · Lv ${f.skills.join("/")}${DATA.HEROES[f.id].gear ? " +" + f.gear : ""}`;
    const side = (key, team, tag, strength) => [`[${t(key)}]${tag ? ` (${t("ar_est_tag")})` : ""}${strength ? ` · ${t("ar_power")} ${fmt(strength)}` : ""}` +
      ` · ${MASTERS.map(([key, i]) => t(key) + " Lv" + team[0].master[i]).join(" · ")}`, ...team.map(line)];
    const { us, foe, of } = found.powers || {}, isOf = of && ids.every((id) => of.includes(id));
    const head = ["ArenaAssistant", ...side("ar_us", lineupOf(ids), found.guessed, isOf && us)];
    if (found.defending) return [...head, `${t("ar_hold")}: ${rate(result.win)}`].join("\n");
    return [...head, ...side("ar_them", found.foes[0], found.estimated, foe), `${t("ar_win")}: ${rate(result.win)}`, t("ar_actual")].join("\n");
  }
  function buttons(ids, result, ...more) {
    const msg = el("span", { class: "help", role: "status" });
    const isOwn = idsOf(found.current).join() === ids.join();
    return el("div", { class: "abtns" }, more, !isOwn && button(t("ar_adopt"), () => adopt(ids, result)),
      button(t("ar_copy"), async () => { msg.textContent = t(!await copyText(battleText(ids, result)) ? "copy_fail" : found.defending ? "copied" : "ar_copied"); }), msg);
  }
  // The member uses this lineup from now on; the listed results stay valid.
  function adopt(ids, result) {
    const side = found.defending ? defend : attack;
    for (const id of side.ids) if (id && !ids.includes(id)) own[id].on = true;  // Whoever leaves is still available.
    side.ids = ids.slice(); side.picked = null;
    found.current = { lineup: lineupOf(ids), result };
    setTrial(found.current);
    saveNow();
    renderSide(mine());
    renderResult();
    byId("trial").focus({ preventScroll: true });
    byId("trial").scrollIntoView({ block: "center" });
  }
  function renderTrial() {
    const pick = (slot) => { if (tapSlot(trial, slot)) retry(); refreshTrial(`[data-slot="${slot}"]`); };
    const replace = (slot, id) => {
      const other = trial.ids.indexOf(id);
      if (other >= 0) trial.ids[other] = trial.ids[slot];  // Already in the lineup: the two trade places.
      trial.ids[slot] = id;
      retry();
      refreshTrial("#ar-swap" + slot);
    };
    const same = matches(found.current), diff = Math.round((trial.result.win - found.best[0].result.win) * 100);
    const signed = (diff > 0 ? "+" : diff < 0 ? "−" : "") + fmt(Math.abs(diff));
    const verdict = matches(found.best[0]) ? t(same ? "ar_keep" : "ar_same") : Math.abs(diff) < 5 ? t("ar_close") : t("ar_diff", { d: ltr(signed) });
    const more = found.pool.length > 5;              // With only five heroes, every change is a swap of two positions.
    const ids = trial.ids.slice(), result = trial.result;
    return el("article", { class: "aplan", id: "ar-trial", tabindex: -1 },
      el("div", { class: "ahead" }, el("h3", { text: t(!same ? "ar_try" : found.defending ? "ar_mine_defend" : "ar_mine_attack") }), winLine(result)),
      el("p", { class: "averdict", role: "status", text: verdict }), figures(result), worst(result),
      el("p", { class: "help", text: t(more ? "ar_try_hint" : "ar_tap_hint") }),
      board(trial.ids, pick, trial.picked),
      more && el("div", { class: "aswap" }, SLOTS.map((slot) => el("label", {}, t("ar_slot" + slot),
        select(heroOptions(heroes.filter((h) => found.pool.some((f) => f.id === h.id))), trial.ids[slot], (v) => replace(slot, v), { id: "ar-swap" + slot })))),
      reasons(ids, result),
      buttons(ids, result, !same && button(t("ar_restore"), () => { setTrial(found.current); refreshTrial(); })));
  }
  function refreshTrial(focus) {
    byId("trial").replaceWith(renderTrial());
    (focus ? byId("trial").querySelector(focus) : byId("trial")).focus({ preventScroll: true });
  }
  // The answer in words comes first. It has to hold when the opponent is a little stronger or weaker than estimated, and without
  // figures for the opponent there is none: then both sides were simply taken to be equally developed.
  function answer() {
    const r = found.best[0].result;
    const key = found.defending ? "defend" : found.estimated && !found.powers ? "unknown" : r.near[0] >= 0.6 && !found.unstable ? "yes"
      : r.near[1] <= 0.4 ? "no" : r.win >= 0.5 ? "lean" : "risk";
    return el("div", { class: "aanswer " + key }, el("p", {}, t("ar_go_" + key, near(r)), found.likeMe && " " + t("ar_no_master")),
      el("button", { type: "button", class: "acall", text: t("ar_assume"), onclick: () => {
        byId("assume").open = true;
        byId("assume").scrollIntoView({ block: "start" });
        byId("assume").querySelector("summary").focus({ preventScroll: true });
      } }));
  }
  function renderResult() {
    const box = byId("result");
    box.hidden = !found;
    if (!found) return;
    const warn = (key, args) => el("p", { class: "callout warn", text: t(key, args) });
    box.replaceChildren(...[
      stale && warn("ar_stale"),
      answer(),
      found.unstable && warn("ar_unstable"),
      found.guessed > 0 && warn("ar_guessed", { n: found.guessed }),
      renderTrial(),
      ...found.best.map((b, i) => el("article", { class: "aplan" + (i ? "" : " first") },
        el("div", { class: "ahead" }, el("h3", { text: t("ar_plan", { n: i + 1 }) }), winLine(b.result)),
        figures(b.result), i === 0 && worst(b.result), board(idsOf(b)), reasons(idsOf(b), b.result),
        buttons(idsOf(b), b.result, button(t("ar_use"), () => {
          setTrial(b);
          refreshTrial();
          byId("trial").scrollIntoView({ block: "center" });
        })))),
    ].filter(Boolean));
  }

  // ---------- Page
  function setMode(on) {
    defending = on;
    // The game keeps two lineups. The defense starts as a copy of the attack lineup.
    if (on && defend.ids.every((id) => !id)) defend.ids = attack.ids.slice();
    stopJob();
    if (found && found.defending !== on) found = null;
    errors = [];
    renderMode();
  }
  function renderMode() {
    byId("modes").replaceChildren(...[["ar_attack", false], ["ar_defend", true]].map(([key, on]) => el("button", { type: "button", id: key.replace("_", "-"), "aria-pressed": String(defending === on), onclick: () => { setMode(on); byId(key.slice(3)).focus(); } },
      el("b", { text: t(key) }), el("span", { text: t(key + "_sub") }))));
    byId("h-mine").textContent = t(defending ? "ar_mine_defend" : "ar_mine_attack");
    byId("go").textContent = t(defending ? "ar_run_defend" : "ar_run");
    byId("attackBox").hidden = defending;
    byId("defendBox").hidden = !defending;
    renderSide(mine()); renderErrors(); renderResult();
  }
  // Each point reads "Title: text"; the title is bold.
  const list = (key, count, args) => Array.from({ length: count }, (_, i) => {
    const text = t(key + (i + 1), args), at = text.search(/[:：]/) + 1;
    return el("li", {}, el("b", { text: text.slice(0, at) }), text.slice(at));
  });
  function applyLang() {
    document.documentElement.lang = lang;
    document.documentElement.dir = I18N.rtl(lang) ? "rtl" : "ltr";
    menu.value = lang;
    document.getElementById("homeLink").href = I18N.pageLink("/", lang);
    document.querySelectorAll("[data-ar-i18n]").forEach((n) => { n.textContent = t(n.dataset.arI18n); });
    byId("assumeList").replaceChildren(...list("ar_as", 10, { n: ENGINE.SETS.length }));
    // Rewards follow the ranking at 00:00 UTC; show that moment on the member's own clock.
    const time = new Date(new Date().setUTCHours(24, 0, 0, 0)).toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" });
    byId("tipTitle").textContent = t("ar_tip_title", { time });
    byId("tipList").replaceChildren(...list("ar_tip", 4, { time }));
    if (byId("loadErr").textContent) byId("loadErr").textContent = t("ar_e_load");
    if (!heroes.length) return;
    renderQuick(); renderRaiders(); renderVersus(); renderSide(them); renderSide(beat); renderMode();
  }

  menu.addEventListener("change", () => { lang = I18N.normalize(menu.value) || "en"; applyLang(); if (heroes.length) saveNow(); });
  byId("form").addEventListener("submit", (e) => { e.preventDefault(); if (heroes.length) start(); });
  byId("cancel").addEventListener("click", () => { stopJob(); byId("go").focus(); });
  byId("export").addEventListener("click", async () => { byId("saved").textContent = t(await copyText(dataText()) ? "copied" : "copy_fail"); });
  byId("import").addEventListener("click", () => { byId("pasteBox").hidden = !byId("pasteBox").hidden; if (!byId("pasteBox").hidden) byId("paste").focus(); });
  function restart(text) {                           // Replace everything that was entered.
    if (!load(text)) return false;
    setFoe({ ids: STORE.nobody(), ...STORE.side() });
    rates.clear(); found = null; errors = [];
    applyLang();
    saveNow();
    return true;
  }
  byId("pasteGo").addEventListener("click", () => {
    const ok = restart(byId("paste").value);
    byId("saved").textContent = t(ok ? "ar_pasted" : "ar_paste_bad");
    if (ok) { byId("paste").value = ""; byId("pasteBox").hidden = true; }
  });
  byId("paste").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); byId("pasteGo").click(); } });
  let armed = 0;                                     // Clearing takes two taps within seconds, so a slip does not erase everything.
  const disarm = () => { clearTimeout(armed); armed = 0; byId("clear").textContent = t("ar_clear"); };
  byId("clear").addEventListener("click", () => {
    if (armed) { disarm(); restart(STORE.encode(STORE.empty(), NI.integer)); return; }
    byId("clear").textContent = t("ar_clear_sure");
    armed = setTimeout(disarm, 5000);
  });
  // The button that opens the assumptions calls for attention until it was used once.
  byId("assume").classList.toggle("fresh", !storage(SEEN));
  byId("assume").addEventListener("toggle", () => { if (byId("assume").open) { storage(SEEN, "1"); byId("assume").classList.remove("fresh"); } });
  addEventListener("pagehide", () => { if (heroes.length) saveNow(); });
  applyLang();
  fetch("/api/meta").then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); }).then((meta) => {
    heroes = meta.heroes.filter((h) => DATA.HEROES[h.id]);
    byHero = Object.fromEntries(heroes.map((h) => [h.id, h]));
    for (const h of heroes) { them.typed[h.id] = STORE.hero(); beat.typed[h.id] = STORE.hero(); }
    if (!load(storage(KEY))) load(STORE.encode(STORE.empty(), NI.integer));
    applyLang();
    const last = /^(\d{4})(\d\d)(\d\d)$/.exec(day);
    if (last) byId("saved").textContent = t("ar_restored", { date: new Date(last[1], last[2] - 1, last[3]).toLocaleDateString(locale(), { month: "short", day: "numeric" }) });
  }).catch(() => { byId("loadErr").textContent = t("ar_e_load"); byId("loadErr").hidden = false; });
})();
