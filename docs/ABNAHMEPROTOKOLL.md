# Abnahmeprotokoll Plattform Zeiterfassung (LM1/LM2)

Checkliste Punkt 2 und 5. Das Protokoll hat zwei Stufen:
- **Vorabnahme** am 19.12.2026 auf dem Stand von `main` an diesem Tag, durchgeführt von Kiril Rothacher mit Claude Code.
- **Schlussabnahme** auf dem finalen Release-Stand ([#12](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/12)), durchgeführt von einer Person, die die Umgebung nicht aufgebaut hat.

Legende: ✅ OK · ❌ NOK · ⏳ noch nicht geprüft

## A Anwendung

| # | Testfall | Erwartet | Vorabnahme 19.12. | Beleg | Schlussabnahme |
|---|---|---|---|---|---|
| A1 | `python3 app/test_app.py` | 0 Fehler | ✅ 0 Fehler (Flask 3.1.3) | Workflow `image`, Lauf zu PR #22 | ⏳ |
| A2 | Image-Release: Tag `v<version>` | Tests, Build, Trivy grün, Image auf ghcr.io | ⚠️ Tests, Build, Trivy grün. Push braucht noch die Freigabe des Pakets | Workflow `image`, Tag `v1.5` | ⏳ |
| A3 | Trivy: keine behebbare kritische Lücke | 0 | ✅ 0 kritisch, 0 behebbar | [SECURITY.md](SECURITY.md#1-security-scan-trivy) | ⏳ |

## B Plattform (Abnahmetest aus [INBETRIEBNAHME.md](../deploy/INBETRIEBNAHME.md#abnahmetest))

| # | Testfall | Erwartet | Vorabnahme 19.12. | Beleg | Schlussabnahme |
|---|---|---|---|---|---|
| B1 | `curl http://<LM2_IP>:8080/ready` | 200 | ✅ 200 | | ⏳ |
| B2 | Login als Admin der Zeiterfassung | Startseite, Admin-Menü | ⏳ nur von einer Person mit Zugang prüfbar | | ⏳ |
| B3 | Mattermost `alerts`: Connector-Test | Nachricht vorhanden | ✅ 6 Connector-Tests im Kanal | | ⏳ |
| B4 | Prometheus Targets | alle UP | ✅ `lm1-node`, `lm2-node`, `zeiterfassung-ready`, `lm2-dienste` (3), `prometheus` up | | ⏳ |
| B5 | Grafana Alert Rules | UC1–UC3 Normal | ✅ alle drei *inactive* (= Normal) | | ⏳ |
| B6 | Kibana Discover `logs-*` | aktuelle Logs | ✅ 294 Dokumente in 15 Min | | ⏳ |
| B7 | Ausfalltest Zeiterfassung | FIRING + RESOLVED | ✅ 27.11. | [Incident Report Tag 12](Tag12/incident-report.md) | ⏳ |
| B8 | 4 falsche SSH-Logins | FIRING + RESOLVED | ✅ 27.11. | [Tag 12](Tag12/README.md) | ⏳ |
| B9 | Sicherung: Ablage und Cron | `.tar` auf LM1, Cron auf beiden | ✅ 4 Sicherungen, neueste `20261219-131702`, Cron auf LM1 und LM2 | | ⏳ |
| B10 | Kibana Rules | SSH, UC4, UC5 aktiv | ✅ alle aktiv, Status ok | | ⏳ |
| B11 | Nachbau auf leeren VMs | `deploy.sh` ohne Eingriff | ✅ 11 min 40 s auf Test-VMs | PR #17 | ⏳ Arno, Luca ([#6](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/6)) |

## C Alarmierung (White-Box-Tests, [Protokoll](Tag14/alarmtests.md))

| # | Use Case | Unter der Schwelle kein Alarm | Firing | Resolved | Vorabnahme |
|---|---|---|---|---|---|
| C1 | UC1 Zeiterfassung nicht erreichbar | – | 27.11. 15:44:30 | 15:49:30 | ✅ |
| C2 | UC2 Speicher LM2 | ✅ T2.1 bei 83 % | 19.12. 13:09:33 | 13:14:33 | ✅ |
| C3 | UC3 Plattformdienst | ✅ T3.1 nach 5 Min | 13:43:36 | 13:48:36 | ✅ |
| C4 | UC4 abgelehnte Zugriffe | ✅ T4.1 (4), T4.3 (3 von 2. IP) | 13:20:42 | 13:26:42 | ✅ |
| C5 | UC5 Fehlerrate | ✅ T5.1 (1 Fehler) | 12:59:41 | 13:09:41 | ✅ |

## D Daten und Wiederherstellung ([Restore-Protokoll](Tag13/restore-protokoll.md))

| # | Testfall | Erwartet | Vorabnahme | Schlussabnahme |
|---|---|---|---|---|
| D1 | Volumes gelöscht → `restore.sh` | Stand der Sicherung | ✅ 35 s, Daten identisch (Test-LM2) | ⏳ |
| D2 | LM2 komplett neu → Runbook | Plattform und Daten zurück | ✅ RTO 11 min 46 s (Test-LM2) | ⏳ |
| D3 | Sicherung der echten LM2 lesbar | Prüfsummen identisch | ✅ SHA-256 der Daten identisch, 103 Tabellen | ⏳ |

## Abweichungen und offene Punkte

| Punkt | Bewertung |
|---|---|
| A2 Push nach ghcr.io | blockiert durch die fehlende Freigabe des Pakets, Build und Scan sind ok |
| B2 Admin-Login | nicht automatisiert geprüft, weil das Passwort nur auf LM2 liegt |
| UC3 prüft Dienste statt Pods, UC5 Logs statt `/metrics` | begründete Abweichung vom Use-Case-Dokument (kein k3s, kein `/metrics` auf LM2) |
| Known Issues | siehe [Runbook](RUNBOOK.md#known-issues) und [Risikoliste](RISIKOLISTE.md) |

## Bestätigung

| Rolle | Name | Datum | Ergebnis (abgenommen / mit Auflagen / nicht abgenommen) |
|---|---|---|---|
| Prüfer/in Schlussabnahme | | | |
| Betrieb | | | |
| Gruppenchef | Kiril Rothacher | | |
