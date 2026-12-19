# Risikoliste Plattform Zeiterfassung (LM1/LM2)

Bewertung: **W** Wahrscheinlichkeit, **A** Auswirkung, je 1 (gering) bis 3 (hoch). **R** = W × A.
Stand: 19.12.2026. Ergänzt nach Tag 13 (Backup und Restore) und Tag 14 (Alarmtests, Trivy). Die Security-Punkte vervollständigt [Issue #2](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/2).

| # | Risiko | W | A | R | Massnahme | Status |
|---|---|---|---|---|---|---|
| R1 | **Datenverlust Zeiterfassung oder Mattermost** (Volume gelöscht, Fehlbedienung, defekte Platte) | 2 | 3 | 6 | Stündliche Sicherung auf LM2, Kopie auf LM1, `restore.sh`. Restore geübt ([Protokoll](Tag13/restore-protokoll.md)) | ✅ umgesetzt |
| R2 | **Totalausfall LM2** (VM weg, Smartlearn-Umgebung zurückgesetzt) | 1 | 3 | 3 | Sicherung inkl. `.env` und `secrets/` liegt auf LM1, Wiederaufbau nach Runbook geübt | ✅ umgesetzt |
| R3 | **Sicherung läuft still nicht mehr** (Cron weg, Schlüssel ungültig, Platte voll) | 2 | 3 | 6 | Prometheus-Alarm `BackupVeraltet` nach 3 h ohne neue Sicherung, Prüfsummen bei jeder Abholung | ✅ umgesetzt |
| R4 | **Sicherung und Original gehen gemeinsam verloren** (beide VMs in derselben Smartlearn-Umgebung) | 1 | 3 | 3 | Teilweise: zweite VM. Verbesserung: zusätzlich ausserhalb der Umgebung ablegen (z. B. verschlüsselt per `age` auf das Team-OneDrive) | ⚠️ offen |
| R5 | **Sicherung enthält Passwörter** (`konfiguration.tar.gz` mit `.env` und Webhooks) | 2 | 2 | 4 | Ordner nur für `vmadmin` lesbar (700/600), Schlüssel von LM1 auf `backup.sh --neueste` beschränkt. Verbesserung: Archiv verschlüsseln | ⚠️ teilweise |
| R6 | **Logs (Elasticsearch) nicht gesichert** | 2 | 1 | 2 | Bewusst akzeptiert: Logs entstehen neu, für Vorfälle zählt der Zeitraum ab Wiederherstellung | akzeptiert |
| R7 | **Kibana und Elasticsearch ohne Anmeldung** | 2 | 2 | 4 | Elasticsearch nur auf `127.0.0.1`, Kibana nur aus dem LAN (IPFire). Verbesserung: `xpack.security` | ⚠️ offen (#2, #3) |
| R8 | **Grafana-Demo-Passwort in alten Tagesabgaben** (`docs/Tag10–12`) | 2 | 1 | 2 | Aus den Compose-Dateien entfernt (Pflichtvariable `GRAFANA_ADMIN_PASSWORD`). Auf der laufenden LM1 am 19.12. ersetzt ([Security H2](SECURITY.md#4-härtung-vorher-und-nachher)). Demo-Zugänge der App gelten auf LM2 nicht | ✅ umgesetzt |
| R9 | **LM2 hat nur 1 CPU** (ELK, Mattermost und App teilen sie) | 2 | 2 | 4 | Alarm `LM2HighCpuUsage`, Runbook. Bei Dauerlast ELK auf eine eigene VM | beobachtet |
| R10 | **Doppelte Alarme** für denselben Ausfall (Prometheus-Regel und Grafana UC1) | 3 | 1 | 3 | Bekannt, im Incident Report beschrieben | akzeptiert |
| R11 | **Alle Zugriffe über Funnel/Tailscale erscheinen als `172.18.0.1`** (Docker-Proxy ersetzt die Quell-IP) | 3 | 2 | 6 | Gefunden beim UC4-Test ([Alarmtests](Tag14/alarmtests.md)). Folge: Fünf Fehlversuche einer Person sperren den Login für alle Funnel-Nutzer während 60 s, und UC4 kann diese Quellen nicht unterscheiden. Verbesserung: Reverse Proxy mit `X-Forwarded-For` vor der App, oder Docker mit `userland-proxy: false` | ⚠️ offen |
| R12 | **Image mit bekannten Lücken** im Debian-Basisimage | 2 | 2 | 4 | Trivy-Scan: 1.4 hat 292 Funde (0 kritisch, 12 hohe behebbar). Das gehärtete Image hat 202 Funde ohne verfügbaren Fix. Der Workflow `image` scannt jedes Release ([PR #22](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/pull/22)). Image 1.5 seit 19.12.2026 auf LM2 | ✅ umgesetzt |
| R13 | **Smartlearn pausiert die Lernumgebung** (am 19.12.2026 gegen 14:50 ohne unser Zutun) | 3 | 3 | 9 | Gefunden, als LM1, LM2 und der Funnel gleichzeitig nicht antworteten. Während der Pause erreicht niemand die Zeiterfassung, und auch das Monitoring auf LM1 steht still, also kommt **kein Alarm**. Massnahme: Im Runbook (Known Issues) beschrieben, Fortsetzen unter smartlearn-hfi.gibb.ch → Lernumgebungen → «Fortsetzen». Verbesserung: Überwachung von ausserhalb (z. B. Uptime-Prüfung des Funnel-Links vom Homeserver) | ⚠️ offen |
