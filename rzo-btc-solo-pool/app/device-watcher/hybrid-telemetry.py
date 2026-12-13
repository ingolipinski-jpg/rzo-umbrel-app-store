#!/usr/bin/env python3
"""Read-only bounded polling; separate from Mining IPC. Explicit private-LAN device allowlist only."""
import http.client
import ipaddress
import json
import math
import os
import re
import time
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

DATA = Path("/para-data")
OUT = Path("/webui-data/rzo-hybrid-telemetry.json")
CONFIG = DATA / "rzo-hybrid/devices.json"
LIMIT = 262144
LAN = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
SCALE = {"H/s": 1, "MH/s": 1e6, "GH/s": 1e9, "TH/s": 1e12}


def number(value, lo=0, hi=1e18):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(value) and lo <= value <= hi else None


def first(data, keys, lo=0, hi=1e18):
    for key in keys:
        value = number(data.get(key), lo, hi)
        if value is not None:
            return value
    return None


def get_json(host, port, path, limit=LIMIT):
    conn = http.client.HTTPConnection(host, port, timeout=2)
    try:
        conn.request("GET", path, headers={"Accept": "application/json", "Connection": "close"})
        resp = conn.getresponse()
        if resp.status != 200:
            raise ValueError("HTTP status")
        raw = resp.read(limit+1)
        if len(raw) > limit:
            raise ValueError("response too large")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("not an object")
        return data
    finally:
        conn.close()


def load_config():
    try:
        with CONFIG.open("rb") as f:
            raw = f.read(65537)
        if len(raw) > 65536:
            raise ValueError("configuration too large")
        config = json.loads(raw)
        devices = config["devices"]
        if not isinstance(devices, list) or len(devices) > 32:
            raise ValueError("invalid device count")
        result = []
        seen = set()
        for d in devices:
            ip = ipaddress.IPv4Address(d["ip"])
            if not any(ip in n for n in LAN) or ip in seen:
                raise ValueError("invalid or duplicate LAN IP")
            model = d["model"]
            if model not in ("Nexus S1", "Lucky Miner LV08 Pro", "AxeOS"):
                raise ValueError("invalid adapter")
            unit = d.get("hashrate_unit")
            if unit is not None and unit not in SCALE:
                raise ValueError("invalid hashrate unit")
            username = d.get("username")
            if username is not None and (not isinstance(username, str) or not 1 <= len(username) <= 300):
                raise ValueError("invalid worker mapping")
            seen.add(ip)
            result.append((str(ip), model, unit, username))
        return result, "configured"
    except FileNotFoundError:
        return [], "not_configured"
    except (OSError, ValueError, TypeError, KeyError):
        return [], "invalid_config"


def bind_active_devices(config):
    if not config or all(d[3] for d in config):
        return config
    try:
        data = get_json("127.0.0.1", 42070, "/api/pool/connections", 4*1024*1024)
        identities = {}
        for session in data.get("sessions", []):
            if not isinstance(session, dict):
                continue
            conn = session.get("connection") or {}
            ip, username = conn.get("peer_ip"), session.get("username")
            if isinstance(ip, str) and isinstance(username,str) and username:
                identities.setdefault(ip,set()).add(username)
        return [(ip,model,unit,username or next(iter(identities[ip])) if ip in identities and len(identities[ip])==1 else username) for ip,model,unit,username in config]
    except (OSError,ValueError,TypeError,http.client.HTTPException):
        return config


def poll_device(device):
    ip, model, unit, username = device
    row = {"peer_ip": ip, "model": model, "username": username, "sample_at": int(time.time()), "status": "unavailable"}
    try:
        data = get_json(ip, 80, "/api/system/info")
        # These are observed API field aliases, not inferred readings. A missing
        # or non-numeric field stays null. hashRate has no universal unit across firmware.
        rate = first(data, ("hashRate", "hashrate")) if unit else None
        rate = number(rate * SCALE[unit], 1, 1e18) if rate is not None else None
        watts = first(data, ("power", "powerWatts"), 0, 100000)
        row.update(status="ok", hardware_hashrate_hs=rate, power_w=watts,
                   asic_temp_c=first(data, ("temp", "asicTemp", "asicTemperature"), -20, 200),
                   vr_temp_c=first(data, ("vrTemp", "vrTemperature"), -20, 200),
                   uptime_secs=first(data, ("uptimeSeconds", "uptime_seconds")),
                   efficiency_j_th=watts/(rate/1e12) if rate and watts is not None else None)
        if all(row[k] is None for k in ("hardware_hashrate_hs","power_w","asic_temp_c","vr_temp_c","uptime_secs")):
            row["status"] = "unsupported_fields"
    except (OSError, ValueError, http.client.HTTPException, OverflowError):
        pass
    return row


def parse_event(line, run_start, now):
    line = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line)
    try:
        stamp = datetime.fromisoformat(line.split(None, 1)[0].replace("Z", "+00:00")).timestamp()
        if stamp < run_start or stamp > now+30:
            return None
    except (ValueError, IndexError, OverflowError):
        return None
    fields = dict(re.findall(r"\b([a-z_]+)=([^\s]+)", line))
    row = {"at": stamp}
    def integer(key, signed=False):
        val = fields.get(key, "")
        return int(val) if re.fullmatch(r"-?\d{1,20}" if signed else r"\d{1,20}", val) else None
    if "RZO TEMPLATE_PUBLISHED " in line:
        if fields.get("source") not in ("NATIVE_IPC", "RPC_FALLBACK", "MINING_JOB_RPC"):
            return None
        row.update(source=fields["source"], reason=fields.get("reason") if fields.get("reason") in ("initial","tip","consensus","source","fee_gain","other") else "other", height=integer("height"), reward_sat=integer("reward_sat"), fees_sat=integer("fees_sat"), gain_sat=integer("gain_sat", True))
        return "template", row
    if "RZO FULL_BLOCK_SUBMIT " in line and fields.get("role") == "dedicated":
        row.update(path="native_full_block" if fields.get("path")=="NATIVE_IPC" else "rpc_full_block", height=integer("height"), accepted=fields.get("accepted")=="true", duration_ms=integer("duration_ms"))
        return "submission", row
    if "RZO BLOCK_SUBMIT " in line and fields.get("result") == "ACCEPTED":
        row.update(path="native_solution", height=integer("height"), accepted=True, duration_ms=integer("duration_ms"))
        return "submission", row
    if "RZO BTC latency:" in line and fields.get("stage") in ("mining_job_publish","mining_job_preempt_publish"):
        row.update(stage=fields["stage"], height=integer("height"), elapsed_us=integer("elapsed_us"))
        return "rpc_publish_latency", row
    if "RZO TEMPLATE source=" in line:
        if fields.get("source") in ("NATIVE_IPC","RPC_FALLBACK"):
            row.update(source=fields["source"], height=integer("height"), duration_ms=integer("duration_ms"))
            return "template_fetch", row
    return None


def observe_logs(previous, start, now):
    log = DATA / "pool-runtime.log"
    # Last observations, not a complete event count. Bounded even if logs rotate.
    archives = sorted(p for p in DATA.glob("pool-runtime.log.*") if re.fullmatch(r"[0-9]{39}", p.name.rsplit(".",1)[-1]))[-2:]
    for path in archives + [log]:
        try:
            with path.open("rb") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                f.seek(max(0,size-524288))
                if size > 524288:
                    f.readline()
                for line in f:
                    if not line.endswith(b"\n"):
                        break
                    parsed = parse_event(line.decode("utf-8",errors="replace"),start,now)
                    if parsed:
                        key,row = parsed
                        if row["at"] >= previous.get(key,{}).get("at",0):
                            previous[key] = row
        except OSError:
            continue
    return previous


def write_snapshot(data):
    tmp = OUT.with_suffix(".json.tmp")
    # App-private file; API exposes only whitelisted scalar metrics.
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data,f,allow_nan=False)
    os.chmod(tmp,0o644)
    os.replace(tmp,OUT)


def main():
    run = None
    observations = {}
    devices = []
    status = "not_configured"
    next_devices = 0
    with ThreadPoolExecutor(max_workers=4) as executor:
        while True:
            try:
                now = time.time()
                with (DATA/"ipc-run-id").open() as f:
                    current = f.read(128).strip()
                    start = os.fstat(f.fileno()).st_mtime
                if not re.fullmatch(r"[0-9a-fA-F-]{36}",current):
                    raise ValueError("invalid run")
                if run != current:
                    observations,devices,next_devices = {},[],0
                    run = current
                observations = observe_logs(observations,start,now)
                if time.monotonic() >= next_devices:
                    config,status = load_config()
                    devices = list(executor.map(poll_device,bind_active_devices(config)))
                    next_devices = time.monotonic()+30
                write_snapshot({"run_id":run,"checked_at":int(time.time()),"observations":observations,"device_config":status,"devices":devices})
            except (OSError, ValueError, TypeError):
                pass
            time.sleep(10)

if __name__ == "__main__":
    main()
