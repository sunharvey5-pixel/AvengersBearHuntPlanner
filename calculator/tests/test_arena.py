"""Arena engine: battle rules, search quality and data coverage, run through Node like the browser does."""
import json
from pathlib import Path
import shutil
from statistics import fmean
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
PREFIX = """
const E=require('./static/arena-engine.js'), D=require('./static/arena-data.js');
const type=Object.fromEntries(require('./heroes.json').heroes.map(h=>[h.id,h.type]));
const hero=(id,k=1,level=5,gear=0)=>{const s=D.HEROES[id].stats;
  return {id,type:type[id],atk:s[0]*k,def:s[1]*k,hp:s[2]*k,skills:[level,level,level],gear};};
// Equal stats and no skills: only types, positions and basic attacks differ.
const plain=(id,over)=>Object.assign({id,type:type[id],atk:2000,def:2000,hp:20000,skills:[0,0,0],gear:0},over);
const team=(ids,...a)=>ids.map(id=>hero(id,...a));
const out=x=>console.log(JSON.stringify(x));
// Figures that do not depend on what was measured in replays. even: one basic attack a second for everyone, no walking, and escorts deal
// all of their damage. once: every skill is cast at one second, without basic attacks.
const from=s=>({arc:s,front:s,back:s}), alike=v=>({inf:v,cav:v,arc:v}), even={attackInterval:1,escortInterval:alike(1),escortDamage:alike(1),begin:from(1),walk:0};
const once={begin:from(99),firstCast:[1,1,1,1],timeLimit:1};
// Share of the opponents' total Health removed in a battle where they do not hit back. Averages replace chance.
const dent=(mine,over,foe=['eric','zoe','jabel','jaeger','marlin'].map(id=>plain(id,{atk:0})))=>
  E.battle(mine.map(E.compile),foe.map(E.compile),E.assume({...even,...over}),null).margin;
const idle=['howard','forrest','seth','edwin'].map(id=>plain(id,{atk:0}));
"""


class TestArena(unittest.TestCase):
    def js(self, source):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is needed for arena tests")
        p = subprocess.run([node, "-e", PREFIX + source], cwd=ROOT, text=True, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_every_catalog_hero_has_usable_data(self):
        r = self.js("""
const bad=[]; const ids=Object.keys(type);
for(const id of new Set([...ids,...Object.keys(D.HEROES)])) {
  const h=D.HEROES[id];
  if(!h||!type[id]) { bad.push(id); continue; }
  if(h.stats.length!==3||h.stats.some(v=>!(v>0))) bad.push(id+' stats');
  for(const s of [...h.skills,h.gear].filter(Boolean)) for(const v of Object.values(s.lv)) if(v.length!==5||v.some(x=>!(x>0))) bad.push(id+' '+s.name);
  for(let level=0;level<=10;level++) {
    const foes=Object.keys(D.HEROES).filter(x=>x!==id).slice(0,5);
    const r=E.evaluate([hero(id,1,Math.min(level,5),level),...foes.slice(0,4).map(x=>hero(x))],foes.map(x=>hero(x)),{runs:3});
    if(!Object.values(r).flat().every(Number.isFinite)) bad.push(id+' level '+level);
  }
}
out(bad);""")
        self.assertEqual(r, [])

    def test_repeatable_and_fair(self):
        r = self.js("""
const a=team(['eric','zoe','jabel','jaeger','marlin'],1,5,3), b=team(['amadeus','helga','petra','hilde','saul']);
out({same:JSON.stringify(E.evaluate(a,b))===JSON.stringify(E.evaluate(a,b)),
     mirrors:[a,b,team(['howard','chenko','quinn','diana','amane']),team(['amadeus','helga','petra','hilde','saul'],1,5,10)]
       .map(x=>E.evaluate(x,E.mirror(x),{runs:2700})).map(x=>[x.win,x.timeout])});""")
        self.assertTrue(r["same"])
        for win, timeout in r["mirrors"]:  # A timeout counts against the attacker; every other battle is a coin flip.
            self.assertAlmostEqual(win, (1 - timeout) / 2, delta=0.04)

    def test_stronger_stats_never_hurt(self):
        r = self.js("""
const ids=['eric','zoe','jabel','jaeger','marlin'], foe=ids.map(id=>plain(id));
out(['atk','def','hp'].map(k=>[0.8,0.9,1,1.1,1.25,1.5].map(m=>
  E.battle(ids.map(id=>E.compile(plain(id,{[k]:plain(id)[k]*m}))),foe.map(E.compile),E.assume(),null).margin)));""")
        for row in r:
            self.assertEqual(row, sorted(row))
            self.assertLess(row[0], 0)
            self.assertGreater(row[-1], 0)

    def test_troop_type_advantage(self):
        r = self.js("""
const five={inf:['eric','zoe','seth','amadeus','howard'],cav:['jabel','hilde','petra','chenko','fahd'],arc:['marlin','saul','jaeger','quinn','diana']};
const pairs=[['inf','cav'],['cav','arc'],['arc','inf'],['cav','inf'],['arc','cav'],['inf','arc']];
const margins=assumptions=>pairs.map(([a,b])=>E.battle(five[a].map(id=>E.compile(plain(id))),five[b].map(id=>E.compile(plain(id))),E.assume({...even,...assumptions}),null).margin);
out({guides:margins({counter:0.1}).map(Math.sign), official:margins().map(x=>Math.round(x*1e9)/1e9+0)});""")
        self.assertEqual(r["guides"], [1, 1, 1, -1, -1, -1])
        self.assertEqual(r["official"], [0] * 6)  # The official FAQ: no troop type has an advantage in the arena.

    def test_opening_targets_and_retargeting(self):
        """Both players see their own left, so left meets right. Three enemies open on the attacker's front right and on the defender's
        front left, which is the same side of the screen."""
        r = self.js("""
const {attacker,defender}=E.assume().targets, first=t=>t.map(x=>x[0]), five=['eric','zoe','jabel','jaeger','marlin'];
// Five attackers that kill in one hit: the order of death is the targeting order.
const mine=five.map(id=>E.compile(plain(id,{atk:1e6,hp:1e9}))), foe=five.map(id=>E.compile(plain(id,{atk:1})));
const r=E.battle(mine,foe,E.assume(even),null);
// Only the own back middle fights. It removes a larger share of Health when the hero it hits is the weak one.
const dentAt=(weak,defending)=>E.battle(five.map((id,i)=>E.compile(plain(id,{atk:i===3?2000:0}))),
  five.map((id,i)=>E.compile(plain(id,{atk:0,hp:i===weak?20000:80000}))),E.assume({defending,timeLimit:3}),null).margin;
out({attacker:first(attacker),defender:first(defender),time:r.time,score:r.score,attack:[0,1].map(i=>dentAt(i,false)),defense:[0,1].map(i=>dentAt(i,true)),
     valid:E.SETS.every(A=>[...A.targets.attacker,...A.targets.defender].every(t=>t.slice().sort().join()==='0,1,2,3,4'))});""")
        self.assertEqual(r["attacker"], [1, 0, 1, 0, 0])
        self.assertEqual(r["defender"], [1, 0, 1, 1, 0])  # Seen in a replay: the defender's back middle ran at the attacker's front right.
        self.assertTrue(r["valid"])
        self.assertGreater(r["attack"][0], r["attack"][1])  # An attacker's back middle hits the defender's front left,
        self.assertGreater(r["defense"][1], r["defense"][0])  # a defender's back middle the attacker's front right.
        self.assertEqual(r["score"], 1)
        # Both front heroes fall at 1s, then everyone moves on to one back hero per second: 2s, 3s, 4s.
        self.assertAlmostEqual(r["time"], 4, delta=0.11)

    def test_defense_page_is_the_mirror_image(self):
        """The game shows a defense to its owner as an attacker sees it. Set up the other way round, it holds much worse, so the page has to
        show it like the game does."""
        r = self.js("""
const slots=[0,1,2,3,4], page=E.mirror(slots), {attacker,defender}=E.assume().targets;
// How many enemies open on each front position, and who is last in the back row, as the owner sees the own lineup.
const seen=(table,view)=>({front:[0,1].map(i=>table.filter(x=>view[x[0]]===i).length),last:view[table[0][4]]});
const ids=['zoe','amadeus','petra','helga','marlin'], foes=D.COMMON.slice(0,8).map(x=>team(x));
out({page,twice:E.mirror(page),attack:seen(defender,slots),defense:seen(attacker,E.mirror(slots)),
     holds:[ids,E.mirror(ids)].map(x=>E.evaluate(team(x),foes,{defending:true}).win)});""")
        self.assertEqual((r["page"], r["twice"]), ([1, 0, 4, 3, 2], [0, 1, 2, 3, 4]))
        self.assertEqual(r["attack"], {"front": [2, 3], "last": 2})  # Three open on the front right, and the back left lasts longest:
        self.assertEqual(r["defense"], r["attack"])                  # the same places on both pages of the game.
        self.assertGreater(r["holds"][0], 2 * r["holds"][1])

    def test_matches_recorded_battles(self):
        """Ten replays watched in the game (tests/fixtures/arena_replays.json), all won by the attacker. Stats follow from the lineup Powers
        alone. The winner has to be right every time; how long a battle took and how much Health was left only on average."""
        r = self.js("""
const {battles}=require('./tests/fixtures/arena_replays.json');
const side=({ids,power,gear,master})=>{const k=E.developed(ids.map(id=>({id,type:type[id]})),power*1e6);return ids.map(id=>({...hero(id,k,5,gear),master}));};
out(battles.map(b=>{const x=E.evaluate(side(b.attacker),side(b.defender));return [x.win,x.time-b.seconds,b.left===null?null:x.margin-b.left];}));""")
        wins, late, more = zip(*r)
        more = [v for v in more if v is not None]
        self.assertEqual((len(wins), len(more)), (10, 9))
        self.assertGreater(min(wins), 0.65)
        self.assertLess(fmean(map(abs, late)), 4)
        self.assertLess(abs(fmean(late)), 1.5)
        self.assertLess(fmean(map(abs, more)), 0.2)

    def test_timing_and_walking(self):
        """Archers shoot from where they stand; infantry and cavalry lose time on the way to the next squad. A cast takes the place of
        basic attacks."""
        r = self.js("""
const five=['howard','forrest','seth','edwin','eric'], shooters=['marlin','saul','jaeger','quinn','diana'];
// Overwhelming damage: the front falls first and then one back squad after the other.
const time=(ids,over)=>E.battle(ids.map(id=>E.compile(plain(id,{atk:1e9}))),idle.concat(plain('olive',{atk:0})).map(E.compile),E.assume({...even,...over}),null).time;
const cast=castTime=>dent([plain('howard',{skills:[5,0,0]}),...idle.slice(1),plain('olive',{atk:0})],{...once,begin:from(1.5),timeLimit:6,castTime:[castTime,1,1,1]});
out({walk:[0,2].map(walk=>[five,shooters].map(ids=>time(ids,{walk}))),cast:[1,4].map(cast)});""")
        (near, archers), (far, still) = r["walk"]
        self.assertAlmostEqual(archers, still, places=9)
        self.assertAlmostEqual(far - near, 3 * 2, places=9)
        self.assertGreater(r["cast"][0], r["cast"][1])

    def test_control_healing_and_timeout(self):
        r = self.js("""
const ids=['howard','forrest','seth','olive','edwin'], foe=ids.map(id=>plain(id));
const run=(x,o)=>E.evaluate(x,foe,Object.assign({runs:100},o));
const swap=f=>[plain('howard'),plain('forrest'),plain('seth'),plain('olive'),f];
const tanks=ids.map(id=>plain(id,{hp:1e9}));
out({stunOff:run(swap(plain('jabel'))).control, stunOn:run(swap(plain('jabel',{skills:[5,0,0]}))).control,
     healOff:run(swap(plain('hilde'))).margin, healOn:run(swap(plain('hilde',{skills:[5,5,0]}))).margin,
     timeout:E.evaluate(tanks,tanks,{runs:1})});""")
        self.assertEqual(r["stunOff"], 0)
        self.assertGreater(r["stunOn"], 1)
        self.assertGreater(r["healOn"], r["healOff"])
        self.assertEqual((r["timeout"]["timeout"], r["timeout"]["win"]), (1, 0))

    def test_search_finds_a_near_best_lineup(self):
        """Every ordered lineup from an eight-hero pool is evaluated and compared with the staged search."""
        r = self.js("""
const pool=team(['eric','zoe','howard','jabel','hilde','petra','marlin','quinn'],0.98);
const foe=team(['amadeus','eric','petra','jaeger','marlin']);
const r=E.recommend(pool,foe);
const all=[]; const go=(h)=>{ if(h.length===5){all.push(h);return;} for(const p of pool) if(!h.includes(p)) go([...h,p]); }; go([]);
const f=foe.map(E.compile), u=new Map(pool.map(p=>[p,E.compile(p)])), A=E.assume();
const value=l=>{const x=E.battle(l.map(p=>u.get(p)),f,A,null);return x.score+x.margin;};
const quick=all.map(l=>[value(l),l]).sort((a,b)=>b[0]-a[0]);
let best=0; for(const [,l] of quick.slice(0,300)) best=Math.max(best,E.evaluate(l,foe,{runs:60,seed:500009}).win);
out({n:all.length, best, win:r.best[0].result.win, sets:r.best.map(b=>b.lineup.map(x=>x.id).sort().join()),
     sorted:r.best.every((b,i)=>!i||r.best[i-1].result.win>=b.result.win), range:r.best.every(({result:x})=>x.rates.length===E.SETS.length&&x.low<=x.win&&x.win<=x.high)});""")
        self.assertEqual(r["n"], 6720)
        # The exhaustive figure is the luckiest of 300 short runs, so it sits a little above the true best.
        self.assertGreater(r["win"], r["best"] - 0.15)
        self.assertEqual(len(set(r["sets"])), 3)
        self.assertTrue(r["sorted"] and r["range"])

    def test_exclusive_gear_levels(self):
        """Odd gear levels raise the Conquest skill; even levels only raise the Expedition skill."""
        r = self.js("""
const at=g=>E.compile(plain('jabel',{gear:g})).stats.reduce((s,e)=>s+e.v,0);
out(Array.from({length:11},(_,g)=>at(g)));""")
        self.assertEqual(r, [0, 10, 10, 15, 15, 20, 20, 25, 25, 30, 30])

    def test_escorts(self):
        """Ten escorts with a third of the hero's stats: 10/3 more attack and Health per squad, cleared by area skills."""
        r = self.js("""
const five=['howard','forrest','seth','edwin','olive'].map(id=>plain(id)), first={timeLimit:1};
// When every hit reaches a hero, escorts add the same share to attack and to total Health, so the dent does not change.
out({alone:dent(five,{...first,escorts:0}), escorted:dent(five,{...first,heroWeight:1e12}),
     // Overwhelming damage: a squad lands 11 hits a second and one hit fells one unit, so only the two front squads fall.
     // When escorts take the hits first, their two heroes are still standing after that second.
     overkill:[1,1e-15].map(heroWeight=>dent(five.map(f=>({...f,atk:1e9})),{...first,heroWeight})),
     // One cast each and no basic attacks. Howard's 280% reaches a whole squad, Quinn's 560% a single unit.
     area:dent([plain('howard',{skills:[5,0,0]}),...idle.slice(1),plain('olive',{atk:0})],once),
     single:dent([plain('quinn',{skills:[5,0,0]}),...idle.slice(1),plain('olive',{atk:0})],once),
     // Hits spread over the whole group: with a quarter of its Health left, nine of ten escorts still attack.
     late:[1,0.25].map(left=>E.escortsUp(10*left,10)),
     finite:E.SETS.every(A=>Number.isFinite(E.battle(team(['eric','zoe','jabel','jaeger','marlin']).map(E.compile),idle.concat(plain('olive')).map(E.compile),A,E.rng(3)).margin))});""")
        self.assertGreater(r["alone"], 0)
        self.assertAlmostEqual(r["alone"], r["escorted"], places=9)
        self.assertAlmostEqual(r["overkill"][0], 2 / 5, places=9)
        self.assertAlmostEqual(r["overkill"][1], 2 / 5 * 10 / 13, places=9)
        self.assertGreater(r["area"], 3 * r["single"])
        self.assertAlmostEqual(r["late"][0], 10, places=2)
        self.assertAlmostEqual(r["late"][1], 9.2, delta=0.1)
        self.assertTrue(r["finite"])

    def test_corrected_hero_details(self):
        """Details that one source had wrong; two others and the Chinese skill text agree on these."""
        r = self.js("""
const solo=(id,skills,gear,over)=>dent([plain(id,{skills,gear}),...idle],{escorts:0,...over}), H=D.HEROES;
const to=f=>E.compile(f).casts.flatMap(c=>c.effects.map(e=>[e.to,Math.round(e.v*10)/10]));
out({onslaught:solo('amadeus',[0,0,5],0,{timeLimit:1})/solo('amadeus',[0,0,0],0,{timeLimit:1}),
     hurt:E.compile(plain('amadeus',{skills:[0,0,5]})).conds.map(e=>[e.stat,e.v,e.above,e.below===undefined]),
     deck:solo('petra',[0,5,0],9,once)/solo('petra',[0,5,0],0,once),
     petalbloom:to(plain('yeonwoo',{skills:[5,0,0]})), marked:to(plain('olive',{skills:[5,5]})),
     unmarked:to(plain('olive',{skills:[5,0]})), markOnly:to(plain('olive',{skills:[0,5]})),
     epics:[['chenko','fahd','gordon'],['amane','yeonwoo','quinn','diana']].map(l=>new Set(l.map(id=>H[id].stats.join())).size),
     howard:H.howard.stats});""")
        self.assertAlmostEqual(r["onslaught"], 1.48, places=6)  # Active from the start: above half Health, not below.
        self.assertEqual(r["hurt"], [["atk", 48, 50, True]])
        self.assertAlmostEqual(r["deck"], (155 + 750) / (5 + 600), places=6)
        self.assertEqual(r["petalbloom"], [["one", 100], ["one", 175], ["area", 210]])
        self.assertEqual(r["marked"], [["area", 252], ["one", 75.6]])
        self.assertEqual((r["unmarked"], r["markOnly"]), ([["area", 252]], []))
        self.assertEqual(r["epics"], [1, 1])
        self.assertEqual(r["howard"], [1361, 2220, 26640])

    def test_own_lineup_is_always_compared(self):
        """The player's own lineup stays option 1 unless another one has a higher win rate, and its result comes back separately."""
        r = self.js("""
const foe=team(['amadeus','eric','petra','jaeger','marlin']), ids=x=>x.lineup.map(f=>f.id);
const five=['marlin','jaeger','zoe','jabel','eric'], pool=team([...five,'hilde','quinn'],1);
const a=E.recommend(team(five,1),foe,{lineup:five}), b=E.recommend(pool,foe,{lineup:five}), good=ids(b.best[0]);
const c=E.recommend(pool,foe,{lineup:good});
out({own:[ids(a.current),ids(b.current)].map(x=>x.join()), wins:[a,b,c].map(x=>[x.best[0].result.win,x.current.result.win]),
     orders:a.best.every(x=>ids(x).slice().sort().join()===five.slice().sort().join()), kept:ids(c.best[0]).join()===good.join(),
     none:E.recommend(team(five,1),foe).current});""")
        self.assertEqual(r["own"], ["marlin,jaeger,zoe,jabel,eric"] * 2)
        for best, current in r["wins"]:
            self.assertGreaterEqual(best, current)
        self.assertGreater(r["wins"][0][0], r["wins"][0][1], "a fragile front row should be improved by reordering")
        self.assertTrue(r["orders"] and r["kept"])
        self.assertIsNone(r["none"])

    def test_opponent_estimate_follows_power(self):
        """Heroes, stars and skills give a fixed part of the Power, so stats grow more slowly than Power."""
        r = self.js("""
const pool=team(['eric','zoe','jabel','jaeger','marlin'],2), five=x=>x.split(' ').map(id=>({id,type:type[id]})), at=(x,p)=>E.developed(five(x),p);
const a='zoe amadeus hilde marlin petra', epic='howard chenko gordon quinn diana', bare=x=>five(x).reduce((sum,f)=>{const size=D.HEROES[f.id].stats[2]/D.POWER.size[f.type];return sum+87840*size+(size<9?67680:101520);},0);
out({same:E.estimateStats('petra',pool),scaled:E.estimateStats('petra',pool,1.5),base:D.HEROES.petra.stats,
     bare:[a,epic].map(x=>[0.999,1,1.001].map(k=>at(x,bare(x)*k))),more:at(a,11e6)/at(a,10e6),
     // The owner's lineup: 10,950,170 Power, and the hero screens showed 1.41 times the base stats on average.
     seen:at('helga zoe marlin jabel petra',10950170)});""")
        self.assertEqual(r["same"], [2 * v for v in r["base"]])
        self.assertEqual(r["scaled"], [3 * v for v in r["base"]])
        for below, base, above in r["bare"]:
            self.assertAlmostEqual(base, 1, places=9)
            self.assertLess(below, 1)
            self.assertGreater(above, 1)
            self.assertAlmostEqual(below, above, delta=0.002)
        self.assertAlmostEqual(r["more"], 1.06, delta=0.01)
        self.assertAlmostEqual(r["seen"], 1.41, delta=0.02)

    def test_defending_against_several_lineups(self):
        """The defender wins when time runs out, and a result over several attackers is the average of all of them."""
        r = self.js("""
const tanks=['howard','forrest','seth','olive','edwin'].map(id=>plain(id,{hp:1e9}));
const mine=team(['zoe','howard','marlin','jabel','amadeus']), [a,b,c]=[['eric','zoe','jaeger','petra','amadeus'],['howard','helga','jabel','marlin','saul'],['olive','edwin','seth','quinn','diana']].map(l=>team(l));
const all=E.evaluate(mine,[a,b,c],{defending:true}), own=['marlin','zoe','quinn','howard','jabel'];
const pool=team([...own,'amadeus']), s=E.recommend(pool,[a,b],{lineup:own,defending:true}), same=x=>JSON.stringify(E.assess(x.lineup,[a,b],true))===JSON.stringify(x.result);
out({timeout:[false,true].map(defending=>E.evaluate(tanks,tanks,{runs:12,defending}).win), foes:all.byFoe, win:all.win, sets:all.rates.length===E.SETS.length,
     one:JSON.stringify(E.evaluate(mine,a))===JSON.stringify(E.evaluate(mine,[a])),
     listed:[...s.best,s.current].every(same), best:s.best[0].result.win, own:s.current.result.win, ids:s.current.lineup.map(f=>f.id)});""")
        self.assertEqual(r["timeout"], [0, 1])
        self.assertEqual((len(r["foes"]), r["sets"]), (3, True))
        self.assertAlmostEqual(sum(r["foes"]) / 3, r["win"], places=9)
        self.assertGreater(r["foes"][2], r["foes"][0], "rare heroes should be easier to hold off than legendary ones")
        self.assertTrue(r["one"] and r["listed"])  # Positions tried by hand on the page show the same numbers as the list.
        self.assertGreater(r["best"], r["own"])
        self.assertEqual(r["ids"], ["marlin", "zoe", "quinn", "howard", "jabel"])

    def test_blank_inputs_are_estimated(self):
        """One typed number is enough per hero. Heroes without numbers and blank skill levels follow from the others."""
        r = self.js("""
const s=id=>D.HEROES[id].stats, f=(id,atk=0,def=0,hp=0,more)=>({id,atk,def,hp,skills:[null,null,null],...more});
const show=list=>E.fill(list).map(x=>({grown:[x.atk,x.def,x.hp].map((v,i)=>Math.round(v/s(x.id)[i]*100)/100),skills:x.skills}));
out({blank:show([f('eric'),f('quinn')]),
     typed:show([f('eric',2*s('eric')[0]),f('marlin',4*s('marlin')[0]),f('petra',0,3*s('petra')[1],1.5*s('petra')[2],{skills:[1,null,0]}),f('zoe'),f('howard',0,0,0,{half:true})]),
     // Development 1.0, 1.0, 0.8 and 0.5 of the best: well developed, halfway and behind.
     levels:show([['eric',1],['zoe',1],['marlin',0.8],['jabel',0.5]].map(([id,k])=>f(id,k*s(id)[0]))).map(x=>x.skills[0]),
     five:E.strongest(E.fill(['eric','zoe','marlin','jabel','petra','quinn','saul'].map((id,i)=>f(id,(i+1)*s(id)[0])))).map(x=>x.id)});""")
        self.assertEqual(r["blank"], [{"grown": [1, 1, 1], "skills": [5, 5, 5]}] * 2)
        eric, marlin, petra, zoe, howard = r["typed"]
        self.assertEqual((eric["grown"], marlin["grown"]), ([2] * 3, [4] * 3))
        self.assertEqual((petra["grown"], petra["skills"][0], petra["skills"][2]), ([2.25, 3, 1.5], 1, 0))  # Typed values stay.
        self.assertEqual(zoe["grown"], [2.75] * 3)  # As developed as the others: (2 + 4 + 2.25) / 3.
        for value in howard["grown"]:
            self.assertAlmostEqual(value, 2.75 * 0.75, delta=0.01)
        self.assertEqual(r["levels"], [5, 5, 3, 2])
        self.assertEqual(r["five"], ["saul", "quinn", "petra", "jabel", "marlin"])

    def test_master_bonus(self):
        """Each level adds 2% Attack and Health, for heroes and escorts separately."""
        r = self.js("""
const c=master=>{const x=E.compile(plain('eric',{master}));return [x.atk,x.hp,x.escAtk,x.escHp,x.def];};
const a=team(['eric','zoe','jabel','jaeger','marlin']), up=(l,master)=>l.map(f=>({...f,master}));
out({none:c(undefined),hero:c([10,0]),escort:c([0,5]),wins:[[0,0],[5,5],[10,10]].map(m=>E.evaluate(up(a,m),a).win)});""")
        self.assertEqual(r["none"], [2000, 20000, 2000, 20000, 2000])
        self.assertEqual(r["hero"], [2400, 24000, 2000, 20000, 2000])
        self.assertEqual(r["escort"], [2000, 20000, 2200, 22000, 2000])
        self.assertLess(r["wins"][0], r["wins"][1])
        self.assertLess(r["wins"][1], r["wins"][2])

    def test_attackers_adapt_and_small_differences_count(self):
        """Attackers may swap positions inside their rows, and every shown result says what 5% more or less strength would do."""
        r = self.js("""
const mine=team(['zoe','howard','marlin','jabel','amadeus']), foe=team(['eric','amadeus','petra','jaeger','marlin'],0.9);
const orders=[[0,1,2,3,4],[1,0,2,3,4],[0,1,4,3,2],[1,0,3,2,4]].map(p=>p.map(i=>foe[i]));
const wins=orders.map(x=>E.evaluate(mine,x,{defending:true}).win), a=E.assess(mine,foe,false), d=E.assess(mine,[foe,mine],true);
out({spread:Math.max(...wins)-Math.min(...wins),near:[a,d].map(x=>[x.near[0],x.win,x.near[1]])});""")
        self.assertEqual(r["spread"], 0)  # The listed order inside a row does not matter: the best one against this defense is used.
        for stronger, now, weaker in r["near"]:
            self.assertLessEqual(stronger, now)
            self.assertLessEqual(now, weaker)
            self.assertGreater(weaker - stronger, 0.05)

    def test_two_infantry_in_front_win_ties(self):
        """Every order wins against opponents who do not fight back. Then guides decide, unless the player's own order is as good."""
        r = self.js("""
const own=['jabel','marlin','quinn','eric','zoe'], five=own.map(id=>plain(id)), foe=five.map(f=>({...f,atk:0}));
const first=o=>E.recommend(five,foe,{runs:12,...o}).best[0].lineup.map(f=>f.id), free=first();
out({free:free.slice(0,2).map(id=>type[id]), kept:first({lineup:own}).join()===own.join()});""")
        self.assertEqual(r, {"free": ["inf", "inf"], "kept": True})

    def test_common_lineups_are_valid(self):
        r = self.js("out(D.COMMON.map(ids=>[ids.length,new Set(ids).size,ids.every(id=>D.HEROES[id])]));")
        self.assertGreaterEqual(len(r), 6)
        self.assertTrue(all(row == [5, 5, True] for row in r), r)

    def test_saved_inputs_round_trip(self):
        """Inputs are kept as one line of text that members can also copy; anything invalid in it is ignored."""
        r = self.js("""
const S=require('./static/arena-store.js'), digits=x=>String(x).replace(/[^0-9]/g,''), state=S.empty();
Object.assign(state,{day:'20261230',power:'8744106',of:['zoe','eric','jabel','marlin','quinn'],master:['3','10'],gear:'6',us:['howard','zoe','','marlin','quinn'],def:['zoe','eric','marlin','hilde','jabel']});
state.typed.marlin={...S.hero(),atk:'5,200',skills:['5','','0'],gear:'10'}; state.typed.eric={...S.hero(),on:true,half:true}; state.typed.zoe=S.hero();
state.vs=[{ids:['eric','zoe','jaeger','petra','amadeus'],power:'12100000',master:['7',''],gear:'10'}]; state.by=[{ids:['howard','helga','jabel','marlin','saul']}];
const text=S.encode(state,digits), back=S.decode(text), junk=S.decode('AA1 d=1234 us=eric.eric.zoe.. def=zoe.eric p=12x/eric.zoe m=11.2 vs=eric.zoe... by=zoe.eric.nobody.saul.petra '+
  'h=nobody/1/1/1/555/3/1 h=__proto__/1/1/1/555/3/1 h=eric/1e9/1/1/555/3/1 h=zoe/1/1/1/555/11/1 h=zoe/1/1/1/559/1/1 h=<b>/1/1/1/555/1/1 us zz=1');
const five=['howard','jabel','marlin','quinn'], foe=(first,power='')=>({ids:[first,...five],power,master:['',''],gear:''});
// Text saved before exclusive gear was part of these levels.
const old=S.decode('AA1 m=3.10 vs=eric.zoe.jaeger.petra.amadeus/12100000/7.'), marks=x=>[...x.master,x.gear];
const add=(...list)=>list.reduce((all,x)=>S.remember(all,x),[]).map(x=>x.ids[0]+x.power);
out({text,back,again:S.encode(back,digits)===text,none:[S.decode(''),S.decode('hello'),S.decode(null)],junk:JSON.stringify(junk)===JSON.stringify(S.empty()),
     // A Power added later belongs to the same opponent; another Power is somebody else with the same lineup.
     recent:add(foe('eric'),foe('zoe','5'),foe('eric','7'),foe('eric','8')),kept:add(...Array.from({length:20},(_,i)=>foe('eric',String(i+1)))).length,
     old:[marks(old),marks(old.vs[0]),S.encode(old,digits).includes('m=3.10 ')],marks:['m=3.2.','m=3.2.11','m=..0','m=3'].map(x=>marks(S.decode('AA1 '+x)).join('|')),
     long:S.decode('AA1 '+'vs=eric.zoe.jaeger.petra.amadeus '.repeat(50)).vs.length});""")
        self.assertEqual(r["text"], "AA1 d=20261230 us=howard.zoe..marlin.quinn def=zoe.eric.marlin.hilde.jabel p=8744106/zoe.eric.jabel.marlin.quinn m=3.10.6 h=eric////---//3 h=marlin/5200///5-0/10/0 "
                                    "vs=eric.zoe.jaeger.petra.amadeus/12100000/7..10 by=howard.helga.jabel.marlin.saul")
        self.assertEqual(r["back"]["typed"]["marlin"], {"atk": "5200", "def": "", "hp": "", "skills": ["5", "", "0"], "gear": "10", "on": False, "half": False})
        self.assertEqual((r["back"]["us"], r["back"]["power"], r["back"]["master"], r["back"]["gear"]), (["howard", "zoe", "", "marlin", "quinn"], "8744106", ["3", "10"], "6"))
        self.assertEqual(r["back"]["of"], ["zoe", "eric", "jabel", "marlin", "quinn"])
        self.assertEqual(r["back"]["vs"], [{"ids": ["eric", "zoe", "jaeger", "petra", "amadeus"], "power": "12100000", "master": ["7", ""], "gear": "10"}])
        self.assertEqual(r["old"], [["3", "10", ""], ["7", "", ""], True])
        self.assertEqual(r["marks"], ["||", "||", "||0", "||"])  # Broken levels are ignored, a gear level of 0 is not.
        self.assertTrue(r["again"] and r["junk"])
        self.assertEqual(r["none"], [None, None, None])
        self.assertEqual(r["recent"], ["eric8", "eric7", "zoe5"])
        self.assertEqual((r["kept"], r["long"]), (8, 8))


if __name__ == "__main__":
    unittest.main()
