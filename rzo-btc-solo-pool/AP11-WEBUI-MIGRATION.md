# RZO AP11 – WebUI- und Widget-Vereinfachung

Dieser additive Overlay ist für das verifizierte WebUI-Image 1.3.2
(`sha256:4119324c7d87875823ab17741d60c567bdc9174951540d7af2189b20daddc1b0`) bestimmt.
Er ändert weder Mining-Kern noch Bitcoin Core, Authentifizierung, Device-Watcher,
Auszahlung oder die statische Oberfläche der 1.3.2.

- Dashboard, Historien-Collector, Geräteerkennung und Widget teilen kurzlebige
  Backend-Snapshots für exakt drei fest definierte Pfade: Status, Users,
  Connections. Pro Schlüssel gibt es maximal einen parallelen Backend-Aufruf.
  Die TTL beträgt zwei Sekunden; abgelaufene Daten werden nicht als aktueller
  Erfolg ausgegeben. Adressspezifische Daten und andere Endpunkte werden nicht
  gecacht. Das bestehende historische Best-Share-Archiv wird unabhängig vier
  Sekunden geteilt, ohne Format oder Schreiblogik zu ändern.
- Die Hashrate-Historie wird im vorhandenen 30-s-Takt mit einer SQLite-Transaktion
  inkrementell gespeichert, statt alle sieben Tage Historie mitsamt allen
  Nutzern alle 30 Sekunden neu zu schreiben. Die Migration aus der bestehenden JSON-Datei ist atomar; die alte JSON-Datei
  bleibt unangetastet. Wenn sie nach einem Downgrade verändert wurde, übernimmt
  AP11 beim nächsten Start ausschließlich ergänzende Messpunkte.
  Jede Anfrage liest nur Pool und gegebenenfalls den angefragten Nutzer, keine
  fremden Nutzerdaten. Echte Nullwerte bleiben Null; unvollständige Statistiken
  werden nicht als neue Messung gespeichert (Lücke). Der bisherige JSON-API-Vertrag
  einschließlich Zeitstempel, 7-Tage-Retention und Nutzerabfrage bleibt erhalten.
- `GET /api/widget/stats` stellt das bestehende vier-statistische Umbrel-Widget
  direkt aus denselben validierten Status-/Connection-Snapshots bereit. Der
  externe Widget-Endpunkt kann an diesen neuen Pfad weiterleiten; er bleibt
  unverändert in Format, Einheit und Semantik. Kein Backend-Token wird an den
  Client weitergegeben. Unvollständige Statistik wird als 503 statt falscher
  Nullwerte gemeldet.

**Build:** `patch_server.py SOURCE OUTPUT` prüft die erwarteten Funktionen,
fügt ausschließlich den AP11-Overlay ein und kompiliert den resultierenden
Python-Quelltext. `webui_runtime.py` wird als `/opt/rzo/rzo-webui-runtime.py`
außerhalb des öffentlichen Webroots installiert. Die 1.3.2-JavaScript-
und Service-Worker-Dateien bleiben exakt erhalten.

**Test:** Aus diesem Verzeichnis `python3 -B -m unittest -v test_webui_runtime`.
Zur finalen Abnahme gehören der Build gegen das exakte gepinnte Image sowie
ein isolierter WebUI-/Widget-Test mit Kopien persistierter Daten. Niemals einen
produktiven Datenordner für diese Tests verwenden.

**Migration und Rollback:** Die neue SQLite-Datei wird neben der bisherigen
Hashrate-History-JSON angelegt (gleicher Dateistamm, Endung `.sqlite3`, mode 0600,
Standard-SQLite-Journal). Sie wird ausschließlich vom WebUI-Container verwaltet.
Unveränderte JSON-Datei enthält den Vor-AP11-Verlauf. Um bei einem späteren
Rollback auch die AP11-Messpunkte zu erhalten, muss aus der gestoppten AP11-
WebUI bzw. einer Kopie ihres Datenordners vor dem Rollback ein
Legacy-JSON-Export in eine **neue** Datei erzeugt werden:
`HistoryStore(legacy_path, 30, 604800).export_legacy(new_path, int(time.time()))`.
Die Exportdatei muss dann separat geprüft und erst anschließend am alten
Legacy-Speicherort übernommen werden. Es findet kein automatisches
Überschreiben, Löschen oder Rücksetzen historischer Best-Share-Daten statt.
