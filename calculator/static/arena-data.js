"use strict";
// Arena hero data and every modeling assumption. Hero names, types and portraits come from heroes.json through /api/meta.
// Sources: kingshotguide.com/heroes/<id> (Amane is listed there as "mikoto") for skill levels and kingshot.net/heroes/<id> for base stats,
// both fan sites. On 2026-12-30 the skill texts of all 22 heroes were compared with the game (Eric's Veterancy and Jaeger's gear skill
// were corrected), and the base stats of the nine heroes whose Power was read there matched. The game shows no cooldowns and hardly any
// targeting rules: those come from replays of the owner's battles.
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.ArenaData = api;
})(typeof self !== "undefined" ? self : this, function () {
  const ASSUMPTIONS = {
    step: 0.1,            // Simulation step in seconds.
    timeLimit: 90,        // Unknown in-game limit. A timeout counts as an attacker loss (timeoutScore).
    timeoutScore: 0,
    // Timing in seconds, measured in ten replays (watched on 2026-12-30 and 31); see test_matches_recorded_battles.
    attackInterval: 1.07, // Between basic attacks at +0% attack speed: 1.0 was seen with the +7% of Zoe.
    escortInterval: { inf: 1.15, cav: 1.15, arc: 0.83 },  // The same for escorts. Seen for cavalry and archers; infantry is taken to be like cavalry.
    begin: { arc: 0.7, front: 1.3, back: 2.7 },  // The first basic attack: archers shoot at once, the others walk up from their row.
    walk: 2,              // Infantry and cavalry need this long to reach the next squad. Archers stay where they are.
    // Skill 1, 2, 3 and exclusive-gear skill, when the source gives no interval. First skills were cast at 5-6 s and again 10 s later (only
    // Jaeger's later, see first), Marlin's second skill at 3.6 s and then every 5 s. Other second and third skills could not be told apart.
    cooldown: [10, 5, 5, 10],
    firstCast: [5.5, 3.6, 3.6, 5.5],
    castTime: [2, 1.07, 1.07, 1.07],  // A cast takes the place of basic attacks for this long.
    attackMultiplier: 1,  // Basic attack damage as a multiple of Attack.
    counter: 0,           // Extra damage for Infantry > Cavalry > Archers > Infantry. The official arena FAQ says that no troop type has
                          // an advantage (Kingshot_JP on X, 2025-08-02); fan guides say +10%, so that is one of the variants.
    critDamage: 1.5,
    defenseScale: 1,      // Damage taken = K / (K + Defense), K = defenseScale * average Defense of the opposing lineup.
    // Every hero brings escorts: 2 at low hero levels, 10 from level 70. Each has a third of the hero's Attack, Defense and Health;
    // hero gear and exclusive gear keep the same ratio, so the hero screen is enough to work them out.
    escorts: 10,
    escortShare: 1 / 3,
    // Share of the damage of their attacks that counts. With all of it, battles end too early and the winners lose too much. Of all the
    // changes tried, only a lower value for infantry and cavalry also held in replays that it was not fitted to (0.15 to 0.4 are equally
    // good). For archers 0.5 to 0.65 is about right. Why escorts do so little is unknown.
    escortDamage: { inf: 0.25, cav: 0.25, arc: 0.6 },
    heroWeight: 6,        // A single-target attack picks one unit of a squad, and the hero counts as this many escorts. No source says how
                          // many; with about this many the heroes fell when they did in the replays, with 3 or with 10 less so.
    spill: [0.7, 0.2],    // Share of an area skill that also reaches the other squads in the target's row: front row, back row.
    // Slots: 0 front left, 1 front right, 2 back left, 3 back middle, 4 back right, for both sides as they stand when they face the
    // enemy. The page for the attack lineup and the Defensive Lineup window, which everyone can open, list the heroes in this order.
    // The page where players set up their own defense shows the mirror image, as an attacker sees it: see mirror() in arena-engine.js.
    // One defense was compared in all three places: that page, the window and a replay (2026-12-30).
    // In a battle the two sides face each other, so one side's left meets the other side's right.
    // Everyone opens on the front hero opposite. The back middle is equally close to both and takes the one on the right of the
    // attacker's screen, on both sides (seen in replays; Conquest Lab, targeting guide, 2026-07-16). So three enemies open on the
    // attacker's front right and on the defender's front left. The defender's back row falls from that side as well: in seven of ten
    // replays the far end lasted longest.
    targets: {
      attacker: [[1, 0, 2, 3, 4], [0, 1, 2, 3, 4], [1, 0, 2, 3, 4], [0, 1, 2, 3, 4], [0, 1, 2, 3, 4]],
      defender: [[1, 0, 4, 3, 2], [0, 1, 4, 3, 2], [1, 0, 4, 3, 2], [1, 0, 4, 3, 2], [0, 1, 4, 3, 2]],
    },
  };
  // Master Bonus: two of Roman's skills, level 0-10, one for escorts and one for heroes. Each level adds this share of Attack and
  // Health in arena battles (in-game skill texts: 8% at level 4, 2% at level 1). The opponent's Defensive Lineup window shows both
  // levels, escorts first; lineup Power leaves them out (kingshotoptimizer.com).
  const MASTER = 0.02;
  // Hero Power, read from the "!" next to it for nine heroes in the game (2026-12-30). A hero's size is the base Health divided by the
  // figure for the troop type: 8 for Gordon, 15 for Petra. Level 80 and five stars give hero * size, every finished skill the first
  // figure (heroes below size 9) or the second, and gear gives the rest: gear is the share of the base stats that comes with hero * size
  // of gear Power. growing: exponent for heroes who are not there yet (with four stars: 0.65 of the Power, 0.79 of the stats). The four
  // Rare heroes could not be read; their skills are taken to be worth as much as those of Epic heroes.
  const POWER = { size: { inf: 3330, cav: 2220, arc: 1665 }, hero: 87840, skill: [22560, 33840], gear: 0.428, growing: 0.55 };
  // Changes to the assumptions, to show how much a result depends on them. The first of the defender's back row to fall in the ten
  // replays was the near end four times, the middle three times, both at once twice and the far end once. So half of all sets start in
  // the middle; the others, with the default, keep the order above.
  const from = (table) => table.map(([a, b, near, middle, far]) => [a, b, middle, near, far]);
  const targets = { attacker: from(ASSUMPTIONS.targets.attacker), defender: from(ASSUMPTIONS.targets.defender) };
  const VARIANTS = [
    { targets }, { cooldown: [10, 8, 8, 10], firstCast: [5.5, 5.8, 5.8, 5.5] }, { targets, walk: 3 }, { defenseScale: 0.7 }, { targets, defenseScale: 1.4 },
    { heroWeight: 3 }, { targets, heroWeight: 10 }, { spill: [0.4, 0] }, { targets, spill: [1, 0.5] }, { targets, escortDamage: { inf: 0.5, cav: 0.5, arc: 0.6 } }, { counter: 0.10 },
  ];

  // Level tables hold Lv1-Lv5 percentages; for gear that is the Conquest skill level, reached at gear level 1, 3, 5, 7, 9.
  // An effect value is a number or the name of a level table.
  // Active effects: dmg, stun, silence, amp (target takes more damage), slow, weaken (target Attack), heal, buff, either.
  // Enemy targets: one (a hero or an escort), area (the target's whole squad, partly its row), splash (area without the target), all.
  // Ally targets: self, weakest, allies. Heals and stats reach heroes only; a buff also reaches their escorts.
  // Passive effects: stat, rescue (one-time heal), struck (stacks when hit), every (each N basic attacks), onhit (each basic attack).
  // with: n casts the skill together with skill n; mark adds a share of that skill's damage to its main target.
  // first: seconds until the first cast, when a replay showed another time than ASSUMPTIONS.firstCast.
  // ahead: how many times more often hits find a hero who rides ahead of the escorts. Helga was the first to fall in 8 of the 13 front
  // rows that she stood in, and three times comes closest to when she fell.
  // guess lists details that the source leaves open and that were filled in here.
  const D = (v, to, more) => Object.assign({ t: "dmg", v, to }, more);
  const stat = (name, v, more) => ({ t: "stat", stat: name, v, to: "self", ...more });
  const active = (name, lv, effects, more) => ({ name, lv, active: true, effects, ...more });
  const passive = (name, lv, effects, more) => ({ name, lv, active: false, effects, ...more });
  const up30 = [10, 15, 20, 25, 30], up24 = [8, 12, 16, 20, 24], spd30 = up30;

  const HEROES = {
    zoe: { stats: [2043, 2664, 39960], skills: [
      active("Shield Strike", { d: [60, 66, 72, 78, 84], a: up30 }, [{ t: "amp", v: "a", s: 2, to: "one" }, D("d", "one", { hits: 4, every: 0.5 })]),
      passive("Agony Rush", { h: [20, 25, 30, 35, 40] }, [{ t: "rescue", v: "h", below: 50 }]),
      passive("Holy Might", { s: [3, 4, 5, 6, 7] }, [stat("spd", "s", { to: "allies" })]),
    ], gear: passive("Death or Glory", { a: up24 }, [stat("atk", "a", { when: "rescued" })]) },
    helga: { stats: [1873, 2220, 36630], ahead: 3, skills: [
      active("Antler Assault", { d: [160, 176, 192, 208, 224] }, [D("d", "area"), { t: "stun", s: 1, to: "area" }]),
      active("Spear Charge", { d: [150, 165, 180, 195, 210] }, [D("d", "one")]),
      passive("Fury", { a: [4, 6, 8, 10, 12] }, [{ t: "struck", stat: "atk", v: "a", chance: 10, s: 3, max: 5 }]),
    ], gear: passive("Valiant Fury", { d: up30 }, [stat("dmg", "d")]) },
    amadeus: { stats: [2128, 2220, 41624], skills: [
      active("Combo Slash", { d: [160, 176, 192, 208, 224] }, [D("d", "area", { hits: 3, every: 0.5 })], { guess: "launch time not modeled" }),
      passive("Arcane Swordship", { d: [15, 17, 19, 21, 23] }, [{ t: "onhit", effect: D("d", "area") }]),
      passive("Onslaught", { a: [16, 24, 32, 40, 48] }, [stat("atk", "a", { above: 50 })]),
    ], gear: passive("Double Parry", { r: up30 }, [stat("red", "r")]) },
    eric: { stats: [2554, 3330, 49950], skills: [
      active("Ground Shock", { d: [120, 132, 144, 156, 168] }, [D("d", "one"), { t: "slow", v: 50, s: 4, to: "one" }]),
      passive("Veterancy", { c: [8, 10, 12, 14, 16], f: [8, 11, 14, 17, 20] }, [{ t: "struck", stat: "def", v: "f", chance: "c", s: 2, max: 5 }]),
      active("Hammer of Justice", { d: [80, 88, 96, 104, 112] }, [D("d", "area"), { t: "stun", s: 1, chance: 30, to: "area" }]),
    ], gear: passive("Blessed Hammer", { d: up30 }, [stat("dmg", "d")]) },
    howard: { stats: [1361, 2220, 26640], skills: [
      active("Shielded Strike", { d: [200, 220, 240, 260, 280] }, [D("d", "area")]),
      passive("Joint Defense", { f: [5, 7.5, 10, 12.5, 15] }, [stat("def", "f", { to: "allies" })]),
      passive("Shield Block", { r: up30 }, [stat("red", "r")]),
    ] },
    forrest: { stats: [1106, 2220, 21644], skills: [
      active("Axe Whirl", { d: [80, 88, 96, 104, 110] }, [D("d", "area", { hits: 6, every: 0.5 })]),
      passive("Razor Sharp", { d: up30 }, [stat("dmg", "d")]),
    ] },
    seth: { stats: [1106, 2220, 21644], skills: [
      active("Hammer Burn", { d: [200, 220, 240, 260, 280] }, [D("d", "area")]),
      passive("Armor Enhancement", { r: up30 }, [stat("red", "r")]),
    ] },
    jabel: { stats: [2220, 2220, 22200], skills: [
      active("Gallant Throw", { d: [180, 198, 216, 234, 252] }, [D("d", "area"), { t: "stun", s: 1.5, to: "area" }]),
      active("Brave the Storm", { d: [150, 165, 180, 195, 210] }, [D("d", "one")]),
      passive("Persistence", { s: [20, 30, 40, 50, 60] }, [stat("spd", "s", { below: 50 })]),
    ], gear: passive("Crimson Spirit", { d: up30 }, [stat("dmg", "d")]) },
    hilde: { stats: [2664, 2220, 26640], skills: [
      active("Rejuvenating Plea", { h: [200, 220, 240, 260, 280] }, [{ t: "heal", v: "h", to: "allies" }]),
      active("Redeemer", { h: [100, 110, 120, 130, 140] }, [{ t: "heal", v: "h", to: "weakest" }]),
      active("Intimidation", { d: [140, 154, 168, 182, 196] }, [D("d", "one"), { t: "stun", s: 1, to: "one" }]),
    ], gear: passive("Holy Invocation", { h: [30, 40, 50, 60, 70] }, [stat("heal", "h")]) },
    petra: { stats: [3330, 3330, 33300], skills: [
      active("Dichotomy", { d: [270, 297, 324, 351, 378] }, [D("d", "one"),
        { t: "either", p: 50, a: { t: "weaken", v: 20, s: 2, to: "one" }, b: { t: "stun", s: 1.5, to: "one" } }], { guess: "even odds" }),
      active("Change of Fate", { d: [50, 55, 60, 65, 70] }, [D("d", "one", { lo: 5, hi: 600 })], { guess: "uniform roll" }),
      active("Turn Card", { h: [100, 110, 120, 130, 140] }, [{ t: "heal", v: "h", to: "weakest", lo: 5, hi: 400 }], { guess: "uniform roll" }),
    ], gear: passive("Weighted Deck", { l: [30, 60, 90, 120, 150] }, [stat("luck", "l")], { guess: "both roll limits rise by these percentage points" }) },
    chenko: { stats: [1776, 2220, 17760], skills: [
      active("Burst Fire", { d: [55, 60, 65, 70, 75] }, [D("d", "area", { hits: 4, every: 0.5 })]),
      passive("Defense Upgrade", { f: [25, 37.5, 50, 62.5, 70] }, [stat("def", "f")]),
      passive("Weapon Upgrade", { a: up24 }, [stat("atk", "a")]),
    ] },
    fahd: { stats: [1776, 2220, 17760], skills: [
      active("Sandstorm", { w: [1, 2, 3, 4, 5] }, [{ t: "weaken", v: "w", s: 2, to: "all" }]),
      active("Eagle Wings", { a: [15, 20, 25, 30, 35] }, [{ t: "buff", stat: "atk", v: "a", s: 2, to: "allies" }], { with: 0, guess: "nearby = whole team" }),
      passive("Dune General", { s: spd30 }, [stat("spd", "s")]),
    ] },
    gordon: { stats: [1776, 2220, 17760], skills: [
      active("BBQ Feast", { h: [200, 220, 240, 260, 280], a: [5, 5.5, 6, 6.5, 7] },
        [{ t: "heal", v: "h", to: "allies" }, { t: "buff", stat: "atk", v: "a", s: 4, to: "allies" }], { guess: "escorts get the buff but no healing" }),
      passive("Culinary Chaos", { r: up30 }, [stat("red", "r")]),
      active("Emergency Snack", { h: [50, 55, 60, 65, 70] }, [{ t: "heal", v: "h", to: "self" }], { cd: 5 }),
    ] },
    edwin: { stats: [1442, 2220, 14430], skills: [
      active("Shrapnel Load", { d: [140, 154, 168, 182, 196] }, [D("d", "area")]),
      active("Detonate", { c: [10, 15, 15, 20, 20], s: [0.5, 0.5, 1, 1, 1.5] }, [{ t: "stun", s: "s", chance: "c", to: "area" }], { with: 0 }),
    ] },
    marlin: { stats: [3235, 2220, 19980], skills: [
      active("Tidal Rush", { d: [200, 220, 240, 260, 280] }, [D("d", "area"), { t: "stun", s: 1.5, to: "area" }], { guess: "immobilize = stun" }),
      active("Fermented Blow", { d: [50, 55, 60, 65, 70] }, [D("d", "area")]),
      passive("Lucky Hit", { n: [8, 7, 7, 6, 5], s: [0.2, 0.2, 0.4, 0.4, 0.5] }, [{ t: "every", n: "n", effect: { t: "stun", s: "s", to: "one" } }]),
    ], gear: passive("Servant of Wine", { h: [5, 7.5, 10, 12.5, 15] }, [{ t: "onhit", effect: { t: "heal", v: "h", to: "weakest" } }]) },
    saul: { stats: [2697, 2220, 16650], skills: [
      active("Rapidfire", { d: [55, 60, 65, 70, 75] }, [D("d", "one", { hits: 3, every: 0.5 }), { t: "stun", s: 2, to: "one" }], { guess: "3 hits" }),
      passive("Final Prayer", { f: [50, 75, 100, 125, 150] }, [stat("def", "f", { below: 50 })]),
      passive("Superior Techniques", { s: spd30 }, [stat("spd", "s")]),
    ], gear: passive("Fearless Advance", { a: [6, 12, 16, 20, 24] }, [stat("atk", "a")]) },
    jaeger: { stats: [4045, 3330, 24974], skills: [
      active("Fatal Attraction", { d: [160, 176, 192, 208, 224] }, [D("d", "area"), { t: "stun", s: 2, to: "area" }], { first: 9 }),
      active("Game of Chance", { d: [220, 240, 260, 280, 300] }, [{ t: "either", p: 50, a: D("d", "one"), b: { t: "heal", v: 50, to: "foe" } }], { guess: "even odds" }),
      active("Rumormonger", { a: up30 }, [{ t: "amp", v: "a", s: 3, to: "one" }], { guess: "single target" }),
    ], gear: active("Sound of Silence", { s: [3, 3.5, 4, 4.5, 5], d: [220, 240, 260, 280, 300] }, [{ t: "silence", s: "s", to: "one" }, D("d", "one")], { guess: "even steps between levels 1 and 5" }) },
    amane: { stats: [2157, 2220, 13320], skills: [
      active("Sakura Blossom", { a: [1.5, 2, 2.5, 3, 3.5], s: [2.5, 3, 3.5, 4, 4.5] },
        [{ t: "buff", stat: "atk", v: "a", s: 4, to: "allies" }, { t: "buff", stat: "spd", v: "s", s: 4, to: "allies" }]),
      active("Fire Sigil", { d: [150, 165, 180, 195, 210] }, [D("d", "one")]),
      passive("Divine Melody", { s: [1, 2, 3, 4, 5] }, [{ t: "every", n: 3, effect: { t: "grow", stat: "spd", v: "s" } }]),
    ] },
    yeonwoo: { stats: [2157, 2220, 13320], skills: [
      active("Petalbloom", { b: [125, 137.5, 150, 162.5, 175], c: [150, 165, 180, 195, 210] },
        [D(100, "one"), D("b", "one", { delay: 0.5 }), D("c", "area", { delay: 1 })]),
      active("Falling Swallow", { d: [100, 110, 120, 130, 140], s: [30, 35, 40, 45, 50] }, [D("d", "one"), { t: "slow", v: "s", s: 2, to: "one" }]),
      passive("Twin Fangs", { a: up24 }, [stat("atk", "a")]),
    ] },
    quinn: { stats: [2157, 2220, 13320], skills: [
      active("Headshot", { d: [400, 440, 480, 520, 560] }, [D("d", "one")]),
      passive("Quick Shot", { s: spd30 }, [stat("spd", "s")]),
      passive("Natural Selection", { d: up30 }, [stat("dmg", "d")]),
    ] },
    diana: { stats: [2157, 2220, 13320], skills: [
      active("Incendiary Arrows", { d: [210, 230, 250, 270, 290], a: [70, 77, 84, 91, 98] }, [D("d", "one"), D("a", "splash")]),
      passive("Sharpshooter", { s: spd30 }, [stat("spd", "s")]),
      passive("Deadly Strike", { c: [7, 10, 13, 16, 20] }, [stat("crit", "c")], { guess: "critical damage x1.5" }),
    ] },
    olive: { stats: [1752, 2220, 10822], skills: [
      active("Rain of Arrows", { d: [180, 198, 216, 234, 252] }, [D("d", "area")]),
      active("Target Lock", { a: up30 }, [{ t: "mark", v: "a" }], { with: 0 }),
    ] },
  };
  // Real defenses in a generation 3 kingdom, in the order of the game's Defensive Lineup window: read in the game on 2026-12-30 and 31,
  // each one from another player. The first eight also serve as the attackers that a defense is tested against: ranks 1 and 2, five sets
  // of heroes that beat a defense of the owner, and one that did so with another hero in Saul's place.
  const COMMON = [
    "eric amadeus jaeger petra marlin",   // rank 1; the same heroes at rank 3
    "zoe amadeus marlin jaeger petra",    // rank 2
    "eric zoe petra marlin amadeus",      // 12.6M Power
    "zoe amadeus petra marlin saul",      // 16.6M
    "zoe amadeus petra marlin hilde",     // 14.8M
    "eric helga hilde jaeger jabel",      // 11.3M
    "zoe amadeus jabel marlin helga",     // 11.0M
    "zoe helga saul marlin petra",        // 10.4M
    "zoe petra hilde marlin jabel",       // rank 4; the same heroes at rank 5, with Jabel in front
    "petra eric amadeus marlin hilde",    // 27.2M
    "zoe petra diana marlin jabel",       // 9.2M
    "howard zoe hilde marlin jabel",      // 8.3M
  ].map((ids) => ids.split(" "));
  return { ASSUMPTIONS, VARIANTS, MASTER, POWER, COMMON, HEROES };
});
