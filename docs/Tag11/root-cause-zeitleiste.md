# Root-Cause-Zeitleiste: Ausfall der Zeiterfassung auf LM2

Kontrollierter Fehler am 20.11.2026. Alle Zeiten sind Ortszeit (MEZ, UTC+1), so wie Kibana sie anzeigt.
Elasticsearch speichert dieselben Ereignisse in UTC (eine Stunde früher).

**Fehler:** Der Container `saii-zeiterfassung` auf LM2 wird 55 Sekunden lang gestoppt.
**Messung der Nutzersicht:** alle 4 Sekunden `GET /ready` von LM1 (lan0) über die Firewall.
**Gespeicherte Suche in Kibana:** «Root-Cause Zeiterfassung-Ausfall» (Data View `logs-*`, Zeitraum 16:32:50 bis 16:34:05).

## Zeitleiste

| Zeit | Quelle | Ereignis | Bedeutung |
|---|---|---|---|
| 16:32:56 | Messung LM1 | `/ready` liefert 200 | letzter Zustand ohne Fehler |
| 16:32:59.27 | `logs-lm2-system` | `sudo`: `docker stop saii-zeiterfassung` | **Auslöser**, kein Absturz, ein Betreiber stoppt den Container |
| 16:32:59.63 | `logs-zeiterfassung` | gunicorn: `Handling signal: term` | die App erhält das Beenden-Signal |
| 16:32:59.93 und 16:33:00.62 | `logs-zeiterfassung` | `Worker exiting` (pid 8, pid 7) | beide Worker beenden sich geordnet |
| 16:33:00.74 | `logs-zeiterfassung` | `Shutting down: Master` | die App ist beendet, letzte Zeile des Containers |
| 16:33:00 | Messung LM1 | `/ready` liefert keine Antwort (HTTP 000) | **ab hier ist der Dienst für Nutzer nicht erreichbar** |
| 16:33:00.80 | `logs-lm2-system` | dockerd: `ShouldRestart failed, container will not be restarted` | Docker startet den Container nicht neu, weil er von Hand gestoppt wurde |
| 16:33:01.03 | `logs-lm2-system` | Kernel: `veth… entered disabled state`, `Lost carrier` | die Netzwerkanbindung des Containers wird abgebaut |
| 16:33:54.22 | `logs-lm2-system` | `sudo`: `docker start saii-zeiterfassung` | **Behebung** |
| 16:33:54.69 | `logs-lm2-system` | Kernel: `veth… Gained carrier`, `forwarding state` | Netzwerk des Containers steht wieder |
| 16:33:55.23 | `logs-zeiterfassung` | `Starting gunicorn 23.0.0`, `Listening at: http://0.0.0.0:8080` | die App startet |
| 16:33:55.23 bis 16:33:55.33 | `logs-zeiterfassung` | `Booting worker with pid: 7` und `8` | beide Worker laufen |
| 16:33:57 | Messung LM1 | `/ready` liefert 200, Access-Log mit Quell-IP 192.168.110.60 | **Dienst wieder erreichbar** |

**Dauer des Ausfalls:** 57 Sekunden aus Nutzersicht (16:33:00 bis 16:33:57). Davon 55 Sekunden Stillstand und 2 Sekunden Anlaufzeit der App.

## Erklärung

1. Ursache (Root Cause) ist der manuelle Stopp des Containers um 16:32:59, nicht ein Fehler der Anwendung.
2. Die Kette lässt sich an den Zeitstempeln ablesen: Befehl → Signal → Worker beenden → Master beendet → Container-Prozess weg → Netzwerk weg → Nutzer erhalten keine Antwort.
3. Dass Docker den Container nicht von selbst neu startet, steht im Log: Die Restart-Regel `unless-stopped` greift nach einem manuellen Stopp nicht.
4. Erst das Zusammenführen von Systemlog und App-Log in einer Suche zeigt den Auslöser. Das App-Log allein endet nur mit `Shutting down` und nennt kein Warum.

## Lücke, die diese Übung zeigt

Prometheus hat den Ausfall **nicht** gemeldet. Der Node Exporter auf LM2 lief weiter, die Regel `LM2NodeDown`
prüft nur diesen. Die Zeiterfassung selbst wird nicht aktiv geprüft. Der Use Case 1 der Kollegen
(«Zeiterfassung nicht erreichbar», `/ready` 5 Minuten lang nicht 200) schliesst genau diese Lücke und braucht dazu
eine Prüfung von `/ready` (zum Beispiel Blackbox Exporter) in Prometheus.
