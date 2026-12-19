# Tag 10 — Monitoring mit Prometheus und Grafana (13.11.2026)

Unterlagen und Zusammenfassung des Unterrichts. Die Folien liegen als
[`SAII_Tag10_Folien.pdf`](SAII_Tag10_Folien.pdf), der Demo-Stack des Dozenten
unverändert unter [`demo-stack/`](demo-stack/) (Anleitung dort in der `README.md`).

## Kernaussagen

- **Betriebsziel → Metrik → PromQL → Dashboard → Alert.** Ein Messwert hat nur
  Nutzen, wenn er eine Betriebsfrage beantwortet und zu einer Handlung führt.
- **Node Exporter** liefert Systemwerte von LM2 (`:9100/metrics`), **Prometheus**
  holt sie alle 15 s und speichert Zeitreihen (`:9090`), **Grafana** stellt sie
  dar (`:3000`).
- **Metriktypen:** Gauge (steigt und sinkt, z. B. RAM), Counter (zählt aufwärts,
  dann `rate()`), Histogramm (Buckets, dann `histogram_quantile()` für p90/p95).
- **PromQL** besteht aus Metrikname, Label-Filter, Zeitfenster und Funktion:
  `node_memory_MemAvailable_bytes{job="lm2-node"}`.
- **SLI** misst den Service, **SLO** setzt das Ziel. Es muss für Nutzer relevant
  und technisch messbar sein.
- **Alert** braucht Bedingung, Kontext (Host, Umgebung, Severity, Team) und
  Reaktion (Runbook). Die Pending-Zeit (`for:`) verhindert Meldungen bei kurzen
  Spitzen. Ablauf: Normal → Pending → Firing → Resolved.
- **Metriken vs. Logs:** Prometheus/Grafana für Zahlen (CPU 80 %, RAM 50 %),
  ELK (Filebeat → Logstash → Elasticsearch → Kibana) für Ereignisse
  („Failed SSHD login from xyz").

## Die drei wichtigsten PromQL-Abfragen

```promql
up{job="lm2-node"}
100 * (1 - node_memory_MemAvailable_bytes{job="lm2-node"} / node_memory_MemTotal_bytes{job="lm2-node"})
100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{job="lm2-node",mode="idle"}[5m])))
```

## SLO-Beispiel aus den Folien, passend zur Zeiterfassung

| | |
|---|---|
| Betriebsziel | Mitarbeitende können zuverlässig ein- und ausstempeln |
| SLI Verfügbarkeit | erfolgreiche Health-Prüfungen geteilt durch alle Prüfungen |
| SLO Verfügbarkeit | mindestens 99,5 % pro Kalendermonat |
| SLI Latenz | Dauer einer Stempelanfrage |
| SLO Latenz | 95 % der Anfragen innerhalb von 500 ms |

Die Zeiterfassung hat `/health` und `/ready` (Verfügbarkeits-SLI). Für die
Latenz fehlt noch ein `/metrics`-Endpunkt mit einem Histogramm.

## Umsetzung (Monitoring-Zentrale LM1, `li264-vmLM1`)

| Aufgabe | Stand | Nachweis |
|---|---|---|
| 1 Prometheus, Node Exporter, Grafana installieren | erledigt | [`nachweis.md`](nachweis.md) |
| 2 Target `lm2-node` UP | erledigt | `bilder/prometheus-targets.png` |
| 3 Dashboard RAM-Prozent und RAM-Verlauf | erledigt | `bilder/grafana-dashboard.png` |
| 4 CPU ins Dashboard, neue Alert-Regel | erledigt (`LM2HighCpuUsage`) | `lm2-monitoring/` |
| 5 Weitere Metrik (Festplatte), Alert-Regel, Runbook | erledigt (`LM2DiskAlmostFull`) | [`runbooks.md`](runbooks.md) |

Die erweiterte Fassung des Stacks liegt unter [`lm2-monitoring/`](lm2-monitoring/),
der Original-Stack des Dozenten bleibt unverändert in `demo-stack/`.

## Your turn (Folien 18 und 22)

1. Prometheus, Node Exporter und Grafana auf LM2 installieren
2. Target `lm2-node` als UP nachweisen
3. Dashboard mit RAM-Prozent und RAM-Verlauf
4. CPU ins Dashboard integrieren und eine neue Alert-Regel erstellen
5. Eine weitere Metrik ins Dashboard integrieren, Alert-Regel erstellen und kurzes Runbook definieren

Projektarbeit (Ende der Lektion), Abgabe in diesem Ordner:

| Auftrag | Abgabe |
|---|---|
| Architektur bzw. Netzwerkdiagramm erweitern | [`architektur.svg`](architektur.svg) ([PNG](bilder/architektur.png)) |
| Definieren, was überwacht wird (Kali, Webservice, …), Metriken und Logs | [`ueberwachungskonzept.md`](ueberwachungskonzept.md) |
| Container-Architektur entwerfen | [`container-architektur.svg`](container-architektur.svg) ([PNG](bilder/container-architektur.png)) |

Als Word zusammengefasst: [`Tag10_Projektarbeit_Brandstifter.docx`](Tag10_Projektarbeit_Brandstifter.docx). Die Umgebung hat die Zonen lan0 (LM1, KL1), dmz0 (LM2, KL2) und wan0 (Firewall if229-vmLF1).

![Architektur](bilder/architektur.png)

![Container-Architektur](bilder/container-architektur.png)

Bezug zum Ablauf: AP 7 (Monitoring) und AP 8 (Alarmierung) in
[`../Ablauf_Arbeitspakete.md`](../Ablauf_Arbeitspakete.md).

## Hinweis zu den Zugangsdaten

Das Grafana-Passwort stand ursprünglich als Schulungspasswort im Compose. Es ist entfernt:
Beim Start muss `GRAFANA_ADMIN_PASSWORD` gesetzt sein, z. B. `GRAFANA_ADMIN_PASSWORD=$(openssl rand -base64 18) docker compose up -d`.
Die gültige Umgebung steht in [`deploy/`](../../deploy/INBETRIEBNAHME.md), dort entsteht das Passwort zufällig.
