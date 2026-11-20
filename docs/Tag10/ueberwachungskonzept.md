# Überwachungskonzept

Was überwacht wird, womit und wozu in der Laborumgebung mit den Zonen lan0, dmz0
und wan0. Die Spalte *Stand* trennt Umgesetztes von Geplantem. Architektur: [`architektur.svg`](architektur.svg), Container:
[`container-architektur.svg`](container-architektur.svg), Nachweise:
[`nachweis.md`](nachweis.md), Reaktion bei Alarm: [`runbooks.md`](runbooks.md).

## Betriebsziel und SLO

| | |
|---|---|
| Betriebsziel | Mitarbeitende können zuverlässig ein- und ausstempeln |
| SLI Verfügbarkeit | erfolgreiche Health-Prüfungen geteilt durch alle Prüfungen |
| SLO Verfügbarkeit | mindestens 99,5 % pro Kalendermonat |
| SLI Latenz | Dauer einer Stempelanfrage |
| SLO Latenz | 95 % der Anfragen innerhalb von 500 ms |

99,5 % pro Monat entsprechen rund 3,6 Stunden Ausfall. Das SLO muss für Nutzer
relevant und technisch messbar sein: Die Verfügbarkeit ist mit `/health` messbar,
die Latenz erst mit einem `/metrics`-Endpunkt in der Anwendung.

## Umgebung und Rollen

| Zone | Host | Rolle |
|---|---|---|
| lan0 | `li264-vmLM1` (LM1, 192.168.110.60) | Monitoring-Zentrale: Prometheus, Grafana, später Alertmanager |
| lan0 | `li261-vmKL1` (Kali) | Test-Client, wird über Agents überwacht |
| dmz0 | `li264-vmLM2` (LM2, 192.168.120.60) | Kundenserver: Zeiterfassung (Docker), Node Exporter und ELK-Stack für die Logs (siehe `../Tag11/`) |
| dmz0 | `li261-vmKL2` (Kali) | Test- und Angriffsrechner gegen den Webservice, wird über Agents überwacht |
| wan0 | `if229-vmLF1` | Firewall und Router zwischen den drei Zonen |

Prometheus und Grafana stehen in der lan0 und holen die Metriken von LM2 in der DMZ ab (Pull über die Firewall, getestet).
Den ELK-Stack für die Logs hat die Aufgabe von Tag 11 auf LM2 vorgesehen, dort laufen er und die Zeiterfassung zusammen.
Die Bezeichnung `lm2-node` des Prometheus-Jobs stammt aus den Folien und misst LM2.

### Firewall-Regeln für die Überwachung (Soll)

| Von → nach | Port | Zweck |
|---|---|---|
| LM1 → LM2, KL2 (lan0 → dmz0) | TCP 9100 | Prometheus holt die Metriken (Pull) |
| KL1 (lan0) → LM2 | TCP 5044 | Filebeat liefert Logs an Logstash auf LM2 (KL2 in der DMZ erreicht LM2 direkt) |
| Internet → LM2 | TCP 443 | Zeiterfassung |
| dmz0 → lan0 sonst | gesperrt | ein kompromittierter DMZ-Host erreicht das interne Netz nicht |

## Was überwacht wird

### Metriken (Prometheus, Grafana)

| Objekt | Metrik | PromQL / Quelle | Schwellwert | Alert |
|---|---|---|---|---|
| LM1 erreichbar | Target `lm2-node` | `up{job="lm2-node"}` | 0 für 1 min | `LM2NodeDown` (critical) |
| LM1 RAM | Auslastung in % | `100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)` | > 85 % für 5 min | `LM2HighMemoryUsage` (warning) |
| LM1 CPU | Auslastung in % | `100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[5m])))` | > 85 % für 5 min | `LM2HighCpuUsage` (warning) |
| LM1 Festplatte | Belegung von `/` in % | `100 * (1 - node_filesystem_avail_bytes / node_filesystem_size_bytes)` | > 85 % für 10 min | `LM2DiskAlmostFull` (warning) |
| Zeiterfassung Verfügbarkeit | Health-Antworten | `/health`, `/ready` der drei Pods | Pod nicht ready | Kubernetes nimmt den Pod aus dem Service |
| Zeiterfassung Latenz | Dauer der Stempelanfragen | Histogramm aus `/metrics`, `histogram_quantile(0.95, …)` | p95 > 500 ms für 10 min | `ZeiterfassungLatenzHoch` |
| Zeiterfassung Fehler | Anteil 5xx | Counter aus `/metrics`, `rate(...)` | > 2 % für 5 min | `ZeiterfassungFehlerrate` |
| LM2 (dmz0) CPU, RAM, Festplatte | Node Exporter `:9100` | wie LM1, Job `lm2-dmz` | wie LM1 | `Lm2DmzNodeDown`, `Lm2DmzDiskAlmostFull` |
| Kali KL1, KL2 CPU, RAM, Festplatte | Node Exporter `:9100` | wie LM1, Job `kali-node` | wie LM1 | `KaliNodeDown`, `KaliDiskAlmostFull` |

### Logs (ELK: Filebeat → Logstash → Elasticsearch → Kibana)

| Objekt | Log | Frage | Auswertung |
|---|---|---|---|
| Kali KL1, KL2 | `/var/log/auth.log` | Gibt es fehlgeschlagene SSH-Logins, von wo? | Kibana: Filter auf „Failed password", Gruppierung nach Quelladresse |
| LM1, LM2 | journald, `sshd` | Wer hat sich angemeldet, wer ist gescheitert? | wie Kali |
| Zeiterfassung | gunicorn-Zugriffslog der Pods (Docker-Logs) | Welche Anfragen scheitern mit 4xx/5xx? | Kibana: Filter auf Statuscode |
| Zeiterfassung | Korrekturen durch Admins (append-only in `times.jsonl`) | Wer hat wann was geändert? | bleibt in der Anwendung, nicht im Logstack |

### Bewusst nicht überwacht

| Objekt | Grund |
|---|---|
| Firewall `if229-vmLF1` | Appliance der Schulinfrastruktur ohne Zugriff auf Metriken. Ihr Ausfall zeigt sich indirekt, weil LM2, KL1 und KL2 nicht mehr erreichbar sind |

## Metriken oder Logs?

Metriken sind Zahlen im Zeitverlauf (CPU 80 %, RAM 50 %) und gehören zu Prometheus
und Grafana. Logs sind einzelne Ereignisse („Failed SSHD login from xyz") und
gehören zum ELK-Stack. Die Zeiterfassung braucht beides: Metriken für das SLO,
Logs für die Fehlersuche.

## Alarmierung

| Stufe | Bedeutung | Reaktion |
|---|---|---|
| critical | Dienst oder Messung fällt aus (`LM2NodeDown`) | sofort prüfen, Runbook öffnen |
| warning | Ressource wird knapp, Dienst läuft noch | am selben Arbeitstag prüfen |

Jeder Alert trägt Host, Umgebung, Severity und Team (`platform`) sowie einen Link
auf sein Runbook. Die Wartezeit (`for:`) verhindert Meldungen bei kurzen Spitzen.
Ablauf: Normal → Pending → Firing → Resolved, am Beispiel `LM2NodeDown`
belegt in `nachweis.md`. Als Empfänger ist Alertmanager mit E-Mail oder Chat
vorgesehen. Bis dahin zeigt Prometheus die Alarme unter `/alerts`.

## Zugriff

Grafana, Prometheus und Kibana sind nur aus dem internen Netz erreichbar. Von aussen
ist ausschliesslich die Zeiterfassung auf TCP 443 offen. Das Grafana-Passwort ist das
Schulungspasswort und muss vor einem Einsatz ausserhalb der Schule ersetzt werden.

## Reihenfolge der nächsten Schritte

1. `/metrics` in die Anwendung einbauen (Anfragen, Fehler, Latenz-Histogramm), danach Scrape-Job und die zwei Alert-Regeln ergänzen.
2. Alertmanager anbinden und einen Alarm an das Betriebsteam zustellen (AP 8).
3. Node Exporter auf Kali, danach den ELK-Stack mit Filebeat aufsetzen.
