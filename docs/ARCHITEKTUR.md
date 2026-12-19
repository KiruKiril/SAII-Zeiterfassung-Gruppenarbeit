# Architektur und Ports

Kapitel «Architektur» der Abgabe (Checkliste Punkt 2). Stand 19.12.2026, live erhoben auf LM1/LM2 (`docker ps`, `ss -tlnp`).
Sicherheitssicht derselben Ports (Anmeldung, Erreichbarkeit): [SECURITY.md](SECURITY.md#netz).
Die k3s-Variante der App (Kursziel Kubernetes, `k8s/`) beschreibt das [README](../README.md).

## Netzwerk- und Architekturplan

```mermaid
flowchart TB
  subgraph INET["Internet"]
    U["Mitarbeitende<br/>Browser"]
    GH["GitHub<br/>Repo + Actions"]
    REG["ghcr.io<br/>Image zeiterfassung"]
    FUN["Tailscale Funnel<br/>https://li264-vmlm2…ts.net"]
  end

  subgraph SL["Smartlearn-Umgebung der Schule · IPFire trennt LAN und DMZ"]
    direction LR
    subgraph LAN["LAN 192.168.110.0/24"]
      subgraph LM1["LM1 · li264-vmLM1 · 192.168.110.60"]
        PROM["Prometheus :9090"]
        BB["Blackbox"]
        GRAF["Grafana :3000<br/>UC1 UC2 UC3"]
        AM["Alertmanager"]
        NE1["Node Exporter :9100"]
        BK1["backup-holen.sh<br/>~/saii-backup-lm2"]
      end
    end
    subgraph DMZ["DMZ 192.168.120.0/24"]
      subgraph LM2["LM2 · li264-vmLM2 · 192.168.120.60"]
        ZE["Zeiterfassung :8080<br/>Volume zeiterfassung-data"]
        MM["Mattermost :8065<br/>Kanal alerts"]
        PG["PostgreSQL"]
        FB["Filebeat"]
        LS["Logstash :5044"]
        ES["Elasticsearch<br/>127.0.0.1:9200"]
        KIB["Kibana :5601<br/>SSH UC4 UC5"]
        FWD["mm-forwarder"]
        NE2["Node Exporter :9100"]
        BK2["backup.sh<br/>~/saii-backup"]
      end
    end
  end

  U -->|HTTPS| FUN -->|HTTP 8080| ZE
  U -.->|im Schulnetz HTTP 8080| ZE
  GH -->|Tag v*: build, Trivy, push| REG
  REG -->|docker pull| ZE

  PROM -->|scrape 9100| NE2
  PROM --> NE1
  PROM --> BB
  BB -->|/ready /health| ZE
  BB -->|ping| MM
  BB -->|status| KIB
  PROM --> GRAF
  PROM --> AM
  GRAF -->|Webhook| MM
  AM -->|Webhook| MM

  ZE -->|Container-Logs| FB
  FB --> LS --> ES --> KIB
  KIB -->|Index saii-alerts| ES
  ES --> FWD -->|Webhook| MM
  MM --- PG

  BK2 -->|stündlich :17| BK2
  BK1 -->|SSH 22, eingeschränkter Schlüssel| BK2
```

**Lesehilfe:** Durchgezogene Pfeile sind Datenflüsse im Betrieb. Alle Alarme enden im Mattermost-Kanal `alerts` auf LM2.
LM1 überwacht LM2 von aussen. Fällt LM2 aus, merkt LM1 das (Node Exporter, Blackbox). Die Meldung erreicht Mattermost
dann aber erst, wenn LM2 wieder läuft ([Runbook → Plattformdienst ausgefallen](RUNBOOK.md#plattformdienst-ausgefallen)).

## Datenflüsse

| # | Von → Nach | Protokoll / Port | Zweck |
|---|---|---|---|
| D1 | Browser → Funnel → LM2 Zeiterfassung | HTTPS 443 → HTTP 8080 | Ein- und Ausstempeln, Verwaltung |
| D2 | LM1 Prometheus → LM2 Node Exporter | HTTP 9100 | Host-Metriken von LM2 (CPU, RAM, Disk) |
| D3 | LM1 Blackbox → LM2 Zeiterfassung, Mattermost, Kibana | HTTP 8080, 8065, 5601 | Prüfung von aussen (UC1, UC3) |
| D4 | LM1 Grafana und Alertmanager → LM2 Mattermost | HTTP 8065, Webhook | Alarme UC1–UC3 und Host-Alarme |
| D5 | LM2 Filebeat → Logstash → Elasticsearch | intern im Docker-Netz | System-, Docker- und App-Logs |
| D6 | Kali-Hosts → LM2 Logstash | Beats 5044 (DMZ-Adresse) | Logs weiterer Hosts (Tag 11) |
| D7 | Kibana-Rule → Index `saii-alerts` → mm-forwarder → Mattermost | intern, Webhook | Alarme SSH, UC4, UC5 (Basic-Lizenz erlaubt keinen Webhook-Connector) |
| D8 | LM1 → LM2 | SSH 22, eingeschränkter Schlüssel | stündliche Sicherung abholen, Alarm `BackupVeraltet` |
| D9 | GitHub Actions → ghcr.io → LM2 | HTTPS | Image bauen, scannen, veröffentlichen, ziehen |
| D10 | Admin-Rechner → LM1/LM2 | SSH 22 (LAN oder Tailnet) | `deploy/deploy.sh`, Betrieb |

## Komponenten und Ports

| VM | Container | Image | Port Host → Container | Bindung | Zweck |
|---|---|---|---|---|---|
| LM1 | `saii-prometheus` | `prom/prometheus:v3.16.0` | 9090 → 9090 | alle | Metriken sammeln, Regeln `alerts.yml` |
| LM1 | `saii-grafana` | `grafana/grafana:13.3.1` | 3000 → 3000 | alle | Dashboard «LM2 Kundenmonitoring», Alert Rules UC1–UC3 |
| LM1 | `saii-alertmanager` | `prom/alertmanager:v0.35.0` | 9093 → 9093 | `127.0.0.1` | Prometheus-Alarme nach Mattermost |
| LM1 | `saii-blackbox` | `prom/blackbox-exporter:v0.29.1` | – (9115 nur intern) | – | HTTP-Prüfungen von aussen |
| LM1 | `saii-node-exporter` | `prom/node-exporter:v1.13.1` | 9100 → 9100 | alle | Metriken LM1, Backup-Metrik (Textfile) |
| LM2 | `saii-zeiterfassung` | `ghcr.io/kirukiril/zeiterfassung:1.4` (1.5 folgt) | 8080 → 8080 | alle | die Anwendung, Daten im Volume `saii-ze_zeiterfassung-data` |
| LM2 | `saii-mattermost` | `mattermost/mattermost-team-edition:12.1.0` | 8065 → 8065 | alle | Chat, Kanal `alerts` |
| LM2 | `saii-mm-postgres` | `postgres:17-alpine` | – (5432 nur intern) | – | Datenbank von Mattermost |
| LM2 | `saii-elasticsearch` | `elasticsearch:9.5.6` | 9200 → 9200 | `127.0.0.1` | Logs speichern und durchsuchen |
| LM2 | `saii-kibana` | `kibana:9.5.6` | 5601 → 5601 | alle | Discover, gespeicherte Suchen, Rules SSH/UC4/UC5 |
| LM2 | `saii-logstash` | `logstash:9.5.6` | 5044, 9600, 5000 | 5044 DMZ-Adresse, sonst `127.0.0.1` | Logs zerlegen, Index wählen |
| LM2 | `saii-filebeat` | `filebeat:9.5.6` | – | – | Logs von Host und Containern lesen |
| LM2 | `saii-mm-forwarder` | `python:3.13-alpine` | – | – | Kibana-Alarme an den Webhook weitergeben |
| LM2 | `saii-node-exporter` | `prom/node-exporter` (von Hand gestartet, Known Issue) | 9100 | DMZ-Adresse | Metriken LM2 |
| LM2 | Tailscale (Host) | – | 443 | Tailnet / Funnel | Zugriff von unseren Geräten, Zeiterfassung öffentlich |
| beide | sshd (Host) | – | 22 | alle | Betrieb, Deploy, Sicherung |

**Volumes mit Daten** (gesichert, siehe [Runbook → Backup](RUNBOOK.md#backup)): `saii-ze_zeiterfassung-data`,
`saii-mm_mattermost-data`, `saii-mm_mattermost-config`, PostgreSQL (als `pg_dump`).
Nicht gesichert: Elasticsearch, Prometheus- und Grafana-Daten (entstehen neu, Risiko R6).

## Konfiguration

| Was | Im Repo | Auf der VM |
|---|---|---|
| Compose-Dateien, Prometheus-Regeln, Grafana-Provisioning, Logstash-Pipeline, Kibana-Suchen | `deploy/lm1/`, `deploy/lm2/` | `~/saii-deploy/lm1`, `~/saii-deploy/lm2` |
| Adressen, Passwörter, Webhooks | nur `.env.example` | `.env`, `secrets/`, `generated/` |
| Einrichtung | `deploy/deploy.sh`, `deploy/*/setup.sh` | – |
| App und Image | `app/`, `.github/workflows/image.yml` | Image von ghcr.io |
