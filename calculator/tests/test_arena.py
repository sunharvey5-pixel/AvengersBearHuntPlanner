"""Arena engine: battle rules, search quality and data coverage, run through Node like the browser does."""
import json
from pathlib import Path
import shutil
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
// Share of the opponents' total Health removed in a battle where they do not hit back. Averages replace chance.
const dent=(mine,over,foe=['eric','zoe','jabel','jaeger','marlin'].map(id=>plain(id,{atk:0})))=>
  E.battle(mine.map(E.compile),foe.map(E.compile),E.assume(over),null).margin;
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
       .map(x=>E.evaluate(x,x,{runs:2700})).map(x=>[x.win,x.timeout])});""")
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
const five={inf:['eric','zoe','helga','amadeus','howard'],cav:['jabel','hilde','petra','chenko','fahd'],arc:['marlin','saul','jaeger','quinn','diana']};
const win=(a,b)=>E.evaluate(five[a].map(id=>plain(id)),five[b].map(id=>plain(id)),{runs:1}).win;
out([win('inf','cav'),win('cav','arc'),win('arc','inf'),win('cav','inf'),win('arc','cav'),win('inf','arc')]);""")
        self.assertEqual(r, [1, 1, 1, 0, 0, 0])

    def test_opening_targets_and_retargeting(self):
        r = self.js("""
const A=E.assume(), count=[0,0,0,0,0]; for(const t of A.targets) count[t[0]]++;
// Five attackers that kill in one hit: the order of death is the targeting order.
const mine=['eric','zoe','jabel','jaeger','marlin'].map(id=>E.compile(plain(id,{atk:1e6,hp:1e9})));
const foe=['eric','zoe','jabel','jaeger','marlin'].map(id=>E.compile(plain(id,{atk:1})));
const r=E.battle(mine,foe,A,null);
out({count,valid:A.targets.every(t=>t.slice().sort().join()==='0,1,2,3,4'),time:r.time,score:r.score});""")
        self.assertEqual(r["count"], [2, 3, 0, 0, 0])
        self.assertTrue(r["valid"])
        self.assertEqual(r["score"], 1)
        # Both front heroes fall at 1s, then everyone moves on to one back hero per second: 2s, 3s, 4s.
        self.assertAlmostEqual(r["time"], 4, delta=0.11)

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
let best=0; for(const [,l] of quick.slice(0,300)) best=Math.max(best,E.evaluate(l,foe,{runs:63,seed:500009}).win);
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
out({alone:dent(five,{...first,escorts:0}), escorted:dent(five,{...first,singleHit:'hero'}),
     // Overwhelming damage: a squad lands 11 hits a second and one hit fells one unit, so only the two front squads fall.
     // When escorts take the hits first, their two heroes are still standing after that second.
     overkill:['random','escorts'].map(singleHit=>dent(five.map(f=>({...f,atk:1e9})),{...first,singleHit})),
     // One cast each and no basic attacks. Howard's 280% reaches a whole squad, Quinn's 560% a single unit.
     area:dent([plain('howard',{skills:[5,0,0]}),...idle.slice(1),plain('olive',{atk:0})],{timeLimit:4,attackInterval:99}),
     single:dent([plain('quinn',{skills:[5,0,0]}),...idle.slice(1),plain('olive',{atk:0})],{timeLimit:4,attackInterval:99}),
     finite:E.SETS.every(A=>Number.isFinite(E.battle(team(['eric','zoe','jabel','jaeger','marlin']).map(E.compile),idle.concat(plain('olive')).map(E.compile),A,E.rng(3)).margin))});""")
        self.assertGreater(r["alone"], 0)
        self.assertAlmostEqual(r["alone"], r["escorted"], places=9)
        self.assertAlmostEqual(r["overkill"][0], 2 / 5, places=9)
        self.assertAlmostEqual(r["overkill"][1], 2 / 5 * 10 / 13, places=9)
        self.assertGreater(r["area"], 3 * r["single"])
        self.assertTrue(r["finite"])

    def test_corrected_hero_details(self):
        """Details that one source had wrong; two others and the Chinese skill text agree on these."""
        r = self.js("""
const solo=(id,skills,gear,over)=>dent([plain(id,{skills,gear}),...idle],{escorts:0,...over}), H=D.HEROES;
const to=f=>E.compile(f).casts.flatMap(c=>c.effects.map(e=>[e.to,Math.round(e.v*10)/10]));
const once={timeLimit:3,attackInterval:99};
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
        """Option 1 is never worse than the player's own lineup, and its result comes back separately."""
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
        r = self.js("""
const pool=team(['eric','zoe','jabel','jaeger','marlin'],2);
out([E.estimateStats('petra',pool,0,0),E.estimateStats('petra',pool,100,150),D.HEROES.petra.stats]);""")
        self.assertEqual(r[0], [2 * v for v in r[2]])
        self.assertEqual(r[1], [3 * v for v in r[2]])


if __name__ == "__main__":
    unittest.main()
