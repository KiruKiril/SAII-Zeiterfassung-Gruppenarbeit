# Tag 10 Demo: Prometheus und Grafana auf LM2

## Voraussetzungen

- Linux-LM2 mit Docker und Docker Compose v2
- Ports 3000, 9090 und 9100 im Kundennetz erreichbar
- Mindestens 2 GB freier Arbeitsspeicher

## Installation

```bash
cd tag10-demo
docker compose pull
docker compose up -d
docker compose ps
```

## Aufrufen

- Grafana: `http://<LM2-IP>:3000`
  - Benutzer: `admin`
  - Passwort: der Wert von `GRAFANA_ADMIN_PASSWORD`, der beim Start gesetzt wurde
- Prometheus Targets: `http://<LM2-IP>:9090/targets`
- Prometheus Alerts: `http://<LM2-IP>:9090/alerts`
- Node Exporter: `http://<LM2-IP>:9100/metrics`

Das vorgegebene Passwort dient nur der Schulungsumgebung und muss in einer echten Kundenumgebung ersetzt werden.

## Drei PromQL-Abfragen

Target erreichbar:

```promql
up{job="lm2-node"}
```

RAM-Auslastung in Prozent:

```promql
100 * (1 - node_memory_MemAvailable_bytes{job="lm2-node"} / node_memory_MemTotal_bytes{job="lm2-node"})
```

CPU-Auslastung aus einem Counter berechnen:

```promql
100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{job="lm2-node",mode="idle"}[5m])))
```

Beispiel für p95-Latenz von Prometheus-Anfragen:

```promql
histogram_quantile(0.95, sum by (le) (rate(prometheus_http_request_duration_seconds_bucket[5m])))
```

## Kurze Last-Demo

Dieser Befehl reserviert für zwei Minuten ungefähr 400 MB RAM in einem begrenzten Demo-Container:

```bash
docker run --rm --memory=512m python:3.12-alpine python -c "import time; x=bytearray(400*1024*1024); time.sleep(120)"
```

Danach im Grafana-Dashboard den Zeitraum `Last 15 minutes` beobachten. Für einen stärkeren sichtbaren Effekt kann der Befehl in einem zweiten Terminal nochmals gestartet werden. Vorher mit `free -h` prüfen, ob genügend RAM vorhanden ist.

## Fehlerbilder demonstrieren

Target fällt aus:

```bash
docker compose stop node-exporter
```

Nach ungefähr 15 Sekunden zeigt `up{job="lm2-node"}` den Wert `0`. Der Alert wechselt nach einer Minute von `Pending` zu `Firing`.

Target wiederherstellen:

```bash
docker compose start node-exporter
```

Prometheus bewertet den Alert danach wieder als inaktiv. Ein angebundener Alertmanager oder Grafana kann dazu eine `Resolved`-Meldung versenden.

## Beenden

Container stoppen, Messdaten behalten:

```bash
docker compose down
```

Container und gespeicherte Messdaten löschen:

```bash
docker compose down -v
```
