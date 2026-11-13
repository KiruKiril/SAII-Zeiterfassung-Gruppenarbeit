# Nachweis Tag 10 — Monitoring auf LM2

Umgebung: Ubuntu-VM `li264-vmlm1` (Schul-Tailnet, per Node Sharing erreichbar),
Docker 29.1.3 und Compose 2.40.3 aus den Ubuntu-Paketen. Stack aus
[`lm2-monitoring/`](lm2-monitoring/), gestartet mit `docker compose up -d`.

Die Ports 3000, 9090 und 9100 sind in der VM-Kopie des Compose-Files an die
Tailscale-IP gebunden (`100.67.246.61:<port>`), nicht an alle Schnittstellen.
Das Grafana-Passwort ist noch das Schulungspasswort, deshalb darf Grafana nicht
im Schulnetz offen stehen.

## Target UP

Prometheus-Abfrage vom Homeserver aus über das Tailnet: beide Jobs `up`
(`lm2-node` → `node-exporter:9100`, `prometheus` → `prometheus:9090`).

![Targets](bilder/prometheus-targets.png)

## Dashboard

RAM-Auslastung, RAM-Verlauf, Target, RAM total und verfügbar (aus dem Demo-Stack)
sowie neu CPU-Auslastung, CPU-Verlauf und Festplatte `/`. Die Lücke im Verlauf
zwischen 14:39 und 14:41 stammt vom Alert-Test unten.

![Dashboard](bilder/grafana-dashboard.png)

## Alert-Regeln

| Regel | Bedingung | Wartezeit | Severity |
|---|---|---|---|
| `LM2NodeDown` | `up{job="lm2-node"} == 0` | 1 min | critical |
| `LM2HighMemoryUsage` | RAM-Auslastung > 85 % | 5 min | warning |
| `LM2HighCpuUsage` (neu) | CPU-Auslastung > 85 % | 5 min | warning |
| `LM2DiskAlmostFull` (neu) | Belegung von `/` > 85 % | 10 min | warning |

Alle vier laufen mit Health `ok`, jede verweist auf ihr Runbook in
[`runbooks.md`](runbooks.md).

![Alerts](bilder/prometheus-alerts.png)

## Alert ausgelöst und behoben (`LM2NodeDown`)

`docker compose stop node-exporter` um 14:39:00, Abfrage der Regel alle 20 Sekunden,
danach `docker compose start node-exporter`:

| Uhrzeit | Zustand der Regel | `up` |
|---|---|---|
| 14:39:00 | inactive | 1 |
| 14:39:21 | **pending** | 0 |
| 14:40:01 | pending | 0 |
| 14:40:21 | **firing** | 0 |
| 14:41:22 | firing | 0 |
| 14:41:38 | **inactive** (Node Exporter wieder gestartet) | 1 |

Damit ist der Lebenszyklus Normal → Pending → Firing → Resolved gezeigt, und die
Wartezeit von einer Minute wirkt wie geplant.

Nicht ausgelöst wurden die CPU- und die Festplatten-Regel. Ihre Ausdrücke
werden ausgewertet (Health `ok`), liegen aber unter dem Schwellwert.
Eine Benachrichtigung an eine Person (Alertmanager, E-Mail) gibt es noch nicht,
das gehört zu AP 8.
