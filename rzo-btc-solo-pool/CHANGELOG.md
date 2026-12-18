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
