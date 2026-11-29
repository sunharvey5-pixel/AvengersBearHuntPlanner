"""Manage a disposable Cloudflare Quick Tunnel without changing calculator data."""
import argparse
import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

import isolated_runtime
import public_gateway
import security

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
STATE = DATA / "public_trial.json"
LINK = HERE.parent / "公网试用地址.txt"
ORIGIN = "http://127.0.0.1:8787"
PUBLIC_ORIGIN = "http://127.0.0.1:8788"
GATEWAY_STATE = DATA / "gateway_process.json"
URL_PATTERN = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def private_log(path):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    return os.fdopen(fd, "w")


def read_state():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def write_state(state):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n")
    tmp.chmod(0o600)
    tmp.replace(STATE)


def running(state):
    try:
        pid = int(state["pid"])
        if pid <= 1:
            return False
        command = subprocess.check_output(["ps", "-p", str(pid), "-o", "args="], text=True, stderr=subprocess.DEVNULL)
        target = state.get("target", ORIGIN)
        return target in (ORIGIN, PUBLIC_ORIGIN) and "cloudflared" in command and "tunnel" in command and target in command
    except (KeyError, ValueError, subprocess.CalledProcessError):
        return False


def ensure_calculator():
    isolated_runtime.ensure()


def gateway_process():
    try:
        state = json.loads(GATEWAY_STATE.read_text())
        pid = int(state["pid"])
        command = subprocess.check_output(["ps", "-p", str(pid), "-o", "args="], text=True, stderr=subprocess.DEVNULL)
        config = Path(state.get("config_path", str(DATA / "PublicCaddyfile")))
        if (pid > 1 and "caddy" in command and str(config) in shlex.split(command)
                and config.resolve() == (DATA / "PublicCaddyfile").resolve()):
            return pid
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
        pass
    return None


def stop_gateway():
    pid = gateway_process()
    if pid:
        os.kill(pid, signal.SIGTERM)
        for _ in range(40):
            if gateway_process() is None:
                break
            time.sleep(.1)
        else:
            raise RuntimeError("公网网关仍在退出，请稍后再试。")
    GATEWAY_STATE.unlink(missing_ok=True)


def ensure_gateway():
    caddy = isolated_runtime.tool("caddy")
    cfg = DATA / "PublicCaddyfile"
    rendered = public_gateway.config("127.0.0.1:8787", security.gateway_key(isolated_runtime.STORE), HERE / "static")
    if gateway_process() and cfg.exists() and cfg.read_text() == rendered:
        return
    stop_gateway()
    cfg.write_text(rendered)
    cfg.chmod(0o600)
    subprocess.run([caddy, "validate", "--config", str(cfg), "--adapter", "caddyfile"],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with private_log(DATA / "public_gateway.log") as log:
        process = subprocess.Popen([caddy, "run", "--config", str(cfg), "--adapter", "caddyfile"],
                                   stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    GATEWAY_STATE.write_text(json.dumps({"pid": process.pid, "config_path": str(cfg)}) + "\n")
    GATEWAY_STATE.chmod(0o600)
    for _ in range(40):
        try:
            with urllib.request.urlopen(PUBLIC_ORIGIN + "/api/meta", timeout=2) as response:
                if json.load(response).get("version") == 7:
                    return
        except (OSError, ValueError):
            pass
        if process.poll() is not None:
            break
        time.sleep(.2)
    stop_gateway()
    raise RuntimeError("安全网关未启动，公网隧道保持关闭。")


def show(state):
    print("\n公网试用已开启：", flush=True)
    print(state.get("url") or "正在连接，请稍后双击「查看公网试用.command」。", flush=True)
    print("\n只把上面的成员链接发给联盟。成员可在页面底部提交「意见和建议」。")
    print("计算器和隧道在后台运行，可以关闭这个终端窗口。")
    print("电脑需保持开机联网；合盖、主动休眠或重启会中断试用。")
    print("双击「关闭公网试用.command」停止对外访问，成员数据继续保留。")
    print("重新开启后网址会变化，请重新分享。\n")


def stop(state):
    if running(state):
        os.kill(int(state["pid"]), signal.SIGTERM)
        for _ in range(40):
            if not running(state):
                break
            time.sleep(.1)
        if running(state):
            raise RuntimeError("隧道仍在退出，请稍后再双击关闭。")
    STATE.unlink(missing_ok=True)
    stop_gateway()
    LINK.write_text("公网试用已关闭。双击「开启公网试用.command」可生成新的试用网址。\n")
    print("公网试用已关闭，本机计算器和成员数据保留。")


def start(state):
    ensure_calculator()
    ensure_gateway()
    if running(state) and state.get("target") != PUBLIC_ORIGIN:
        stop(state)
        ensure_gateway()
        state = {}
    if running(state):
        show(state)
        return
    cloudflared = shutil.which("cloudflared")
    if not cloudflared:
        fallback = Path("/opt/homebrew/bin/cloudflared")
        cloudflared = str(fallback) if fallback.is_file() else None
    if not cloudflared:
        raise RuntimeError("请先按 Cloudflare 官方说明安装 cloudflared：brew install cloudflared")
    log_path = DATA / "public_trial_tunnel.log"
    with private_log(log_path) as log:
        process = subprocess.Popen([cloudflared, "tunnel", "--no-autoupdate", "--protocol", "http2", "--url", PUBLIC_ORIGIN],
                                   cwd=HERE, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    state = {"pid": process.pid, "url": None, "target": PUBLIC_ORIGIN, "started_at": datetime.datetime.now().astimezone().isoformat()}
    write_state(state)
    print("正在连接 Cloudflare，通常需要几十秒……", flush=True)
    for _ in range(90):
        log = log_path.read_text(errors="replace")
        match = URL_PATTERN.search(log)
        if match:
            state["url"] = match.group()
        if match and "Registered tunnel connection" in log:
            write_state(state)
            LINK.write_text(state["url"] + "\n\n发这个成员链接给联盟即可。意见入口在页面底部。\n"
                            "电脑需要保持开机联网；关闭、重启隧道后旧链接失效。\n"
                            "双击「查看公网试用.command」查看状态；双击「关闭公网试用.command」停止。\n")
            if sys.platform == "darwin" and Path("/usr/bin/caffeinate").exists():
                subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(process.pid)], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            show(state)
            return
        if process.poll() is not None:
            break
        time.sleep(.5)
    if running(state):
        process.terminate()
    STATE.unlink(missing_ok=True)
    LINK.write_text("公网隧道未连接成功，请重新双击「开启公网试用.command」。\n")
    raise RuntimeError("隧道连接未成功；本机计算器不受影响。连接日志在 calculator/data/public_trial_tunnel.log。")


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="开启 / 查看 / 关闭联盟公网试用")
    parser.add_argument("action", choices=("start", "status", "stop"))
    args = parser.parse_args()
    security.private_data(DATA)
    with (DATA / "public_trial.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = read_state()
        if args.action == "start":
            start(state)
        elif args.action == "stop":
            stop(state)
        elif running(state):
            show(state)
        else:
            print("当前没有运行中的公网隧道，双击「开启公网试用.command」即可开启。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        print("\n" + str(error), file=sys.stderr)
        sys.exit(1)
