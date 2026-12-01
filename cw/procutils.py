"""Listagem de processos e portas TCP em LISTENING (puro, sem estado do app)."""
import os
import re
import json
import logging
import subprocess
from cw.nowindow import NOWIN

log = logging.getLogger("claudeweb.ports")

DEV_PROCESS_NAMES = (
    "python", "python3", "python.exe",
    "node", "node.exe",
    "nodejs",
)


def _windows_process_list():
    """Lista processos do Windows com PID, nome e linha de comando via PowerShell."""
    try:
        ps_cmd = (
            "Get-CimInstance Win32_Process | "
            "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"
        )
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            text=True, errors="ignore", stderr=subprocess.DEVNULL, timeout=20,
            **NOWIN)
        data = json.loads(out)
        if isinstance(data, dict):
            data = [data]
        result = []
        for item in data:
            pid = item.get("ProcessId")
            if pid is None:
                continue
            result.append({
                "pid": int(pid),
                "name": item.get("Name") or "?",
                "cmdline": item.get("CommandLine") or "",
            })
        return result
    except Exception:
        log.exception("erro ao listar processos (powershell)")
        return []


def _unix_process_list():
    """Lista todos os processos lendo /proc (Linux/Mac)."""
    result = []
    try:
        for entry in os.listdir("/proc"):
            if not entry.isdigit():
                continue
            pid = int(entry)
            try:
                with open(f"/proc/{pid}/comm") as f:
                    name = f.read().strip()
            except Exception:
                continue
            cmdline = ""
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    cmdline = f.read().replace(b"\x00", b" ").strip().decode(errors="ignore")
            except Exception:
                pass
            result.append({"pid": pid, "name": name, "cmdline": cmdline})
    except Exception:
        log.exception("erro ao listar /proc")
    return result


def _all_processes():
    return _windows_process_list() if os.name == "nt" else _unix_process_list()


def _is_dev_name(name):
    name_lower = (name or "").lower()
    base = name_lower[:-4] if name_lower.endswith(".exe") else name_lower
    return base in DEV_PROCESS_NAMES or name_lower in DEV_PROCESS_NAMES


def list_open_ports(self_port=None):
    """Lista portas TCP em LISTENING com PID, nome do processo e linha de comando.
    `self_port` marca a porta do próprio servidor como is_self."""
    entries = []

    if os.name == "nt":
        out = subprocess.check_output(
            ["netstat", "-ano", "-p", "TCP"],
            text=True, errors="ignore", stderr=subprocess.DEVNULL,
            **NOWIN)
        for line in out.splitlines():
            line = line.strip()
            if not line.startswith("TCP"):
                continue
            parts = line.split()
            if len(parts) < 4:
                continue
            local, state, pid_str = parts[1], parts[3], parts[-1]
            if state != "LISTENING" or not pid_str.isdigit():
                continue
            addr, _, port_str = local.rpartition(":")
            if not port_str.isdigit():
                continue
            pid = int(pid_str)
            entries.append({"proto": "tcp", "addr": addr, "port": int(port_str), "pid": pid})
    else:
        try:
            out = subprocess.check_output(
                ["ss", "-tlnp"], text=True, errors="ignore", stderr=subprocess.DEVNULL,
                **NOWIN)
            lines = out.splitlines()[1:]
        except Exception:
            out = subprocess.check_output(
                ["netstat", "-tlnp"], text=True, errors="ignore", stderr=subprocess.DEVNULL,
                **NOWIN)
            lines = [l for l in out.splitlines() if "LISTEN" in l]
        for line in lines:
            m = re.search(r":(\d+)\s+.*?(?:pid=|,pid=)(\d+)", line)
            if not m:
                continue
            port_str, pid_str = m.group(1), m.group(2)
            addr_m = re.search(r"(\S*):" + port_str, line)
            addr = addr_m.group(1) if addr_m else ""
            pid = int(pid_str)
            entries.append({"proto": "tcp", "addr": addr, "port": int(port_str), "pid": pid})

    procs = {p["pid"]: p for p in _all_processes()}

    seen = set()
    result = []
    for e in entries:
        key = (e["port"], e["pid"])
        if key in seen:
            continue
        seen.add(key)
        info = procs.get(e["pid"], {})
        name = info.get("name") or "?"
        e["process"] = name
        e["cmdline"] = info.get("cmdline", "")
        e["is_dev"] = _is_dev_name(name)
        e["is_self"] = (e["pid"] == os.getpid()) or (self_port is not None and e["port"] == self_port)
        e["conflict_group"] = False
        result.append(e)

    result.sort(key=lambda x: x["port"])

    # marca grupos de portas consecutivas usadas por processos dev (ex.: vite
    # tentando 5173, 5174, 5175... porque a porta anterior já estava ocupada)
    dev_entries = sorted((e for e in result if e["is_dev"]), key=lambda x: x["port"])
    group = []

    def flush():
        if len(group) >= 2:
            for g in group:
                g["conflict_group"] = True

    for e in dev_entries:
        if group and e["port"] - group[-1]["port"] <= 1:
            group.append(e)
        else:
            flush()
            group = [e]
    flush()

    return result


def list_orphan_dev_processes():
    """Processos Python/Node que não estão escutando em nenhuma porta TCP."""
    listening_pids = {e["pid"] for e in list_open_ports()}
    orphans = []
    for p in _all_processes():
        if not _is_dev_name(p["name"]):
            continue
        if p["pid"] in listening_pids or p["pid"] == os.getpid():
            continue
        orphans.append(p)
    return orphans


def kill_pid(pid):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], check=True,
                        capture_output=True, text=True, **NOWIN)
    else:
        os.kill(int(pid), 9)
