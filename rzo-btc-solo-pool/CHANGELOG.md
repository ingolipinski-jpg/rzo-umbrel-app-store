RZO 1.3.4 AP12 – isolated acceptance passed
runtime image: ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime@sha256:b6a7596860ee7a185662674f713f717cf1dea198589aa1e4b8b705da28faa4a9
WebUI image (unchanged AP11): ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime@sha256:114f4ddcdc1001e6f4cbcecd8635b6694db8e0e0bb7ebc304b5d6470a5753705
para SHA-256: 1edea1cea5ada9fb99f6ddd511e4a042560a2dc4cfdab28a130c429dc3c9c997
Runtime image ID: sha256:eb10d5afe3388d73e6abef1ff6f671cb70f5d19f6b4265afbdb2fa05beb77f37
WebUI server SHA-256: 98bccc9b2cb00cc2324d0b50e72a22afa2cfd9f5484115fc16e1263f1c5b32bd
WebUI module SHA-256: 2975884ad7fd887f2da56abe33f54ad9adb9835dcafd87922f0a61475c2b9c0a
AP11 target mismatch reproduced; AP12 exact-target and ordinary translator compatibility tests passed. Verified four Regtest blocks with individual payout, 96 job deliveries, block recovery and IPC watchdog; 26 Rust regression tests passed. Linux amd64 executable and SHA-256 verified inside the digest-pinned runtime image. No production changes performed; Mainnet behavior remains to be verified.

SV1 in Sovereign mode now announces the exact upstream JDC target without the former power-of-two rounding. The duplicate downstream translator VarDiff controller is disabled in this mode while JDC VarDiff remains active. All final JDC acknowledgements and AP11 validation changes are retained. The generic translator rounding policy remains unchanged. No change to native SV2, Bitcoin Core configuration, WebUI, widget, ports, credentials, data mounts or miner firmware.

---

RZO 1.3.3 AP11 – isolated acceptance passed
runtime image: ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime@sha256:3f573d15bd35f856532777fae42562e0558b2d0b9e3d33983403b211b0a4f1b1
WebUI image: ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime@sha256:114f4ddcdc1001e6f4cbcecd8635b6694db8e0e0bb7ebc304b5d6470a5753705
para SHA-256: a0c215254ba20c67cdfb54c47e2c389ac28d9dea0f341f4be1e8d06a09738709
WebUI server SHA-256: 98bccc9b2cb00cc2324d0b50e72a22afa2cfd9f5484115fc16e1263f1c5b32bd
WebUI module SHA-256: 2975884ad7fd887f2da56abe33f54ad9adb9835dcafd87922f0a61475c2b9c0a
Local digest-pinned image file hashes were verified. Verified: four Regtest blocks with individual payout, 96 job deliveries, block recovery and IPC watchdog; 24 Rust, 12 WebUI and 10 packaging tests passed. No production changes performed. SV1 acknowledgements now reflect the final JDC decision; redundant intermediate validation removed. Persisted reject reasons, queue/latency diagnostics, shared WebUI snapshots and SQLite hashrate history, one widget endpoint; minimal Umbrel distribution.

---

RZO Bitcoin Solo Pool 1.3.2 – Sovereign AP10 WebUI Hashrate

- Live 5-minute, current 1-minute and chart-current values draw from the same pool status snapshot, refreshed every five seconds. Each time window remains explicitly labeled.
- Percentage trend uses a real server sample approximately one minute earlier, with its precise elapsed time shown. Sparkline is timestamp-based and contains server samples only.
- Main hash history retains real zeros, shows breaks for unavailable data, reports measured coverage, last sample time and time-weighted average of covered intervals. The live chart-current value is synchronized with the 5-minute card. A missing statistic is not treated as zero.
- Share-based effective hashrate is an estimate, not the physical ASIC clock. The existing 30-second collection interval and history retention are unchanged.
- Includes the 1.3.1 device watcher; local trusted miner allowlist remains persistent. No changes to the mining executable, pool, init-state, widget image, or Bitcoin Core IPC.
- Seven automated regression tests, image checks and headless browser acceptance passed. Isolated live canary and local production WebUI checks passed; all three 5-minute displays were synchronized in Chrome across successive refreshes, and pool, Core and widget container identities remained unchanged.

WebUI image: `ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime@sha256:4119324c7d87875823ab17741d60c567bdc9174951540d7af2189b20daddc1b0`.

---

RZO Bitcoin Solo Pool 1.3.1 – Sovereign AP10 WebUI Device-Watcher

- Connected Miners reads active SRI connection identities and session statistics directly.
- Opt-in read-only hardware detection for individually configured local IPv4 miners; ambiguous/unavailable devices retain the worker-name fallback. No packet capture or subnet scanning.
- The persistent allowlist is configured locally, never published. See runtime-webui/README.md for setup.
- WebUI-only image change. The exact AP10 mining executable, pool/init/widget image digests, mining settings, data paths, and Bitcoin Core integration remain unchanged.
- Eight regression tests and an isolated live canary passed; the candidate recognized all four active devices, with zero fallbacks. Production pool and WebUI were not restarted by the canary.

WebUI image: `ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime@sha256:b19d7c21a6767049b7d842a76d5c785089e376f152c88e7b6dfd3b2c111f07ce`.

---

RZO Bitcoin Solo Pool 1.3.0 – Sovereign AP10

- Native, event-driven Bitcoin Core 32.x Mining IPC; no periodic template rebuild.
- Fee improvement threshold: 20,000 sats, five-second minimum fee-update interval. New chain tips trigger jobs immediately.
- Independent block candidate archive and bounded recovery upon native IPC submission uncertainty.
- Native IPC liveness watchdog stops the pool on a silent Core stall; normal idle does not trigger new work.
- Bounded public SV1 and SV2 miner send queues; sustained socket stalls disconnect only the affected miner.
- Existing SV1/SV2 ports, individual payout, Noise authority, persistent data paths, WebUI and widget code retained.
- Exact AP10 executable passed 22 selected Rust regression tests, full isolated Regtest payout, restart, recovery and peer fault tests.
- Package smoke test passed with unchanged WebUI/widget, a fresh Regtest install, and a copied 1.2.6 state preserving accounting and Noise authority.
- Extended graceful-stop allowance for pending block recovery; normal stops do not wait the full grace period.
- No claim of a Mainnet block find or public block-relay verification.

---

RZO Bitcoin Solo Pool 1.2.5 – Sovereign

- New single-process mining core based on the verified RZO baseline and integrated SRI Sovereign libraries.
- SV1 (42069) with 8-byte extranonce2; native SV2 (42079), including Standard and Extended channels.
- Individual miner payout addresses; no pool fee or default reward address.
- Native Bitcoin Core 32.x Mining IPC only: event-driven templates, no periodic template timer, no legacy RPC mining fallback.
- Persistent miner statistics, block candidate records, Noise authority key, RZO latency measurements, and RZO WebUI 3.3.4-sovereign.
- The Umbrel dashboard and app widget are included. Dashboard access uses Umbrel authentication.
- The prior direct SV1 port 42068 is removed. Use 42069 instead.
- Fresh Sovereign state is separate from previous Hybrid data; old state is not automatically migrated or deleted.
- Initial fee improvement threshold: 1,000 sats; five-second minimum spacing for fee-triggered updates, not a template timer. Changes require restart configuration.
- Four valid Regtest blocks accepted by Bitcoin Core 32.1.0, with individual payout addresses verified; native IPC, SV1, SV2 Standard/Extended, event-driven templates, latency and persistence exercised.
- Fujitsu Mainnet local RC startup confirmed native IPC, synced Core, saved statistics and reachable WebUI. No Mainnet block has been found or its public relay observed.
- Requires synced Bitcoin Core 32.x with Mining IPC enabled. Only install/update on the intended machine. Does not support legacy mining settings.

---

RZO Bitcoin Solo Pool 1.2.0 – Hybrid IPC / SRI

- Integrated local SRI translator on 42069; direct SV1 on 42068; native SV2 on 42079.
- Common mining accounting and revised dashboard.
- Event-driven IPC templates, no periodic template-age jobs.
- Priority block submission and guarded recovery journals.
- Live fee threshold reporting; existing persistent data and keys retained by unchanged mounts.
- Build completed; comprehensive runtime acceptance test waived. Runtime behavior not certified.

---

# RZO Bitcoin Solo Pool 1.1.0 – Hybrid IPC Edition

Dieses umfangreiche Update erweitert den RZO Bitcoin Solo Pool zu einer eigenständigen hybriden Solo-Mining-Plattform mit nativer Bitcoin-Core-Mining-IPC-Anbindung und Stratum V1 und V2.

## Neue Mining-Protokolle
- Native SV2, JDP und TDP: TCP-Port 42079; bestehende SV1-Ports bleiben unverändert.
- Native Stratum-V2-Unterstützung ohne erforderlichen externen Translator, Standard und Extended Mining Channels, Noise-verschlüsselte Verbindungen.
- Job Declaration Protocol (JDP), Template Distribution Protocol (TDP) und Custom Mining Jobs mit unabhängiger Transaktionsauswahl.
- Weiterhin Stratum V1 einschließlich High-Difficulty-Port und Version Rolling.
- 100 % Solo-Mining ohne Pool- oder Entwicklergebühren.

## Mining-Engine und Performance
- Ereignisgesteuerte Blockvorlagen über natives Bitcoin Core Mining IPC, direkte Verarbeitung neuer Chain-Tips.
- Entfernung des 20-Sekunden-Template-Timers und Deaktivierung des maximalen Template-Alters; separater SV1-Keepalive und RPC-Notfallabfragen bleiben erhalten.
- Dynamische Template-Aktualisierung bei Gebührenverbesserungen, live konfigurierbare Gebührenschwelle mit Standardwert 100 Sats bei Neuinstallationen.
- Optimierte VarDiff-Verarbeitung mit jobspezifischen Share-Targets, verbesserte Extranonce-Verwaltung und protokollübergreifende Share-Duplikaterkennung.
- Optimierte SV1-Keepalive-Verarbeitung und Weiterverwendung gültiger Jobs bei gleichbleibendem Chain-Tip.

## Blockeinreichung und Ausfallsicherheit
- Priorisierte und unabhängige Blockeinreichung, native IPC-Unterstützung für submitSolution und vollständige Blöcke.
- Automatischer RPC-Fallback bei IPC-Transportfehlern und automatische Rückkehr zur nativen IPC-Verarbeitung.
- Sicherung gefundener Blockkandidaten zur Wiederherstellung und Schutz vor doppelter Blockverbuchung.

## WebUI 3.3.4
- Gemeinsame Übersicht für SV1- und SV2-Miner, Protokolle, Channels und Verbindungsdauer, erweiterte Worker- und Verbindungsstatistiken.
- Anzeige des aktuellen Template-Ertrags, der Gebührenverbesserungen und der Blockeinreichungszeiten.
- Erweiterte Hardware-Telemetrie einschließlich Nexus S1 und Lucky Miner LV08 Pro, abhängig von der jeweiligen Firmware-API und lokaler Gerätekonfiguration.
- Live-Einstellung der Gebührenschwelle ohne Pool-Neustart.

## Sicherheit
- Individuell generierter 256-Bit-Admin-Schlüssel pro Neuinstallation, geschützte lokale Schlüsselspeicherung und separater SV2-Authority-Key.
- Erhalt der Schlüssel bei Updates und Neustarts, authentifizierte Änderungen der Gebührenschwelle, keine Ausgabe privater Schlüssel über die öffentliche API.
- Admin-Zugriff über HTTPS oder einen lokalen SSH-Tunnel verwenden.

## Qualitätssicherung
- 611 erfolgreich bestandene Rust-Regressionstests und 27 erfolgreich bestandene Regtest-Abnahmeszenarien.
- 10 gültige, von Bitcoin Core 32.1.0 akzeptierte Pool-Testblöcke; verifizierte Coinbase-Auszahlungen.
- 64 gleichzeitig verbundene Testminer mit eindeutigen Mining-Suchräumen.
- Erfolgreich geprüfte RPC-Fallback- und IPC-Recovery-Verfahren; lokale Chain-Tip-Benachrichtigung innerhalb von rund 10 ms.

Die Testergebnisse stammen aus einer isolierten Regtest-Umgebung, nicht aus Mainnet. Langfristige Mainnet-Stabilität, P2P-Blockverbreitung, vollständige externe SRI-Client- und Hardware-Firmware-Kompatibilität, visuelle Browserdarstellung und Migration bestehender Produktivdaten sind noch im praktischen Betrieb zu bestätigen. Eine vergleichende Leistungssteigerung ist nicht nachgewiesen.

Entwicklungsziel: maximale effektive Mining-Leistung, minimale Latenz, unabhängiges Bitcoin-Solo-Mining und schnellstmögliche Einreichung eines gefundenen gültigen Blocks.

