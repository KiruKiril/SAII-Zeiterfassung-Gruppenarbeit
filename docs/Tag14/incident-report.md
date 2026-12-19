# Incident Report: Zeiterfassung liefert Serverfehler, obwohl sie «bereit» meldet (19.12.2026)

Kontrollierter Fehler für Tag 14 und den Test von Use Case 5 (siehe [Alarmtests](alarmtests.md)).
Im Unterschied zum [Ausfall von Tag 12](../Tag12/incident-report.md) lief die App die ganze Zeit
und `/ready` lieferte 200. Nur die Auswertung der Zugriffslogs hat den Fehler erkannt.
Alle Zeiten in **Ortszeit (MEZ, UTC+1)**. Kibana nennt die Zeit in UTC (eine Stunde früher).

## Symptom
Anmeldungen an der Zeiterfassung auf LM2 schlugen mit **HTTP 500** fehl, ebenso jede Seite für bereits angemeldete Benutzer.
Die Prüfung von aussen (`/ready`, UC1) blieb grün.
Auswirkung: Während **6 min 19 s** konnte niemand die Zeiterfassung nutzen. 36 Anfragen endeten mit 500.

## Zeitlinie

| Zeit | Phase | Quelle | Ereignis |
|---|---|---|---|
| 12:58:43.9 | Auslöser | `logs-lm2-system-*` | `sudo … docker exec -u 0 saii-zeiterfassung chmod 000 /data/users.jsonl` |
| 12:58:44 | Auswirkung | `logs-zeiterfassung-*` | erste Antwort `POST /login … 500`, App-Log `PermissionError: [Errno 13] Permission denied: '/data/users.jsonl'` |
| 12:58:44–13:04:51 | Auswirkung | `logs-zeiterfassung-*` | 5–6 Serverfehler pro Minute bei 13–14 Anfragen, `/ready` weiter 200 |
| 12:59:41 | **Detection + Firing** | Kibana-Rule UC5 → Mattermost | `🔥 FIRING · UC5 Hohe Fehlerrate der Zeiterfassung · 6.9 % Serverfehler: 4 von 58 Anfragen in 5 Min` |
| 13:05:02.3 | **Reaktion** | `logs-lm2-system-*` | `chmod 664 /data/users.jsonl` (Runbook *Hohe Fehlerrate*, Schritt 3: Rechte des Datenverzeichnisses) |
| 13:05:03 | **Recovery** | Test von LM1 | `POST /login` mit falschem Passwort → 401 statt 500, die App antwortet wieder normal |
| 13:09:41 | **Resolved** | Kibana-Rule UC5 → Mattermost | `✅ RESOLVED · UC5 Hohe Fehlerrate der Zeiterfassung` |

Zeit bis zur Erkennung: **57 s** (Rule läuft jede Minute). Die Resolved-Meldung kommt erst, wenn der letzte Fehler
aus dem 5-Minuten-Fenster fällt: letzter Fehler 13:04:51, Resolved 13:09:41.

## Belege

**Fehler pro Minute** (ES|QL auf `logs-zeiterfassung-*`, Zeit in UTC):

| Minute (UTC) | Anfragen | davon 5xx |
|---|---|---|
| 11:57 | 8 | 0 |
| 11:58 | 12 | 2 |
| 11:59 | 14 | 6 |
| 12:00 | 13 | 5 |
| 12:01 | 14 | 6 |
| 12:02 | 14 | 6 |
| 12:03 | 14 | 6 |
| 12:04 | 13 | 5 |
| 12:05 | 10 | 0 |

**Ursache im App-Log**, 36 Treffer ab 11:58:44.5 UTC:
`PermissionError: [Errno 13] Permission denied: '/data/users.jsonl'`

**Auslöser und Behebung im Systemlog** (`logs-lm2-system-*`):
- 12:58:43.863 `COMMAND=/usr/bin/docker exec -u 0 saii-zeiterfassung chmod 000 /data/users.jsonl`
- 13:05:02.342 `COMMAND=/usr/bin/docker exec -u 0 saii-zeiterfassung chmod 664 /data/users.jsonl`

**Mattermost**, Kanal `alerts`: FIRING um 12:59:41 und RESOLVED um 13:09:41 von Kibana.

## Root Cause
Die App liest die Benutzerdatei `/data/users.jsonl` bei **jeder** Anfrage. Das ist so gewollt, weil mehrere Pods
dieselbe Datei teilen. Ist die Datei nicht lesbar, wirft jede Anfrage eine unbehandelte `PermissionError` → 500.
`/ready` prüft nur, ob das Datenverzeichnis **beschreibbar** ist, nicht ob die Dateien darin **lesbar** sind.
Deshalb blieb der Dienst für UC1 und für Kubernetes «bereit».
Im Test war der Auslöser gewollt. Realistische Ursachen für denselben Fehler sind ein Restore mit falschen Rechten,
ein manueller Eingriff als root im Volume oder ein volles Dateisystem.

## Verbesserung
1. **`/ready` prüft auch das Lesen** von `users.jsonl` und `times.jsonl`. Dann meldet UC1 einen solchen Fehler zusätzlich,
   und in Kubernetes würde der Pod aus dem Service genommen. Offen als Vorschlag für die App.
2. **Tracebacks zusammenführen:** Filebeat speichert jede Zeile eines Python-Tracebacks als eigenes Dokument (rund 20 pro Fehler).
   Eine Multiline-Regel würde das zu einem Dokument mit der Ursache zusammenfassen. Bis dahin hilft die Suche
   `message: *Error*` (Runbook angepasst).
3. **`restore.sh` prüft die Rechte** nach dem Zurückspielen: Die Dateien müssen uid 10001 gehören und lesbar sein.
   Heute stimmt das, weil `tar -p` die Rechte übernimmt. Ein Test dafür fehlt.
