# Nachbau-Protokoll (Tag 15: Nachbau nach Doku)

Ziel: Eine Person baut die Plattform **nur mit dem Repository und der Doku** in der eigenen Smartlearn-Umgebung auf.
Jede Rückfrage und jeder Fehler wird notiert. Danach wird die Doku korrigiert (PR mit Verweis auf die Zeile hier).

Anleitung: [`deploy/INBETRIEBNAHME.md`](../../deploy/INBETRIEBNAHME.md), Abschnitt «Schnellstart». Abnahme: Abschnitt «Abnahmetest».

## Läufe

| Person | Datum | Umgebung (LM1/LM2) | Commit | Dauer | Abnahmetest | Ergebnis |
|---|---|---|---|---|---|---|
| Kiril Rothacher | 18.12.2026 | Test-VMs (leer) | PR #17 | 11 min 40 s | 10/10 | ✅ ohne Eingriff |
| Arno Egli | | | | | /10 | |
| Luca Glogger | | | | | /10 | |

## Rückfragen und Fehler

Eine Zeile pro Stolperstelle, auch wenn sie selbst gelöst wurde.

| # | Person | Schritt in der Anleitung | Was passierte / was war unklar | Lösung | Doku angepasst (PR) |
|---|---|---|---|---|---|
| 1 | | | | | |

## Nachweis pro Person

- Screenshot des Abnahmetests (Prometheus Targets, Mattermost `alerts` mit Connector-Test), datiert
- Ausgabe von `./deploy/deploy.sh … --yes` (letzte Zeilen) oder Logdatei
- Eigene Tailscale- bzw. IP-Adressen im Lauf oben (ohne Passwörter)
