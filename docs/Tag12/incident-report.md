# Incident Report: Zeiterfassung auf LM2 nicht erreichbar (27.11.2026)

Kontrollierter Ausfall für den Nachweis «Service down → Firing → Recovery → Resolved» (Tag 12).
Alle Zeiten in **Ortszeit (MEZ, UTC+1)**. Grafana- und Kibana-Nachrichten nennen die Zeit in UTC (eine Stunde früher).

## Symptom
Die Zeiterfassung auf LM2 (`192.168.120.60:8080`, von aussen über HTTPS) antwortete nicht.
Auswirkung: Mitarbeitende konnten weder ein- noch ausstempeln. Dauer aus Nutzersicht: **8 Minuten 45 Sekunden**.

## Zeitlinie

| Zeit | Phase | Quelle | Ereignis |
|---|---|---|---|
| 15:38:33 | Auslöser | LM2, `sudo docker stop saii-zeiterfassung` | Container kontrolliert gestoppt |
| 15:38:33 | Auslöser | `logs-zeiterfassung` | gunicorn `Handling signal: term`, 15:38:33.7 `Shutting down: Master` |
| 15:39:00 | **Detection** | Grafana (Auswertung alle 30 s) | `probe_success` = 0, Regel UC1 wechselt Normal → *Pending* |
| 15:40:03 | Firing (Tag 10) | Alertmanager → Mattermost | `[CRITICAL] ZeiterfassungNichtBereit` (Haltedauer 1 min) |
| 15:44:00 | **Firing** | Grafana | Regel UC1 nach 5 min Haltedauer auf *Firing* |
| 15:44:30 | Benachrichtigung | Grafana → Mattermost | `🔥 FIRING · UC1 Zeiterfassung nicht erreichbar · zeiterfassung (dmz)` (Group wait 30 s) |
| 15:47:15 | **Reaktion** | LM2, Runbook UC1 | `sudo docker start saii-zeiterfassung` |
| 15:47:15.9 | Recovery | `logs-zeiterfassung` | gunicorn `Listening at: http://0.0.0.0:8080` |
| 15:47:18 | **Recovery** | `curl /ready` von LM2 | HTTP 200, Dienst wieder erreichbar |
| 15:47:30 | Recovery | Grafana | Regel UC1 Alerting → *Normal* |
| 15:48:03 | Resolved (Tag 10) | Alertmanager → Mattermost | `[BEHOBEN] ZeiterfassungNichtBereit` |
| 15:49:30 | **Resolved** | Grafana → Mattermost | `✅ RESOLVED · UC1 Zeiterfassung nicht erreichbar` |

Zeit bis zur Erkennung: 27 s (Scrape-Intervall 15 s, Auswertung alle 30 s). Zeit bis zur Grafana-Meldung: 5 min 57 s.
Die Resolved-Meldung kam 2 min nach der Recovery, weil Grafana gelöste Alarme erst im nächsten
Gruppenintervall verschickt.

## Belege
- **Mattermost**, Kanal `alerts`: FIRING 15:44:30 und RESOLVED 15:49:30 von Grafana, zusätzlich die Tag-10-Meldungen des Alertmanagers (Screenshot [`tag12-mattermost-alerts.png`](../bilder/tag12-mattermost-alerts.png)).
- **Grafana** (Zustandsverlauf der Regel): 14:39:00 UTC Normal → Pending, 14:44:00 Pending → Alerting, 14:47:30 Alerting → Normal. Screenshot [`tag12-grafana-uc1-history.png`](../bilder/tag12-grafana-uc1-history.png).
- **Kibana** (Data View `logs-*`, 15:38–15:48): `sudo … docker stop saii-zeiterfassung` im Index `logs-lm2-system-*` um 15:38:33.0, im Index `logs-zeiterfassung-*` die Zeilen `Handling signal: term` und `Shutting down: Master`, um 15:47:15.2 `docker start` und `Listening at: http://0.0.0.0:8080`.
- **Containerstatus**: nach dem Start `sudo docker ps --filter name=saii-zeiterfassung` → `Up`.

![Grafana UC1 History](../bilder/tag12-grafana-uc1-history.png)

![Mattermost Kanal alerts](../bilder/tag12-mattermost-alerts.png)

## Root Cause
Der Container `saii-zeiterfassung` wurde von Hand gestoppt (Exit-Code 0, kein Absturz). Weil ein Betreiber ihn gestoppt hatte,
startete Docker ihn trotz `restart: unless-stopped` nicht neu. Der Node Exporter allein hätte den Ausfall nicht bemerkt:
LM2 lief weiter. Erkannt hat ihn erst die Prüfung von aussen (Blackbox auf `/ready`).

## Runbook
[runbooks.md → UC1](runbooks.md#uc1-zeiterfassung-nicht-erreichbar): Prüfschritte (`curl /ready`, `docker ps`, `docker logs`, Kibana),
sichere Massnahme (`docker compose up -d`, nie `down -v`), Erfolgskriterium (`/ready` = 200 und RESOLVED in Mattermost).
Ausgeführt um 15:47:15, Erfolg nach 3 Sekunden.

## Verbesserung
1. **Doppelte Meldungen:** Für denselben Ausfall kommen eine Meldung vom Alertmanager (Tag 10, 1 min) und eine von Grafana (UC1, 5 min).
   Vorschlag: Die Tag-10-Regel `ZeiterfassungNichtBereit` entfernen, sobald alle Use Cases in Grafana bzw. Kibana abgebildet sind.
2. **Prüfskript:** Grafana schickt die Nachricht als Anhang (Slack-Format). Wer Mattermost-Posts per `mmctl post list` prüft, muss `--json` lesen.
3. **Host in Logs:** Die SSH-Meldung zeigte als Host die Container-ID von Filebeat. Behoben mit `hostname: li264-vmLM2` im Compose (15:52).
