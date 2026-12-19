# Alarmtests UC1 bis UC5 (White-Box)

Durchführung der White-Box-Tests aus dem Use-Case-Dokument (Tag 11, `docs/Tag11/Brandstifter_INF2026A_SAII_UseCases.docx`)
auf der **echten Umgebung** LM1/LM2, Stand `main` nach PR #21 (Alarmregeln UC3 und UC5).
Datum 19.12.2026, Zeiten in **MEZ**. Durchgeführt von Kiril Rothacher mit Claude Code.

Keine echten Daten verändert: Die Testdatei für UC2 wurde gelöscht. Für UC5 wurden nur die Dateirechte von
`users.jsonl` kurz geändert, der Inhalt blieb gleich. Für UC4 wurde ein Benutzer verwendet, den es nicht gibt (`uc4-test`).

## Übersicht

| UC | Regel (Quelle) | Firing | Resolved | Ergebnis |
|---|---|---|---|---|
| UC1 | `/ready` ≠ 200 während 5 Min (Grafana) | 27.11. 15:44:30 | 27.11. 15:49:30 | ✅ [Incident Report Tag 12](../Tag12/incident-report.md) |
| UC2 | Belegung `/` > 85 % während 10 Min (Grafana) | 13:09:33 | 13:14:33 | ✅ |
| UC3 | weniger als 3 von 3 Plattformdiensten bereit während 10 Min (Grafana) | 13:43:36 | 13:48:36 | ✅ |
| UC4 | ≥ 5 Antworten 401/403/409 pro Quell-IP in 10 Min (Kibana) | 13:20:42 | 13:26:42 | ✅ |
| UC5 | > 5 % Antworten 5xx in 5 Min, ab 10 Anfragen (Kibana, ES\|QL) | 12:59:41 | 13:09:41 | ✅ [Incident Report Tag 14](incident-report.md) |

Abweichungen vom Use-Case-Dokument: Auf LM2 läuft kein k3s. **UC3** prüft deshalb statt «3 Pods bereit» die drei
Plattformdienste Zeiterfassung (`/health`), Mattermost und Kibana. **UC5** zählt die Zugriffslogs in Kibana,
weil die App kein `/metrics` hat. **UC1** prüft `docker stop` statt «Deployment auf 0 skalieren».

## UC2 VM-Speicher auf LM2

Testdatei `/var/tmp/uc2-testdatei` mit `fallocate`. Die Grösse wurde so berechnet, dass die Belegung genau den Zielwert erreicht.

| Test | Zeit | Schritt | Erwartet | Beobachtet | OK |
|---|---|---|---|---|---|
| T2.1 | 12:54:57 | Belegung 24.3 % → **83.0 %** | Normal, keine Meldung | Regel blieb *Normal*, keine Meldung bis 12:58 | ✅ |
| T2.2 | 12:58:4x | Belegung → **87.0 %**, 10 Min halten | Pending, nach 10 Min Firing mit Belegung | Grafana 12:59:00 *Pending* (A = 87.0), 13:09:00 *Alerting*, Mattermost 13:09:33 `🔥 FIRING · UC2 VM-Speicher auf LM2 läuft voll` | ✅ |
| T2.3 | 13:12:07 | Testdatei gelöscht, Belegung 24.3 % | Resolved | Grafana 13:12:30 *Normal*, Mattermost 13:14:33 `✅ RESOLVED · UC2` | ✅ |

Nebenbei meldete auch die Tag-10-Regel `LM2DiskAlmostFull` des Alertmanagers (13:08:59 WARNING, 13:12:59 BEHOBEN).
Das ist dieselbe Doppelmeldung wie bei UC1 (Risiko R10).

## UC5 Fehlerrate

Fehler ausgelöst mit `chmod 000 /data/users.jsonl` im Container: Jede Anmeldung endet mit 500, `/ready` bleibt 200.
Details und Belege im [Incident Report Tag 14](incident-report.md).

| Test | Zeit | Schritt | Erwartet | Beobachtet | OK |
|---|---|---|---|---|---|
| T5.1 | 13:16:39 | ein einzelner 500er unter den laufenden Anfragen (rund 1 von 25 in 5 Min) | kein Alarm | keine Meldung bis zum Start von T4.2 um 13:19:44 | ✅ |
| T5.2 | 12:58:44–13:04:51 | alle 10 s eine Anmeldung → 500 (36 Fehler), `/ready` weiter 200 | Firing mit Fehleranteil | Mattermost 12:59:41 `🔥 FIRING · UC5 … 6.9 % Serverfehler: 4 von 58 Anfragen in 5 Min` | ✅ |
| T5.3 | 13:05:02 | `chmod 664`, Anmeldung liefert wieder 401 | Resolved | Mattermost 13:09:41 `✅ RESOLVED · UC5`, 5 Min nach dem letzten Fehler | ✅ |

UC1 schlug während T5.2 **nicht** an: Genau diese Lücke soll UC5 schliessen.

## UC4 Abgelehnte Zugriffe

Falsche Anmeldungen mit dem nicht vorhandenen Benutzer `uc4-test` → 401. Quellen: LM1 (`192.168.110.60`) und LM2 selbst
(erscheint als `172.18.0.1`, siehe Befund 1). Zwischen den Anfragen 4 s, damit die Login-Bremse (5 pro Minute) nicht greift.

| Test | Zeit | Schritt | Erwartet | Beobachtet | OK |
|---|---|---|---|---|---|
| T4.1 | 13:16:07–13:16:19 | 4 abgelehnte Anfragen von LM1 | kein Alarm, Kibana zeigt 4 × 401 | keine Meldung bis 13:19:44 | ✅ |
| T4.3 | 13:16:24–13:16:33 | 3 abgelehnte Anfragen von einer zweiten IP (`172.18.0.1`) | kein Alarm für diese IP | für `172.18.0.1` während des ganzen Tests keine Meldung | ✅ |
| T4.2 | 13:19:39 | 5. abgelehnte Anfrage von LM1 | Firing mit Quell-IP, Anzahl und Zeit, danach Resolved | Mattermost 13:20:42 `🔥 FIRING · UC4 … Quell-IP 192.168.110.60 · 5 abgelehnte Anfragen (401/403/409) in 10 Min` mit Tabelle der Anfragen, 13:26:42 `✅ RESOLVED · UC4`, sobald die ersten vier Anfragen aus dem 10-Minuten-Fenster fielen | ✅ |


## UC3 Plattformdienst ausgefallen

Kibana mit `docker stop saii-kibana` gestoppt (Kibana wertet UC4/UC5 aus, deshalb nach den Kibana-Tests).

| Test | Zeit | Schritt | Erwartet | Beobachtet | OK |
|---|---|---|---|---|---|
| T3.1 | 13:32:46 | Kibana gestoppt, nach 5 Min nachsehen | Pending, keine Meldung | `probe_success`: kibana = 0, zeiterfassung = 1, mattermost = 1. Grafana 13:33:00 *Pending* (A = 2), keine Meldung | ✅ |
| T3.2 | 13:43:47 | nach 11 Min nachsehen | Firing, Mattermost nennt Soll 3 und Ist 2 | Grafana 13:43:00 *Alerting*, Mattermost 13:43:36 `🔥 FIRING · UC3 Plattformdienst auf LM2 ausgefallen` mit «Messwert / Schwelle: **Bereit: 2 von 3** · Schwelle < 3 während 10 Min» | ✅ |
| T3.3 | 13:43:48 | Kibana gestartet, nach 70 s wieder verfügbar | Resolved | Grafana 13:45:00 *Normal* (A = 3), Mattermost 13:48:36 `✅ RESOLVED · UC3` mit «Bereit: 3 von 3». Alle Kibana-Rules laufen danach wieder (Status ok) | ✅ |

Die Ursache (T3.3 im Use-Case-Dokument) zeigt Kibana selbst: In `logs-lm2-system-*` steht um 13:32:45
`docker stop saii-kibana`, also vor dem Wechsel auf *Pending* um 13:33:00.


## Befunde aus den Tests

1. **Gemeinsame Quell-IP 172.18.0.1:** Anfragen über Tailscale/Funnel und von LM2 selbst kommen beim Docker-Proxy
   als `172.18.0.1` an. Die Login-Bremse (5 Fehlversuche pro Minute und IP) und UC4 behandeln damit alle diese Nutzer
   als **eine** Quelle. Im ersten UC4-Lauf hat die Bremse nach 5 Versuchen von Mac und LM2 zusammen mit 429 geantwortet.
   Aufgenommen als Risiko R11 und Known Issue.
2. **Tracebacks zeilenweise:** Ein Python-Fehler erzeugt rund 20 Dokumente in Elasticsearch. Die Suche
   `message: *Error*` findet die Ursache. Runbook angepasst, Multiline-Regel als Verbesserung.
3. **Feldname:** Das Level der App-Logs heisst `level`, nicht `log.level`. Runbook korrigiert.
4. **Testfehler im ersten UC4-Lauf:** Ein Kontroll-Login von LM1 kurz vorher zählte als fünfter Treffer, und
   die Quellen «Mac» und «LM2» waren dieselbe IP. Der Lauf wurde deshalb in Runde 2 mit sauberer Zählung wiederholt.
   Der erste Lauf zeigte trotzdem FIRING (12:55:41, 12:56:41) und RESOLVED (13:05:41) für beide IPs.
