#!/usr/bin/env python3
"""
AvengersBearHuntPlanner · 本地服务器（纯 Python 3 标准库，不用装任何东西）

  python3 server.py                  只有这台 Mac 能打开：http://127.0.0.1:8787
  python3 server.py --open           启动后自动用浏览器打开（启动计算器.command 用的就是这个）
  python3 server.py --host 0.0.0.0   同一 Wi-Fi 下的手机、电脑也能打开
  python3 server.py --port 9000      换端口

成员每点一次「计算」，填的数据和结果都存进 data/bear.db（SQLite），成员的手机、电脑上什么都不留。
  submissions = 每次提交（输入、结果都是 JSON）；marches = 每次提交的每一队一行；
  latest_submissions / latest_marches = 每人最新一次（视图，可以直接用 SQL 查）。
右侧拖动轴松手后的重算走 /api/whatif，不存数据库。
管理页 /admin 要口令：第一次启动时随机生成，存在 data/admin_token.txt，启动时终端里会打印带口令的链接。
"""
import argparse
import concurrent.futures
import contextlib
import csv
import errno
import hashlib
import hmac
import io
import json
import multiprocessing
import os
import re
import secrets
import signal
import shutil
import sqlite3
import sys
import threading
import time
import traceback
import unicodedata
import urllib.request
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine  # noqa: E402
import security  # noqa: E402

STATIC = os.path.realpath(os.path.join(HERE, "static"))
DATA = os.path.join(HERE, "data", "store")
DB_PATH = os.path.join(DATA, "bear.db")
TOKEN_PATH = os.path.join(DATA, "admin_token.txt")
MAX_BODY = security.MAX_BODY
COMPUTE_TIMEOUT = 45
MAX_DB_BYTES = 256 * 1024 * 1024
MAX_SUBMISSIONS = 20_000
MIN_FREE_BYTES = 1024 * 1024 * 1024
RATE_MAX, RATE_WINDOW = 20, 600          # 每个来源 10 分钟内最多算 20 次
WHATIF_MAX = int((engine.load_alliance().get("whatif") or {}).get("rate_per_10min", 120))  # 拖动轴重算，另算
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".png": "image/png", ".svg": "image/svg+xml"}
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
                               "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
}
VERSION = 7  # 改了页面或接口就加 1：旧版本还在运行时，新的启动文件会提示先关掉旧窗口
PUBLIC_GET_PATHS = security.public_paths(STATIC)

MSG = {
    "busy": engine.m("现在算的人太多，请过一会儿再点。", "Too many people are calculating right now; please try again shortly."),
    "rate": engine.m("算得太频繁了，请过几分钟再试。", "Too many calculations; please wait a few minutes."),
    "wrate": engine.m("拖得太频繁了，请过一会儿再拖；现在显示的是估算。", "Too many adjustments; please wait a bit. Showing an estimate for now."),
    "bad": engine.m("数据格式不对，请刷新页面再试。", "Bad request; please reload the page and try again."),
    "big": engine.m("提交的数据太大。", "Request too large."),
    "fail": engine.m("计算出错了，请把截图发给管理员。", "Something went wrong; please send a screenshot to the admin."),
    "slow": engine.m("计算超时，请再试一次。", "The calculation timed out; please try again."),
    "json": engine.m("请从计算器页面提交。", "Please submit from the planner page."),
    "frate": engine.m("意见提交得太频繁了，请过几分钟再试。", "Too much feedback at once; please wait a few minutes."),
    "fshort": engine.m("意见至少写 2 个字。", "Please write at least 2 characters."),
    "flong": engine.m("意见最多 1000 个字。", "Feedback can be at most 1000 characters."),
    "ffull": engine.m("意见箱满了，请直接联系管理员。", "The feedback box is full; please contact the admin directly."),
    "pin_bad": engine.m("提交口令要 4～12 位数字或字母。", "The save code must be 4–12 letters or digits."),
    "pin_need": engine.m("这个游戏名 / ID 设了提交口令，这次没填口令，所以没有保存（方案照常显示）。忘了口令请找管理员重置。",
                         "This name / ID has a save code and none was entered, so this result was not saved (the plan is still shown). Ask the admin to reset a forgotten code."),
    "pin_wrong": engine.m("提交口令不对，这次没有保存（方案照常显示）。忘了口令请找管理员重置。",
                          "Wrong save code, so this result was not saved (the plan is still shown). Ask the admin to reset a forgotten code."),
    "pin_locked": engine.m("口令错了太多次，10 分钟后再试；这次没有保存（方案照常显示）。",
                           "Too many wrong save codes; try again in 10 minutes. This result was not saved (the plan is still shown)."),
    "save_fail": engine.m("这次没存进数据库（方案照常显示），请稍后再算一次。", "This result couldn't be saved (the plan is still shown); please try again later."),
}
FB_MAX_LEN = 1000      # 每条意见最多多少字
FB_MAX_ROWS = 5000     # 意见箱最多存多少条（防止被刷）
FB_KINDS = {"idea": "功能建议", "bug": "算得不对 / 出错", "other": "其他"}

# 由 main() 设置
POOL = None
SLOTS = None
ADMIN_TOKEN = ""
GATEWAY_TOKEN = ""


# ------------------------------------------------------------------ 数据库
def db():
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    return contextlib.closing(con)


MEMBER_KEY = "CASE WHEN gid <> '' THEN 'g' || gid ELSE 'n' || name END"


def init_db():
    security.private_data(DATA)
    with db() as con, con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            name TEXT NOT NULL,
            gid TEXT NOT NULL DEFAULT '',
            lang TEXT NOT NULL DEFAULT 'zh',
            input TEXT NOT NULL,
            result TEXT NOT NULL)""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_sub_name ON submissions(name)")
        # 每队一行，方便直接用 SQL / Excel 看「谁的哪一队去哪辆车、带多少兵」
        con.execute("""CREATE TABLE IF NOT EXISTS marches (
            submission_id INTEGER NOT NULL,
            idx INTEGER NOT NULL,
            march TEXT NOT NULL,
            role TEXT NOT NULL,
            role_zh TEXT NOT NULL,
            leaders TEXT NOT NULL DEFAULT '',
            heroes TEXT NOT NULL DEFAULT '',
            lead TEXT NOT NULL DEFAULT '',
            inf INTEGER NOT NULL, cav INTEGER NOT NULL, arc INTEGER NOT NULL,
            total INTEGER NOT NULL, cap_limit INTEGER NOT NULL, capacity INTEGER NOT NULL,
            PRIMARY KEY (submission_id, idx))""")
        con.execute(f"""CREATE VIEW IF NOT EXISTS latest_submissions AS
            SELECT * FROM submissions WHERE id IN (SELECT MAX(id) FROM submissions GROUP BY {MEMBER_KEY})""")
        con.execute("""CREATE VIEW IF NOT EXISTS latest_marches AS
            SELECT s.name, s.gid, s.ts, m.* FROM marches m JOIN latest_submissions s ON s.id = m.submission_id""")
        # 提交口令（选填）：只存加盐后的散列。设了口令的游戏名 / ID，口令不对的提交不保存
        con.execute("""CREATE TABLE IF NOT EXISTS member_pins (
            k TEXT PRIMARY KEY,
            salt TEXT NOT NULL,
            hash TEXT NOT NULL,
            ts TEXT NOT NULL)""")
        # 成员意见（页面底部的意见栏）
        con.execute("""CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            name TEXT NOT NULL DEFAULT '',
            kind TEXT NOT NULL DEFAULT 'other',
            text TEXT NOT NULL,
            lang TEXT NOT NULL DEFAULT 'zh',
            done INTEGER NOT NULL DEFAULT 0)""")
        # 旧版本存的提交补上 marches；个别旧记录格式不对就跳过，不影响启动
        todo = con.execute("SELECT id, result FROM submissions WHERE id NOT IN (SELECT DISTINCT submission_id FROM marches)").fetchall()
        for r in todo:
            try:
                insert_marches(con, r["id"], json.loads(r["result"]))
            except (KeyError, TypeError, ValueError) as e:
                print(f"（提示）第 {r['id']} 条旧记录没能拆成每队一行：{e!r}", file=sys.stderr)
    security.private_data(DATA)


def insert_marches(con, sid, res):
    rows = []
    for i, x in enumerate(res.get("marches", [])):
        rows.append((sid, i, x["name"], x["role"], x["role_label"]["zh"], x.get("leaders", ""),
                     "+".join(h["zh"] + ("*" if h.get("lead") else "") for h in x["heroes"]),
                     next((h["id"] for h in x["heroes"] if h.get("lead")), ""),
                     x["troops"]["inf"], x["troops"]["cav"], x["troops"]["arc"], x["total"], x["limit"], x["capacity"]))
    con.executemany("INSERT OR REPLACE INTO marches VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)


def ensure_storage_budget():
    size = sum(os.path.getsize(path) for path in (DB_PATH, DB_PATH + "-wal") if os.path.exists(path))
    if size >= MAX_DB_BYTES or shutil.disk_usage(DATA).free < MIN_FREE_BYTES:
        raise sqlite3.OperationalError("Local storage budget reached")


def save_submission(inp, res):
    stored = {k: v for k, v in res.items() if k != "sim"}  # sim 是给网页拖动轴的模型数据，不用存
    with db() as con, con:
        ensure_storage_budget()
        if con.execute("SELECT COUNT(*) FROM submissions").fetchone()[0] >= MAX_SUBMISSIONS:
            raise sqlite3.OperationalError("Submission budget reached")
        cur = con.execute("INSERT INTO submissions(ts, name, gid, lang, input, result) VALUES (?, ?, ?, ?, ?, ?)",
                          (time.strftime("%Y-%m-%d %H:%M:%S"), inp["name"], inp["gid"], inp["lang"],
                           json.dumps(inp, ensure_ascii=False),
                           json.dumps(dict(stored, x0_stats=x0_summary(res)), ensure_ascii=False)))
        insert_marches(con, cur.lastrowid, res)
        return cur.lastrowid


# ------------------------------------------------------------------ 成员身份与提交口令
def member_key(name, gid):
    """和 MEMBER_KEY 一样：填了游戏 ID 按 ID，没填按游戏名。"""
    return ("g" + gid) if gid else ("n" + name)


PIN_RE = re.compile(r"[0-9A-Za-z]{4,12}")
PIN_ITER = 120_000
PIN_FAILS = {}            # 成员 → 最近答错口令的时间（只在内存里）
PIN_FAIL_MAX, PIN_FAIL_WINDOW = 8, 600
PIN_LOCK = threading.Lock()


def norm_pin(v):
    """口令：去掉空白、全角转半角；格式不对返回 None。"""
    if not isinstance(v, (str, int)):
        return None
    s = unicodedata.normalize("NFKC", str(v)).strip()
    return s if PIN_RE.fullmatch(s) else None


def pin_digest(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), bytes.fromhex(salt), PIN_ITER).hex()


def pin_locked(key):
    now = time.time()
    with PIN_LOCK:
        q = PIN_FAILS.get(key)
        while q and q[0] < now - PIN_FAIL_WINDOW:
            q.popleft()
        return bool(q) and len(q) >= PIN_FAIL_MAX


def pin_failed(key):
    with PIN_LOCK:
        PIN_FAILS.setdefault(key, deque()).append(time.time())
        if len(PIN_FAILS) > 5000:
            PIN_FAILS.clear()


def check_pin(key, pin):
    """返回 ok（可以保存）、set（第一次设口令，可以保存）、need（设了口令但没填）、wrong、locked。"""
    with db() as con, con:
        row = con.execute("SELECT salt, hash FROM member_pins WHERE k = ?", (key,)).fetchone()
        if row is None:
            if not pin:
                return "ok"
            salt = secrets.token_hex(16)
            con.execute("INSERT OR IGNORE INTO member_pins(k, salt, hash, ts) VALUES (?, ?, ?, ?)",
                        (key, salt, pin_digest(pin, salt), time.strftime("%Y-%m-%d %H:%M:%S")))
            row = con.execute("SELECT salt, hash FROM member_pins WHERE k = ?", (key,)).fetchone()
            return "set" if hmac.compare_digest(row["hash"], pin_digest(pin, row["salt"])) else "wrong"
    if not pin:
        return "need"
    if pin_locked(key):
        return "locked"
    if hmac.compare_digest(row["hash"], pin_digest(pin, row["salt"])):
        return "ok"
    pin_failed(key)
    return "wrong"


def identity_info():
    """管理页用：每个成员用过的名字、每个名字对应几个成员、哪些成员设了口令。"""
    with db() as con:
        rows = con.execute(f"SELECT DISTINCT name, gid, {MEMBER_KEY} AS k FROM submissions").fetchall()
        pins = {r["k"] for r in con.execute("SELECT k FROM member_pins")}
    names, keys = {}, {}
    for r in rows:
        names.setdefault(r["k"], set()).add(r["name"])
        keys.setdefault(r["name"], set()).add(r["k"])
    return names, keys, pins


def clean_text(value, limit, multiline=False):
    """去掉控制字符（多行时保留换行），合并多余空行，去掉首尾空白；超过 limit 返回 None。"""
    s = unicodedata.normalize("NFC", str(value if value is not None else "")).replace("\r\n", "\n").replace("\r", "\n")
    s = "".join(ch for ch in s if (multiline and ch == "\n") or unicodedata.category(ch)[0] != "C")
    if multiline:
        s = re.sub(r"\n{3,}", "\n\n", s)
    s = s.strip()
    return s if len(s) <= limit else None


def save_feedback(body):
    """存一条意见；返回 (状态码, 回应)。"""
    if not isinstance(body, dict) or not isinstance(body.get("text"), str):
        return 400, {"error": MSG["bad"]}
    text = clean_text(body.get("text"), FB_MAX_LEN, multiline=True)
    if text is None:
        return 400, {"error": MSG["flong"]}
    if len(text) < 2:
        return 400, {"error": MSG["fshort"]}
    name = body.get("name")
    name = (clean_text(name, 64) or "")[:32] if isinstance(name, str) else ""
    kind = body.get("kind")
    kind = kind if isinstance(kind, str) and kind in FB_KINDS else "other"
    lang = engine.language(body.get("lang"))
    try:
        ensure_storage_budget()
    except sqlite3.Error:
        return 503, {"error": MSG["ffull"]}
    with db() as con, con:
        if con.execute("SELECT COUNT(*) FROM feedback").fetchone()[0] >= FB_MAX_ROWS:
            return 503, {"error": MSG["ffull"]}
        con.execute("INSERT INTO feedback(ts, name, kind, text, lang) VALUES (?, ?, ?, ?, ?)",
                    (time.strftime("%Y-%m-%d %H:%M:%S"), name, kind, text, lang))
    return 200, {"ok": True}


def feedback_rows():
    with db() as con:
        rows = con.execute("SELECT * FROM feedback ORDER BY done ASC, id DESC LIMIT 2000").fetchall()
        total = con.execute("SELECT COUNT(*) FROM feedback").fetchone()[0]
        open_n = con.execute("SELECT COUNT(*) FROM feedback WHERE done = 0").fetchone()[0]
    items = [{"id": r["id"], "ts": r["ts"], "name": r["name"], "kind": r["kind"], "kind_zh": FB_KINDS.get(r["kind"], "其他"),
              "text": r["text"], "lang": r["lang"], "done": bool(r["done"])} for r in rows]
    return {"items": items, "total": total, "open": open_n}


def x0_summary(res):
    """存进数据库的自开队属性摘要：伤害系数 S、攻击 / 杀伤合计、狩猎本能倍数。"""
    sim = res.get("sim") or {}
    if not sim.get("x0"):
        return None
    x = sim["x0"]
    return {"has_self": sim.get("self", -1) >= 0, "S": x["S"], "A": x["A"], "L": x["L"], "rally": x["rally"],
            "P": sim.get("P", 1.0), "eff": sim.get("eff")}


def latest_rows():
    with db() as con:
        counts = {r["k"]: r["n"] for r in con.execute(f"SELECT {MEMBER_KEY} AS k, COUNT(*) AS n FROM submissions GROUP BY k")}
        rows = con.execute(f"""SELECT *, {MEMBER_KEY} AS k FROM submissions
                               WHERE id IN (SELECT MAX(id) FROM submissions GROUP BY {MEMBER_KEY})
                               ORDER BY id DESC""").fetchall()
        total = con.execute("SELECT COUNT(*) FROM submissions").fetchone()[0]
    return rows, counts, total


def member_summary(row, counts, ident=None):
    inp, res = json.loads(row["input"]), json.loads(row["result"])
    names, keys, pins = ident or ({}, {}, set())
    return {
        "id": row["id"], "ts": row["ts"], "name": row["name"], "gid": row["gid"], "times": counts.get(row["k"], 1),
        # 身份提醒：同一 ID 用过别的名字、同一名字有别的成员在用、没填 ID（同名的人会合并成一条）、有没有设提交口令
        "other_names": sorted(n for n in names.get(row["k"], ()) if n != row["name"]),
        "same_name": max(0, len(keys.get(row["name"], ())) - 1),
        "has_pin": row["k"] in pins,
        "inventory": inp["inventory"], "total": sum(inp["inventory"].values()), "base": inp["base"],
        "marches": inp["marches"], "self_rally": inp["self_rally"], "top_access": inp["top_access"],
        "heroes": inp["owned"],
        "stats": inp.get("stats"),
        "x0_stats": res.get("x0_stats"),
        "plan": [{"name": x["name"], "role": x["role"], "role_zh": x["role_label"]["zh"], "leaders": x.get("leaders", ""),
                  "heroes": [h["id"] for h in x["heroes"]],
                  "lead": next((h["id"] for h in x["heroes"] if h["lead"]), None),
                  "troops": x["troops"], "total": x["total"], "limit": x["limit"]} for x in res["marches"]],
    }


def hero_stats(members):
    stats = {}
    for mb in members:
        for hid, info in mb["heroes"].items():
            s = stats.setdefault(hid, {"owners": 0, "levels": {}, "leads": 0})
            s["owners"] += 1
            if info.get("s1"):
                lv = str(info["s1"])
                s["levels"][lv] = s["levels"].get(lv, 0) + 1
        for x in mb["plan"]:
            if x["lead"]:
                stats.setdefault(x["lead"], {"owners": 0, "levels": {}, "leads": 0})["leads"] += 1
    return stats


RARITY_ZH = {"none": "没有", "epic": "史诗", "legend": "传说"}
TYPE_ZH = {"inf": "盾", "cav": "骑", "arc": "弓"}
STAT_COLS = (["自开系数盾", "自开系数骑", "自开系数弓", "狩猎本能", "恐怖凝视", "大师攻击%", "套装%"]
             + [f"英雄装备{TYPE_ZH[t]}" for t in engine.TYPES] + [f"专属{TYPE_ZH[t]}" for t in engine.TYPES]
             + [f"领主装备攻击{TYPE_ZH[t]}%" for t in engine.TYPES] + [f"宝石{TYPE_ZH[t]}" for t in engine.TYPES])


def piece_text(g):
    if not g:
        return "—"
    if g["rarity"] == "none":
        return "没有"
    return f"{RARITY_ZH[g['rarity']]}+{g['plus']}" + (f" 精通{g['mastery']}" if g["rarity"] == "legend" else "")


def gear_text(g):
    """英雄装备：两件一样只写一次，不一样写「头盔 …；鞋子 …」。旧记录是一个 dict（两件一样）。"""
    if not g:
        return "—"
    if isinstance(g, dict):
        return piece_text(g)
    a, b = (list(g) + [None, None])[:2]
    return piece_text(a) if a == b else f"头盔 {piece_text(a)}；鞋子 {piece_text(b)}"


def stats_cells(stats, x0s):
    """CSV 里的属性列：成员填的原值，没填的写「—」（计算时按管理员的数值）。"""
    st = stats or {}
    blank = "—"

    def v(x):
        return blank if x is None else (f"{x:g}" if isinstance(x, float) else x)

    S = (x0s or {}).get("S") if (x0s or {}).get("has_self") else None
    cells = [f"{S[t]:.3f}" if S else blank for t in engine.TYPES]
    cells += [v(st.get("hunt")), v(st.get("gaze")), v(st.get("master")), v(st.get("set"))]
    for t in engine.TYPES:
        cells.append(gear_text((st.get("gear") or {}).get(t)))
    cells += [v((st.get("excl") or {}).get(t)) for t in engine.TYPES]
    cells += [v((st.get("lord") or {}).get(t)) for t in engine.TYPES]
    for t in engine.TYPES:
        gems = (st.get("gems") or {}).get(t)
        cells.append(blank if gems is None else " ".join(str(x) for x in gems))
    return cells


CSV_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def csv_cell(v):
    """成员填的文字在 Excel 里可能被当成公式（例如游戏名填 =1+1）：开头是 = + - @ 等的文字前面加 ' 按纯文本处理。"""
    return "'" + v if isinstance(v, str) and v.startswith(CSV_FORMULA) else v


def export_csv():
    rows, counts, _ = latest_rows()
    names = {h["id"]: h["zh"] for h in engine.load_heroes()}
    width = max([json.loads(r["input"])["marches"] for r in rows] + [1])
    buf = io.StringIO()
    writer = csv.writer(buf)

    def put(row):
        writer.writerow([csv_cell(c) for c in row])

    put(["提交时间", "游戏名", "游戏ID", "算过几次", "盾兵", "骑兵", "弓兵", "总兵力", "不带英雄容量", "队数",
                "自己开车", "能进最强车", "拥有英雄（首技能等级）"] + STAT_COLS + [f"X{i}" for i in range(width)])
    for r in rows:
        mb = member_summary(r, counts)
        heroes = "；".join(names.get(h, h) + (f"({v['s1']})" if v.get("s1") else "") for h, v in mb["heroes"].items())
        cells = []
        for x in mb["plan"]:
            hs = "+".join(names.get(h, h) + ("*" if h == x["lead"] else "") for h in x["heroes"]) or "无英雄"
            t = x["troops"]
            cells.append(f"{x['role_zh']}{('（' + x['leaders'] + '）') if x['leaders'] else ''} | {hs} | {t['inf']}/{t['cav']}/{t['arc']}")
        put([mb["ts"], mb["name"], mb["gid"], mb["times"], mb["inventory"]["inf"], mb["inventory"]["cav"],
                    mb["inventory"]["arc"], mb["total"], mb["base"], mb["marches"], "是" if mb["self_rally"] else "否",
                    "是" if mb["top_access"] else "否", heroes] + stats_cells(mb["stats"], mb["x0_stats"]) + cells)
    return ("﻿" + buf.getvalue()).encode("utf-8")  # 带 BOM，Excel 直接打开不乱码


# ------------------------------------------------------------------ 限流
class RateLimiter:
    def __init__(self, limit, window, max_keys=5000):
        self.limit, self.window, self.hits, self.lock = limit, window, {}, threading.Lock()
        self.max_keys = max_keys

    def allow(self, key):
        now = time.time()
        with self.lock:
            if key not in self.hits and len(self.hits) >= self.max_keys:
                self.hits = {k: v for k, v in self.hits.items() if v and v[-1] >= now - self.window}
                if len(self.hits) >= self.max_keys:
                    return False
            q = self.hits.setdefault(key, deque())
            while q and q[0] < now - self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


RATE = RateLimiter(RATE_MAX, RATE_WINDOW)
WRATE = RateLimiter(WHATIF_MAX, RATE_WINDOW)
FRATE = RateLimiter(6, RATE_WINDOW)      # 意见：每个来源 10 分钟内最多 6 条
GLOBAL_RATE = RateLimiter(180, 60, max_keys=1)  # 公网动态请求总预算，分布式来源也共用


# ------------------------------------------------------------------ 请求处理
class Handler(BaseHTTPRequestHandler):
    server_version = "BearCalc/1.0"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 不记 IP
        sys.stderr.write(f"{time.strftime('%m-%d %H:%M:%S')} {fmt % args}\n")

    # ---- 工具
    def send(self, code, body, ctype, extra=None):
        self._responded = True
        self.close_connection = True  # 错误请求中未读完的正文不能被当作下一条请求
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, code, obj):
        self.send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8",
                  {"Cache-Control": "no-store"})

    def send_static(self, rel):
        path = os.path.realpath(os.path.join(STATIC, rel))
        ctype = MIME.get(os.path.splitext(path)[1].lower())
        if not path.startswith(STATIC + os.sep) or not ctype or not os.path.isfile(path):
            return self.send_json(404, {"error": engine.m("找不到这个页面", "Not found")})
        with open(path, "rb") as f:
            body = f.read()
        cache = "max-age=86400" if ctype == "image/png" else "no-cache"
        self.send(200, body, ctype, {"Cache-Control": cache})

    def client_key(self):
        return security.client_ip(self.headers, self.client_address[0], self.is_public())

    def is_public(self):
        return security.from_gateway(self.headers, GATEWAY_TOKEN)

    def is_admin(self):
        if self.is_public():
            return False
        tok = self.headers.get("X-Admin-Token", "")
        ok = bool(tok) and hmac.compare_digest(tok.encode("utf-8"), ADMIN_TOKEN.encode("utf-8"))
        if not ok:
            time.sleep(0.5)
        return ok

    def read_json(self):
        # 只收 JSON：别的网站用普通表单跨站提交（text/plain 等）会被挡住
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            self.send_json(415, {"error": MSG["json"]})
            return None
        lengths = self.headers.get_all("Content-Length", [])
        try:
            if self.headers.get("Transfer-Encoding") is not None or len(lengths) != 1 or not re.fullmatch(r"[0-9]+", lengths[0]):
                raise ValueError("Ambiguous request framing")
            n = int(lengths[0])
        except ValueError:
            n = -1
        if n <= 0 or n > MAX_BODY:
            self.send_json(413 if n > MAX_BODY else 400, {"error": MSG["big" if n > MAX_BODY else "bad"]})
            return None
        try:
            raw = self.rfile.read(n)
            body = security.strict_json(raw) if len(raw) == n else None
        except (ValueError, TimeoutError, OSError):
            body = None
        if not isinstance(body, dict):  # null、数组、数字等都不是合法请求，回 400（以前 null 会直接断开不回应）
            self.send_json(400, {"error": MSG["bad"]})
            return None
        return body

    def guard(self, fn):
        """任何没料到的异常都回 500 JSON，不让连接直接断开。"""
        self._responded = False
        try:
            if not security.allowed_host(self.headers.get("Host", ""), self.server.server_port):
                return self.send_json(421, {"error": MSG["bad"]})
            public = self.is_public()
            path = urlparse(self.path).path
            if public and path not in (PUBLIC_GET_PATHS if self.command == "GET" else security.PUBLIC_POST_PATHS):
                return self.send_json(404, {"error": MSG["bad"]})
            if self.command == "POST":
                if not security.allowed_origin(self.headers, public):
                    return self.send_json(403, {"error": MSG["json"]})
                if public and not GLOBAL_RATE.allow("public"):
                    return self.send_json(429, {"error": MSG["rate"]})
            fn()
        except (BrokenPipeError, ConnectionResetError):
            raise
        except Exception:
            traceback.print_exc()
            if not self._responded:
                try:
                    self.send_json(500, {"error": MSG["fail"]})
                except OSError:
                    pass

    # ---- 路由
    def do_GET(self):
        self.guard(self.route_get)

    def do_POST(self):
        self.guard(self.route_post)

    def route_get(self):
        url = urlparse(self.path)
        p = url.path
        if p in ("/", "/index.html"):
            return self.send_static("index.html")
        if p in ("/admin", "/admin/"):
            return self.send_static("admin.html")
        if p.startswith("/static/"):
            rel = unquote(p[len("/static/"):])
            if "\x00" in rel or any(part.startswith(".") for part in rel.split("/")):
                return self.send_json(404, {"error": engine.m("找不到这个页面", "Not found")})
            return self.send_static(rel)
        if p == "/api/meta":
            return self.send_json(200, meta())
        if p.startswith("/api/admin/"):
            if not self.is_admin():
                return self.send_json(401, {"error": engine.m("口令不对", "Wrong token")})
            if p == "/api/admin/summary":
                rows, counts, total = latest_rows()
                ident = identity_info()
                members = [member_summary(r, counts, ident) for r in rows]
                return self.send_json(200, {"members": members, "submissions": total, "hero_stats": hero_stats(members)})
            if p == "/api/admin/submission":
                try:
                    sid = int(parse_qs(url.query).get("id", ["0"])[0])
                except ValueError:
                    sid = 0
                with db() as con:
                    r = con.execute("SELECT * FROM submissions WHERE id = ?", (sid,)).fetchone()
                if not r:
                    return self.send_json(404, {"error": engine.m("没有这条记录", "Not found")})
                return self.send_json(200, {"id": r["id"], "ts": r["ts"], "input": json.loads(r["input"]),
                                            "result": json.loads(r["result"])})
            if p == "/api/admin/feedback":
                return self.send_json(200, feedback_rows())
            if p == "/api/admin/export.csv":
                return self.send(200, export_csv(), "text/csv; charset=utf-8",
                                 {"Cache-Control": "no-store",
                                  "Content-Disposition": f'attachment; filename="bear_members_{time.strftime("%Y%m%d")}.csv"'})
        return self.send_json(404, {"error": engine.m("找不到这个页面", "Not found")})

    def route_post(self):
        p = urlparse(self.path).path
        if p == "/api/plan":
            return self.plan()
        if p == "/api/whatif":
            return self.plan(whatif=True)
        if p == "/api/feedback":
            body = self.read_json()
            if body is None:
                return
            if not FRATE.allow(self.client_key()):
                return self.send_json(429, {"error": MSG["frate"]})
            try:
                code, out = save_feedback(body)
            except sqlite3.Error:
                traceback.print_exc()
                return self.send_json(500, {"error": MSG["fail"]})
            return self.send_json(code, out)
        if p == "/api/admin/feedback":
            if not self.is_admin():
                return self.send_json(401, {"error": engine.m("口令不对", "Wrong token")})
            body = self.read_json()
            if body is None:
                return
            try:
                fid = int(body.get("id", 0))
            except (TypeError, ValueError, AttributeError):
                fid = 0
            action = body.get("action") if isinstance(body, dict) else None
            with db() as con, con:
                if action == "delete":
                    n = con.execute("DELETE FROM feedback WHERE id = ?", (fid,)).rowcount
                elif action in ("done", "open"):
                    n = con.execute("UPDATE feedback SET done = ? WHERE id = ?", (1 if action == "done" else 0, fid)).rowcount
                else:
                    return self.send_json(400, {"error": MSG["bad"]})
            return self.send_json(200, {"changed": n})
        if p == "/api/admin/pin":  # 管理员重置某人的提交口令（按这条提交的游戏名 / ID）
            if not self.is_admin():
                return self.send_json(401, {"error": engine.m("口令不对", "Wrong token")})
            body = self.read_json()
            if body is None:
                return
            try:
                sid = int(body.get("id", 0))
            except (TypeError, ValueError):
                sid = 0
            with db() as con, con:
                r = con.execute(f"SELECT {MEMBER_KEY} AS k FROM submissions WHERE id = ?", (sid,)).fetchone()
                n = con.execute("DELETE FROM member_pins WHERE k = ?", (r["k"],)).rowcount if r else 0
            return self.send_json(200, {"changed": n})
        if p == "/api/admin/delete":
            if not self.is_admin():
                return self.send_json(401, {"error": engine.m("口令不对", "Wrong token")})
            body = self.read_json()
            if body is None:
                return
            try:
                sid = int(body.get("id", 0))
            except (TypeError, ValueError, AttributeError):
                sid = 0
            with db() as con, con:
                if body.get("whole_member"):
                    r = con.execute(f"SELECT {MEMBER_KEY} AS k FROM submissions WHERE id = ?", (sid,)).fetchone()
                    ids = [x["id"] for x in con.execute(f"SELECT id FROM submissions WHERE {MEMBER_KEY} = ?", (r["k"],))] if r else []
                else:
                    ids = [sid]
                n = 0
                for i in ids:
                    con.execute("DELETE FROM marches WHERE submission_id = ?", (i,))
                    n += con.execute("DELETE FROM submissions WHERE id = ?", (i,)).rowcount
            return self.send_json(200, {"deleted": n})
        return self.send_json(404, {"error": engine.m("找不到这个页面", "Not found")})

    def plan(self, whatif=False):
        """/api/plan：算方案并存数据库。/api/whatif：拖动轴松手后的快速重算，不存。"""
        raw = self.read_json()
        if raw is None:
            return
        # 提交口令只用来决定存不存，不进计算、不进数据库、不进日志
        player = raw.get("player")
        pin = player.pop("pin", None) if isinstance(player, dict) else None
        if whatif or pin in (None, ""):
            pin = None
        else:
            pin = norm_pin(pin)
            if pin is None:
                return self.send_json(400, {"error": MSG["pin_bad"]})
        if not (WRATE if whatif else RATE).allow(self.client_key()):
            return self.send_json(429, {"error": MSG["wrate" if whatif else "rate"]})
        if not SLOTS.acquire(blocking=False):
            return self.send_json(503, {"error": MSG["busy"]})
        slots, task = SLOTS, None
        try:
            task = POOL.submit(engine.compute_safe, raw, whatif)
            task.add_done_callback(lambda _: slots.release())
            out = task.result(timeout=COMPUTE_TIMEOUT)
        except concurrent.futures.TimeoutError:
            return self.send_json(504, {"error": MSG["slow"]})
        except Exception:
            traceback.print_exc()
            return self.send_json(500, {"error": MSG["fail"]})
        finally:
            if task is None:
                slots.release()
        if not out["ok"]:
            return self.send_json(400, {"error": out["error"]})
        if whatif:
            return self.send_json(200, {"result": out["result"]})
        inp = out["input"]
        resp = {"result": out["result"], "saved": False}
        try:
            ensure_storage_budget()
            status = check_pin(member_key(inp["name"], inp["gid"]), pin)
            if status in ("ok", "set"):
                save_submission(inp, out["result"])
                resp["saved"] = True
                resp["pin_set"] = status == "set"
            else:
                resp["save_msg"] = MSG["pin_" + status]
        except sqlite3.Error:
            traceback.print_exc()  # 存不进去也照样把结果给成员
            resp["save_msg"] = MSG["save_fail"]
        return self.send_json(200, resp)


def meta():
    a = engine.load_alliance()
    tb = engine.load_tables()
    heroes = []
    for h in engine.load_heroes():
        heroes.append({"id": h["id"], "zh": h["zh"], "en": h["en"], "type": h["type"], "rarity": h["rarity"],
                       "x0": h.get("x0", 99), "s1": {"zh": h["s1"]["zh"], "en": h["s1"]["en"], "offensive": h["s1"]["offensive"]},
                       "can_lead": h["s1"]["offensive"] is True and h["rarity"] != "R",
                       "excl": bool(h.get("exclusive"))})
    stats = {
        "gear_max_plus": tb["hero_gear"]["max_plus"], "gear_max_mastery": tb["hero_gear"]["max_mastery"],
        "excl_max": tb["exclusive"]["max_plus"], "gem_levels": len(tb["gems"]["lethality"]) - 1,
        "gems_per_type": tb["gems"]["per_type"], "hunt_pct": tb["hunt"]["pct"], "gaze_pct": tb["gaze"]["pct"],
        "lord_examples": tb["lord_gear"]["piece_examples"], "set_examples": tb["lord_gear"]["set_examples"],
        "lord_max": tb["lord_gear"]["max_total"], "set_max": tb["lord_gear"]["max_set"], "master_max": tb["master"]["max"],
    }
    return {
        "alliance": a.get("alliance", ""), "server": a.get("server", ""),
        "version": VERSION,  # 启动文件用它判断端口上跑的是不是旧版本
        "languages": list(engine.SUPPORTED_LANGUAGES),
        "join_cap": a["join_cap"], "join_min": a.get("join_min", 0), "max_marches": a.get("max_marches", 8),
        "default_hero_capacity": a.get("default_hero_capacity", 13470),
        "notice": {"zh": a.get("notice_zh", ""), "en": a.get("notice_en", "")},
        "self": {"zh": a["self"]["zh"], "en": a["self"]["en"]},
        "tiers": [{"id": t["id"], "zh": t["zh"], "en": t["en"], "leaders": t.get("leaders", ""),
                   "optional": bool(t.get("optional"))} for t in a["tiers"]],
        "heroes": heroes,
        "stats": stats,
    }


def load_token():
    os.makedirs(DATA, exist_ok=True)
    if os.path.exists(TOKEN_PATH):
        with open(TOKEN_PATH, encoding="utf-8") as f:
            tok = f.read().strip()
        if len(tok) >= 16:
            return tok
    tok = secrets.token_urlsafe(18)
    fd = os.open(TOKEN_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(tok + "\n")
    return tok


def already_running(host, port):
    """端口被占用时，看看是不是计算器自己已经开着（重复双击启动文件）。
    返回正在运行的版本号；旧版本没有 version 字段，算 1；不是计算器返回 None。"""
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/api/meta", timeout=3) as r:
            m = json.loads(r.read().decode("utf-8"))
            return int(m.get("version", 1)) if r.status == 200 and "heroes" in m else None
    except Exception:
        return None


def main():
    global POOL, SLOTS, ADMIN_TOKEN, GATEWAY_TOKEN, DATA, DB_PATH, TOKEN_PATH
    os.umask(0o077)
    ap = argparse.ArgumentParser(description="AvengersBearHuntPlanner（本地服务器）")
    ap.add_argument("--host", default="127.0.0.1", help="默认只允许本机访问；0.0.0.0 = 局域网也能访问")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--workers", type=int, default=max(1, min(2, (os.cpu_count() or 2) - 1)), help="同时计算的进程数")
    ap.add_argument("--data", default=DATA, help="数据文件夹（默认 calculator/data）；测试时可指到别处")
    ap.add_argument("--open", action="store_true", help="启动后用浏览器打开成员页面")
    args = ap.parse_args()
    DATA = os.path.abspath(args.data)
    DB_PATH, TOKEN_PATH = os.path.join(DATA, "bear.db"), os.path.join(DATA, "admin_token.txt")
    shown = "127.0.0.1" if args.host in ("0.0.0.0", "::") else args.host
    url = f"http://{shown}:{args.port}/"

    try:
        httpd = security.BoundedHTTPServer((args.host, args.port), Handler)
    except OSError as e:
        if e.errno != errno.EADDRINUSE:
            raise
        running = already_running(shown, args.port)
        if running == VERSION:
            print(f"计算器已经在运行了：{url}")
            print("（管理页面的链接在第一次启动的那个终端窗口里。）")
            if args.open:
                webbrowser.open(url)
            return
        if running is not None:
            print(f"旧版本的计算器还在运行（端口 {args.port}），新版本没法启动。")
            print("请先关掉旧的那个终端窗口（或在那个窗口按 Ctrl+C），再双击「启动计算器.command」。")
            sys.exit(1)
        print(f"端口 {args.port} 被别的程序占用了。换一个端口：python3 server.py --port 9000")
        sys.exit(1)
    httpd.daemon_threads = True

    init_db()
    ADMIN_TOKEN = load_token()
    GATEWAY_TOKEN = security.gateway_key(DATA)
    POOL = concurrent.futures.ProcessPoolExecutor(max_workers=args.workers, mp_context=multiprocessing.get_context("spawn"),
                                                  initializer=engine.watch_parent, initargs=(os.getpid(),))
    SLOTS = threading.BoundedSemaphore(args.workers * 2)
    print("AvengersBearHuntPlanner 已启动")
    print(f"  成员页面：{url}")
    print(f"  管理页面：{url}admin#token={ADMIN_TOKEN}   ← 只给你自己用，别发给别人")
    if args.host in ("0.0.0.0", "::"):
        print("  局域网访问：把 127.0.0.1 换成这台 Mac 的局域网 IP（系统设置 → Wi-Fi → 详细信息）")
    print(f"  数据文件：{DB_PATH}")
    print("按 Ctrl+C 停止（关掉这个窗口也会停止）。", flush=True)
    if args.open:
        threading.Timer(0.8, webbrowser.open, args=(url,)).start()
    def stop(signum, frame):  # 关掉终端窗口（SIGHUP）、kill（SIGTERM）也像 Ctrl+C 一样正常收尾
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        httpd.server_close()
        POOL.shutdown(wait=False, cancel_futures=True)


if __name__ == "__main__":
    main()
