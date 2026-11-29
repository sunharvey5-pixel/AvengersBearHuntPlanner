"""Run the calculator in a dedicated VM and a container with all capabilities removed."""
import argparse
import datetime
import hashlib
import json
import os
import re
import signal
import sqlite3
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import webbrowser

import security

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
STORE = DATA / "store"
PROFILE = "bear-trial"
CONTAINER = "bear-calculator"
LABEL = "com.bearcalc.managed=1"
ORIGIN = "http://127.0.0.1:8787"
FORWARD_STATE = DATA / "runtime_forward.json"


def tool(name):
    path = shutil.which(name) or str(Path("/opt/homebrew/bin", name))
    if not Path(path).exists():
        raise RuntimeError(f"Missing {name}; install it before continuing.")
    return path


def docker(*args, **kwargs):
    config = DATA / "docker-client"
    config.mkdir(mode=0o700, exist_ok=True)
    config.chmod(0o700)
    cfg = config / "config.json"
    if not cfg.exists():
        cfg.write_text('{"auths":{}}\n')
    cfg.chmod(0o600)
    socket = Path.home() / ".colima" / PROFILE / "docker.sock"
    return subprocess.run([tool("docker"), "--config", str(config), "--host", "unix://" + str(socket), *args], **kwargs)


def ensure_vm():
    cfg = Path.home() / ".colima" / PROFILE / "colima.yaml"
    mounts = re.findall(r"^\s+- location: (.+)$", cfg.read_text(), flags=re.M) if cfg.exists() else []
    ready = docker("info", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10).returncode == 0
    if ready:
        if mounts == [str(STORE)]:
            return
        subprocess.run([tool("colima"), "stop", PROFILE], check=True)
    print("Starting the isolated virtual machine…", flush=True)
    subprocess.run([tool("colima"), "start", PROFILE, "--activate=false", "--template=false", "--ssh-config=false",
                    "--ssh-agent=false", "--cpu", "2", "--memory", "2", "--disk", "12",
                    "--mount", str(STORE) + ":w", "--vm-type", "vz", "--mount-type", "virtiofs"], check=True)


def source_files():
    files = [HERE.parent / "kingshot_bear_allocator.py", HERE.parent / "bear_config.json"]
    files += [HERE / name for name in ("server.py", "security.py", "engine.py", "number_input.py", "alliance.json", "heroes.json", "stats.json")]
    files += sorted(p for p in (HERE / "static").rglob("*") if p.is_file() and not p.is_symlink()
                    and p.resolve().is_relative_to(HERE / "static") and p.suffix in (".html", ".js", ".css", ".png", ".svg"))
    return files


def build_image():
    files = source_files()
    digest = hashlib.sha256(b"bear-isolated-v2\0")
    for path in files:
        digest.update(str(path.relative_to(HERE.parent)).encode() + b"\0" + path.read_bytes())
    base_file = DATA / "runtime_base_image.txt"
    if not base_file.exists():
        docker("pull", "python:3.14-slim", check=True)
        result = docker("image", "inspect", "python:3.14-slim", "--format", "{{index .RepoDigests 0}}", capture_output=True, text=True, check=True)
        base_file.write_text(result.stdout.strip() + "\n")
        base_file.chmod(0o600)
    base = base_file.read_text().strip()
    if not base.startswith("python@sha256:") or len(base.split(":")[-1]) != 64:
        raise RuntimeError("Invalid isolated-runtime base-image record.")
    digest.update(b"\0base\0" + base.encode())
    tag = "bear-calculator:" + digest.hexdigest()[:20]
    if docker("image", "inspect", tag, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
        return tag
    with tempfile.TemporaryDirectory(prefix="bear-image-") as folder:
        context = Path(folder)
        for path in files:
            target = context / path.relative_to(HERE.parent)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            target.chmod(0o644)
        (context / "Dockerfile").write_text(f"FROM {base}\nENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1\nCOPY . /app\nRUN chmod -R a+rX /app\nWORKDIR /app/calculator\nCMD [\"python3\",\"server.py\",\"--host\",\"0.0.0.0\",\"--port\",\"8787\",\"--workers\",\"2\",\"--data\",\"/data\"]\n")
        # Build context contains an explicit source allowlist, no member data or keys.
        print("Building the isolated calculator image…", flush=True)
        docker("build", "--network=none", "--tag", tag, str(context), check=True)
    return tag


def inspect():
    result = docker("container", "inspect", CONTAINER, capture_output=True, text=True)
    if result.returncode:
        return None
    item = json.loads(result.stdout)[0]
    if item.get("Config", {}).get("Labels", {}).get("com.bearcalc.managed") != "1":
        raise RuntimeError("A container with this name is not managed by this project; it was left untouched.")
    return item


def forward_process():
    try:
        state = json.loads(FORWARD_STATE.read_text())
        pid = int(state["pid"])
        command = subprocess.check_output(["ps", "-p", str(pid), "-o", "args="], text=True, stderr=subprocess.DEVNULL)
        if pid > 1 and "/usr/bin/ssh" in command and "127.0.0.1:8787:" in command and "colima-bear-trial" in command:
            return pid
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
        pass
    return None


def stop_forward():
    pid = forward_process()
    if pid:
        os.kill(pid, signal.SIGTERM)
        for _ in range(40):
            if forward_process() is None:
                break
            time.sleep(.1)
        else:
            raise RuntimeError("The local forward is still stopping; try again shortly.")
    FORWARD_STATE.unlink(missing_ok=True)


def ensure_forward():
    if forward_process():
        try:
            with urllib.request.urlopen(ORIGIN + "/api/meta", timeout=2) as response:
                if json.load(response).get("version") == 7:
                    return
        except (OSError, ValueError):
            pass
        stop_forward()
    item = inspect()
    address = item["NetworkSettings"]["Networks"]["bear-private"]["IPAddress"]
    if not re.fullmatch(r"[0-9.]+", address):
        raise RuntimeError("Invalid isolated-container address.")
    cfg = Path.home() / ".colima" / "_lima" / "colima-bear-trial" / "ssh.config"
    aliases = re.findall(r"^Host (\S+)$", cfg.read_text(), flags=re.M)
    if len(aliases) != 1:
        raise RuntimeError("Invalid SSH configuration for the isolated VM.")
    with (DATA / "runtime_forward.log").open("w") as log:
        process = subprocess.Popen(["/usr/bin/ssh", "-F", str(cfg), "-o", "ControlMaster=no", "-o", "ControlPath=none",
                                    "-o", "ControlPersist=no", "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes",
                                    "-o", "ServerAliveInterval=15", "-o", "ServerAliveCountMax=3", "-N", "-L",
                                    f"127.0.0.1:8787:{address}:8787", aliases[0]], stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=log, start_new_session=True)
    FORWARD_STATE.write_text(json.dumps({"pid": process.pid}) + "\n")
    FORWARD_STATE.chmod(0o600)


def ensure():
    os.umask(0o077)
    security.private_data(DATA)
    security.private_data(STORE)
    security.gateway_key(STORE)
    ensure_vm()
    network = docker("network", "inspect", "bear-private", capture_output=True, text=True)
    if network.returncode == 0:
        settings = json.loads(network.stdout)[0]
        if not settings.get("Internal") or settings.get("Labels", {}).get("com.bearcalc.managed") != "1":
            raise RuntimeError("The isolated network configuration failed validation; public access remains closed.")
    image = build_image()
    current = inspect()
    host = current["HostConfig"] if current else {}
    mounts = current["Mounts"] if current else []
    expected_mount = (len(mounts) == 1 and mounts[0].get("Type") == "bind"
                      and mounts[0].get("Source") == str(STORE) and mounts[0].get("Destination") == "/data"
                      and mounts[0].get("RW") is True)
    secure = (host.get("ReadonlyRootfs") and host.get("CapDrop") == ["ALL"]
              and host.get("SecurityOpt") == ["no-new-privileges:true"] and not host.get("Privileged")
              and host.get("Memory") == 512 * 1024 * 1024 and host.get("NanoCpus") == 2_000_000_000
              and host.get("PidsLimit") == 128 and host.get("NetworkMode") == "bear-private"
              and not host.get("PortBindings") and expected_mount)
    if current and (current["Config"]["Image"] != image or current["Config"]["User"] != "0:0" or not secure):
        stop_forward()
        docker("stop", "--time", "10", CONTAINER, check=True, stdout=subprocess.DEVNULL)
        docker("rm", CONTAINER, check=True, stdout=subprocess.DEVNULL)
        current = None
    if current and current["State"]["Running"]:
        ensure_forward()
        return
    if docker("network", "inspect", "bear-private", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        docker("network", "create", "--internal", "--label", LABEL, "bear-private", check=True, stdout=subprocess.DEVNULL)
    if current:
        docker("start", CONTAINER, check=True, stdout=subprocess.DEVNULL)
    else:
        docker("run", "--detach", "--name", CONTAINER, "--label", LABEL,
               "--network", "bear-private",
               "--user", "0:0", "--read-only", "--cap-drop=ALL",
               "--security-opt=no-new-privileges:true", "--cpus=2", "--memory=512m", "--memory-swap=512m",
               "--pids-limit=128", "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m,mode=1777",
               "--ulimit", "nofile=256:256", "--ulimit", "core=0:0",
               "--mount", f"type=bind,source={STORE},target=/data",
               "--log-driver=json-file", "--log-opt=max-size=5m", "--log-opt=max-file=2",
               image, check=True, stdout=subprocess.DEVNULL)
    ensure_forward()
    for _ in range(60):
        try:
            with urllib.request.urlopen(ORIGIN + "/api/meta", timeout=2) as response:
                if json.load(response).get("version") == 7:
                    return
        except (OSError, ValueError):
            pass
        time.sleep(.2)
    raise RuntimeError("The isolated calculator did not start; public access remains closed.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("start", "status", "stop", "admin", "backup", "update"))
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    if args.action in ("start", "admin", "update"):
        if args.action == "update":
            ensure_vm()
            docker("pull", "python:3.14-slim", check=True)
            result = docker("image", "inspect", "python:3.14-slim", "--format", "{{index .RepoDigests 0}}", capture_output=True, text=True, check=True)
            (DATA / "runtime_base_image.txt").write_text(result.stdout.strip() + "\n")
            (DATA / "runtime_base_image.txt").chmod(0o600)
        ensure()
        if args.action == "admin":
            url = ORIGIN + "/admin#token=" + (STORE / "admin_token.txt").read_text().strip()
            print("Private local administrator URL: " + url)
            if args.open:
                webbrowser.open(url)
            return
        print("Isolated calculator running at: " + ORIGIN + "/")
        print("The container can access only application files and its dedicated data directory. Use the existing local administrator URL.")
        if args.open:
            webbrowser.open(ORIGIN + "/")
    elif args.action == "stop":
        stop_forward()
        if inspect():
            docker("stop", "--time", "10", CONTAINER, check=True, stdout=subprocess.DEVNULL)
        print("The isolated calculator has stopped. Data is retained.")
    elif args.action == "backup":
        ensure_vm()
        item = inspect()
        was_running = bool(item and item["State"]["Running"])
        if was_running:
            stop_forward()
            docker("stop", "--time", "10", CONTAINER, check=True, stdout=subprocess.DEVNULL)
        try:
            target = HERE.parent / "backups" / ("data_backup_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
            target.mkdir(mode=0o700, parents=True)
            source = sqlite3.connect(STORE / "bear.db")
            destination = sqlite3.connect(target / "bear.db")
            try:
                source.backup(destination)
            finally:
                source.close()
                destination.close()
            (target / "bear.db").chmod(0o600)
            for name in ("admin_token.txt", "gateway.key"):
                shutil.copyfile(STORE / name, target / name)
                (target / name).chmod(0o600)
            print("Data and administrator credentials backed up to: " + str(target))
        finally:
            if was_running:
                ensure()
    else:
        item = inspect()
        print("Isolated calculator: " + ("running" if item and item["State"]["Running"] else "stopped"))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
