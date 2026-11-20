# Nachweis Tag 10 — Monitoring mit Prometheus und Grafana

Umgebung: Laborumgebung mit lan0 (192.168.110.0/24) und dmz0 (192.168.120.0/24), Firewall `if229-vmLF1` (IPFire).

| | |
|---|---|
| **LM1** `li264-vmLM1` (lan0, 192.168.110.60) | Monitoring: Prometheus und Grafana als Compose-Stack aus [`lm2-monitoring/`](lm2-monitoring/) |
| **LM2** `li264-vmLM2` (dmz0, 192.168.120.60) | überwachte Maschine: Node Exporter auf `:9100` (Job `lm2-node`) |

Versionen: Prometheus 3.16.0, Grafana 13.3.1, Node Exporter 1.13.1, Docker 29.1.3, Ubuntu 26.04 LTS.
Die Firewall lässt den Abruf von lan0 nach dmz0 auf Port 9100 durch (getestet: HTTP 200).
Der Node Exporter auf LM2 lauscht nur auf der DMZ-Adresse, Grafana und Prometheus nur auf der Verwaltungsadresse von LM1.
Das Grafana-Passwort ist das Schulungspasswort des Demo-Stacks.

## Targets

Prometheus (LM1) fragt drei Ziele ab, alle `UP`: `lm2-node` (`192.168.120.60:9100`, Host LM2),
`lm1-node` (LM1 selbst) und `prometheus`.

![Targets](bilder/prometheus-targets.png)

## Dashboard

«LM2 Kundenmonitoring» zeigt RAM-Auslastung, RAM-Verlauf, Target-Status, RAM total und verfügbar (aus dem Demo-Stack)
sowie neu CPU-Auslastung, CPU-Verlauf und die Festplatte `/`. Alle Panels fragen den Job `lm2-node` ab, also LM2.

![Dashboard](bilder/grafana-dashboard.png)

## RAM-Last erzeugt und beobachtet

Auf LM2 für gut 100 Sekunden rund 2 GB reserviert, in einem Container mit Speicherlimit
(Befehl aus dem Demo-README des Dozenten, mit 2 GB statt 400 MB, damit der Effekt sichtbar ist):

```bash
docker run --rm --memory=2200m python:3.12-alpine python -c "import time; x=bytearray(2000*1024*1024); x[::4096]=b'x'*len(x[::4096]); time.sleep(100)"
```

| Uhrzeit | RAM-Auslastung von LM2 laut Prometheus |
|---|---|
| 16:00:44 | 4,3 % (vorher) |
| 16:01:05 | 17,3 % (Last aktiv) |
| 16:02:25 | 17,3 % |
| 16:02:45 | 4,3 % (Container beendet) |
| 16:03:15 | 4,3 % (nachher) |

Der Verlauf zeigt den Sprung und die Rückkehr. Die Last blieb unter der Alert-Schwelle von 85 %, `LM2HighMemoryUsage` hat nicht ausgelöst.

![RAM-Last im Dashboard](bilder/grafana-ram-last.png)

## Alert-Regeln

| Regel | Bedingung | Wartezeit | Severity |
|---|---|---|---|
| `LM2NodeDown` | `up{job="lm2-node"} == 0` | 1 min | critical |
| `LM2HighMemoryUsage` | RAM-Auslastung > 85 % | 5 min | warning |
| `LM2HighCpuUsage` (neu) | CPU-Auslastung > 85 % | 5 min | warning |
| `LM2DiskAlmostFull` (neu) | Belegung von `/` > 85 % | 10 min | warning |

Alle vier laufen mit Health `ok`, jede verweist auf ihr Runbook in [`runbooks.md`](runbooks.md).

## Alert ausgelöst und behoben (`LM2NodeDown`)

`docker stop saii-node-exporter` auf LM2 um 16:03:21, Abfrage der Regel auf LM1 alle 20 Sekunden,
danach `docker start saii-node-exporter` um 16:05:42:

| Uhrzeit | Zustand der Regel | `up` |
|---|---|---|
| 16:03:20 | inactive | 1 |
| 16:03:41 | **pending** | 0 |
| 16:04:21 | pending | 0 |
| 16:04:41 | **firing** | 0 |
| 16:05:41 | firing | 0 |
| 16:05:57 | **inactive** (Node Exporter wieder gestartet) | 1 |

Damit ist der Lebenszyklus Normal → Pending → Firing → Resolved gezeigt, und die Wartezeit von einer Minute wirkt wie geplant.

Nicht ausgelöst wurden die CPU- und die Festplatten-Regel. Ihre Ausdrücke werden ausgewertet (Health `ok`), liegen aber unter dem Schwellwert.
Eine Benachrichtigung an eine Person (Alertmanager, Mattermost) gibt es noch nicht.
