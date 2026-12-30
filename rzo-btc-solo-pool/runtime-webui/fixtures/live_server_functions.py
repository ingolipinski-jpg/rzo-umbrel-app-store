def backend_json(path: str) -> Any:
    request = urllib.request.Request(
        f"{BACKEND_BASE}{path}",
        headers={
            "Accept": "application/json",
            "User-Agent": "RZO-WebUI/3.3.4-sovereign",
            **({"Authorization": "Bearer " + os.environ["RZO_BACKEND_TOKEN"]}
               if os.environ.get("RZO_BACKEND_TOKEN") else {}),
        },
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        body = response.read()
    if not body:
        return None
    return json.loads(body.decode("utf-8"))
def _rzo_device_type(
    user_agent: str,
    worker_name: str,
):
    raw_agent = str(user_agent or "").strip()
    agent = raw_agent.lower().replace(" ", "")
    if "nerdqaxe++" in agent:
        return "NerdQAxe++", "watcher"
    if "nerdqaxe+" in agent:
        return "NerdQAxe+", "watcher"
    if "nerdoctaxe" in agent:
        return "NerdOCTAXE", "watcher"
    if "octaxe" in agent:
        return "OCTAXE", "watcher"
    if "nexuss1" in agent or "nexus-s1" in agent:
        return "Nexus S1", "watcher"
    if "nano3" in agent:
        return "Avalon Nano 3S", "watcher"
    if "avalonq" in agent:
        return "Avalon Q", "watcher"
    if "avalon" in agent:
        return "Avalon", "watcher"
    if "gamma" in agent:
        return "Bitaxe Gamma", "watcher"
    if "luckyminer" in agent:
        return "LuckyMiner", "watcher"
    if "whatsminer" in agent:
        return "Whatsminer", "watcher"
    if "antminer" in agent:
        return "Antminer", "watcher"
    if "bitaxe" in agent:
        return "Bitaxe", "watcher"
    if "cgminer" in agent:
        return "cgminer", "watcher"
    if "braiins" in agent:
        return "Braiins", "watcher"
    fallback = _rzo_worker_device_fallback(
        worker_name
    )
    if fallback:
        return fallback, "worker-fallback"
    if raw_agent:
        family = re.split(
            r"[/:\s]",
            raw_agent,
            maxsplit=1,
        )[0].strip()
        if family:
            return family[:48], "watcher"
    return "Unbekannt", "unknown"
def _rzo_pool_connected_miners() -> dict[str, Any]:
    def build():
        raw_users = backend_json(
            "/api/pool/users"
        )
        if isinstance(raw_users, dict):
            raw_users = raw_users.get(
                "users",
                [],
            )
        if not isinstance(raw_users, list):
            raw_users = []
        agent_map = _rzo_load_device_agents()
        alltime_exact, alltime_worker = (
            _rzo_alltime_best_lookup()
        )
        grouped = {}
        total_hashrate = 0.0
        total_working = 0
        watcher_identified = 0
        fallback_identified = 0
        unknown = 0
        for raw_user in raw_users:
            if not isinstance(raw_user, dict):
                continue
            address = str(
                raw_user.get("address")
                or raw_user.get("username")
                or ""
            ).strip()
            if not address:
                continue
            try:
                encoded = urllib.parse.quote(
                    address,
                    safe="",
                )
                detail = backend_json(
                    f"/api/pool/user/{encoded}"
                )
            except Exception:
                continue
            if not isinstance(detail, dict):
                continue
            sessions = detail.get(
                "sessions",
                [],
            )
            if not isinstance(sessions, list):
                sessions = []
            for session in sessions:
                if not isinstance(session, dict):
                    continue
                worker = str(
                    session.get("worker_name")
                    or ""
                ).strip()
                stats = session.get("stats")
                if not isinstance(stats, dict):
                    stats = {}
                hashrate = _rzo_safe_float(
                    stats.get("hashrate_5m")
                )
                current_best = _rzo_safe_float(
                    stats.get("best_share")
                )
                stored = agent_map.get(
                    f"{address}|{worker}",
                    {},
                )
                user_agent = str(
                    stored.get("user_agent")
                    or ""
                ).strip()
                device_type, source = (
                    _rzo_device_type(
                        user_agent,
                        worker,
                    )
                )
                # Connected Miners zeigt bewusst nur die
                # aktuelle Best Difficulty der aktiven Session.
                best = current_best
                row = grouped.setdefault(
                    device_type,
                    {
                        "type": device_type,
                        "working": 0,
                        "hashrate_5m": 0.0,
                        "best_share": 0.0,
                        "watcher": 0,
                        "fallback": 0,
                        "unknown": 0,
                    },
                )
                row["working"] += 1
                row["hashrate_5m"] += hashrate
                row["best_share"] = max(
                    row["best_share"],
                    best,
                )
                if source == "watcher":
                    row["watcher"] += 1
                    watcher_identified += 1
                elif source == "worker-fallback":
                    row["fallback"] += 1
                    fallback_identified += 1
                else:
                    row["unknown"] += 1
                    unknown += 1
                total_hashrate += hashrate
                total_working += 1
        rows = list(grouped.values())
        for row in rows:
            row["pool_share_pct"] = (
                row["hashrate_5m"]
                / total_hashrate
                * 100.0
                if total_hashrate > 0
                else 0.0
            )
        rows.sort(
            key=lambda row: (
                -float(row["hashrate_5m"]),
                -int(row["working"]),
                str(row["type"]).lower(),
            )
        )
        return {
            "scope": "pool",
            "working": total_working,
            "type_count": len(rows),
            "hashrate_5m": total_hashrate,
            "watcher_identified": watcher_identified,
            "fallback_identified": fallback_identified,
            "unknown": unknown,
            "rows": rows,
            "updated_at": int(time.time()),
        }
    return _rzo_public_cached(
        "connected-miners",
        build,
    )
def main() -> None:
    print("RZO Sovereign: fee threshold remains the SRI startup setting")
    history_thread = threading.Thread(
        target=_rzo_hashrate_history_worker,
        name="rzo-hashrate-history",
        daemon=True,
    )
    history_thread.start()
    server = ThreadingHTTPServer((HOST, PORT), RZOHandler)
    print()
    print("RZO · RechenZauberOnline")
    print(f"WebUI: http://{HOST}:{PORT}")
    print(f"Backend: {BACKEND_BASE}")
    print("Beenden mit STRG + C")
    print()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nRZO-WebUI beendet.")
    finally:
        server.server_close()
