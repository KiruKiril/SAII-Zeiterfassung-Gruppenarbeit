# Inbetriebnahme LM1 und LM2

Dieser Ordner ist der **aktuelle Betriebsstand**. Die Ordner `docs/Tag10–12/` sind die Nachweise der Kurstage und bleiben unverändert.

| VM | Rolle | Dienste |
|---|---|---|
| **LM2** (DMZ, z. B. `192.168.120.60`) | Kundensystem | Zeiterfassung `:8080`, Mattermost `:8065`, Node Exporter `:9100`, ELK (Kibana `:5601`, Logstash `:5044`), Weiterleiter Kibana → Mattermost |
| **LM1** (LAN, Verwaltung) | Monitoring-Zentrale | Prometheus `:9090`, Grafana `:3000`, Alertmanager, Blackbox, Node Exporter |

## Schnellstart: eigene Umgebung aufbauen

Für alle im Team, die die Plattform in ihrer eigenen Smartlearn-Umgebung nachbauen. Dauert rund 30 Minuten, das meiste davon sind Downloads.

**1. VMs starten.** In Smartlearn die Lernumgebung «Projekt SAII HS2026» öffnen und starten. LM1 (`li264-vmLM1`) und LM2 (`li264-vmLM2`) müssen laufen.

**2. Zugang vom eigenen Rechner einrichten** (einmalig). In der VMware-Konsole **jeder** der beiden VMs:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

Den angezeigten Link öffnen und mit dem eigenen Tailscale-Konto anmelden. Dann auf dem eigenen Rechner (ebenfalls mit Tailscale):

```bash
ssh-copy-id vmadmin@li264-vmlm1
ssh-copy-id vmadmin@li264-vmlm2
```

Dabei einmal das VM-Passwort eingeben. Danach in `~/.ssh/config` eintragen:

```
Host vmlm1
  HostName li264-vmlm1
  User vmadmin
Host vmlm2
  HostName li264-vmlm2
  User vmadmin
```

Test: `ssh vmlm1 hostname` antwortet ohne Passwort mit `li264-vmLM1`.

**3. Alles einrichten.** Im geklonten Repo:

```bash
./deploy/deploy.sh vmlm1 vmlm2 --yes
```

Docker installiert das Skript selbst, falls es fehlt. Die Vorgaben (`LM1_IP=192.168.110.60`, `LM2_IP=192.168.120.60`) passen auf die Kurs-VMs.
Passwörter und Webhooks werden neu erzeugt und bleiben auf den VMs. Ohne `--yes` legt das Skript nur die `.env` auf beiden VMs an und hält zum Prüfen an.

**4. Abnahme.** Den [Abnahmetest](#abnahmetest) durchgehen. Das Admin-Passwort der Zeiterfassung steht auf LM2: `cat ~/saii-deploy/lm2/secrets/ze_admin_password`.

Tailscale dient hier nur dem Zugang vom eigenen Rechner. Die Plattform selbst braucht es nicht (siehe [Zugriff](#zugriff)).

## Voraussetzungen

- Ubuntu mit `apt`. Docker, Compose-Plugin, `python3` und `curl` installiert `setup.sh` bei Bedarf selbst. Der Benutzer darf `sudo` ohne Passwort (auf den Kurs-VMs so eingerichtet).
- LM2 mit mindestens 4 GB RAM (Elasticsearch braucht 1 GB Heap).
- Firewall (IPFire): LM1 → LM2 auf den Ports 8080, 9100 und 8065 (Prometheus, Blackbox und Alarme nach Mattermost).
  Von aussen (wan0) **keine** Weiterleitung auf 5601 (Kibana hat keine Anmeldung) und 9200.
- Tailscale ist optional (Zugriff von eigenen Geräten, Funnel für die Zeiterfassung).
- Zugang zu `ghcr.io/kirukiril/zeiterfassung` und Docker Hub/`docker.elastic.co`.
- Admin-Rechner mit SSH-Zugang zu beiden VMs (Schlüssel, kein Passwort-Prompt), z. B. Einträge `vmlm1` und `vmlm2` in `~/.ssh/config`.

## Inbetriebnahme in 3 Schritten

```bash
./deploy/deploy.sh vmlm1 vmlm2
```
Beim ersten Lauf legt das Skript auf jeder VM `~/saii-deploy/lm*/.env` aus der Vorlage an und hält an.

**Adressen prüfen**: `LM2_IP` in `~/saii-deploy/lm2/.env`, `LM1_IP` und `LM2_IP` in `~/saii-deploy/lm1/.env`. Keine Tailscale-Adressen eintragen.
Passwörter leer lassen, das Skript erzeugt sie.

```bash
./deploy/deploy.sh vmlm1 vmlm2 --yes
```

Das Skript erledigt der Reihe nach:

1. Dateien nach `~/saii-deploy` auf beide VMs kopieren. `.env` und `secrets/` werden nie überschrieben.
2. **LM2**: Zufallspasswörter erzeugen, Admin der Zeiterfassung anlegen (Passwort in `secrets/ze_admin_password`), Zeiterfassung, Node Exporter und Mattermost starten.
   Danach per `mmctl` Admin, Team, Kanal und die drei Webhooks (Alertmanager, Grafana, Kibana) anlegen.
   Zum Schluss ELK starten, Data View, gespeicherte Suchen und Dashboard importieren, Kibana-Connector und Rules anlegen.
   Dabei geht eine Testnachricht nach Mattermost.
3. Die Webhook-Dateien von LM2 nach LM1 kopieren. Die URLs laufen nur durch die SSH-Pipe und werden nie angezeigt.
4. **LM1**: Konfiguration mit den Adressen erzeugen (`generated/`), Monitoring-Stack starten, Prometheus-Ziele und Grafana-Regeln prüfen.

Jede VM lässt sich auch einzeln einrichten: `~/saii-deploy/lm2/setup.sh --yes`, danach `~/saii-deploy/lm1/setup.sh --yes`.
Alle Schritte sind wiederholbar: Bestehendes bleibt, Daten-Volumes werden nie gelöscht.

## Zugriff

Alles läuft **ohne Tailscale**: Die VMs reden über LAN, Firewall und DMZ miteinander, und im Schulnetz sind die Dienste
unter den LAN-/DMZ-Adressen erreichbar. Tailscale ist nur ein **Zusatz**, damit wir von unseren eigenen Geräten zugreifen können.
Fällt Tailscale aus, laufen Überwachung und Alarme weiter.

| Dienst | Im Schulnetz (LAN/DMZ) | Von unseren Geräten (Tailscale) |
|---|---|---|
| Grafana | <http://192.168.110.60:3000> | <http://100.91.131.48:3000> |
| Prometheus | <http://192.168.110.60:9090> | <http://100.91.131.48:9090> |
| Kibana | <http://192.168.120.60:5601> | <http://100.83.113.67:5601> |
| Mattermost | <http://192.168.120.60:8065> | <http://100.83.113.67:8065> |
| Zeiterfassung | <http://192.168.120.60:8080> | <https://li264-vmlm2.tail4f14cb.ts.net> (Funnel, auch ohne Tailscale-Client) |

Die Links in den Alarmnachrichten zeigen auf die Adressen im Schulnetz.
Der Funnel ist auf LM2 eingerichtet (`sudo tailscale funnel status`, Ziel `http://192.168.120.60:8080`) und bleibt über Neustarts bestehen.

## Abnahmetest

| # | Prüfung | Erwartet |
|---|---|---|
| 1 | `curl http://<LM2_IP>:8080/ready` | HTTP 200 |
| 2 | Login Zeiterfassung mit `admin` und dem Passwort aus `secrets/ze_admin_password` | Startseite, Admin-Menü |
| 3 | Mattermost, Kanal `alerts` | «🧪 Connector-Test Kibana → Mattermost» |
| 4 | Prometheus → Status → Targets | `lm2-node`, `lm1-node`, `zeiterfassung-ready`, `lm2-dienste` (3 Ziele), `prometheus` alle UP |
| 5 | Grafana → Alerting → Alert rules | UC1, UC2 und UC3 im Ordner SAII, Status Normal |
| 6 | Kibana → Discover, Data View `logs-*` | aktuelle Logs von LM2 und der Zeiterfassung |
| 7 | Ausfalltest: `sudo docker stop saii-zeiterfassung`, nach ~6 min `sudo docker start saii-zeiterfassung` | FIRING und RESOLVED von Grafana in `alerts` ([Incident Report](../docs/Tag12/incident-report.md)) |
| 8 | 4 falsche SSH-Logins auf LM2 | FIRING «SSH-Login-Fehlversuche» von Kibana, nach 5 min RESOLVED |
| 9 | Auf LM1: `ls ~/saii-backup-lm2/` und `crontab -l` | mindestens eine `<zeit>.tar`, Einträge für `backup-holen.sh` (LM1) und `backup.sh` (LM2) |
| 10 | Kibana → Stack Management → Rules | SSH, UC4 und UC5 mit Tag `tag12`, aktiv |

## Wo liegt was

| Pfad (auf der VM unter `~/saii-deploy/`) | Inhalt | im Repo |
|---|---|---|
| `lm*/.env` | Adressen und Passwörter | nein |
| `lm2/secrets/webhook_*`, `lm1/secrets/webhook_*` | Mattermost-Webhook-URLs | nein |
| `lm2/secrets/ze_admin_password` | Startpasswort Admin der Zeiterfassung | nein |
| `~/saii-backup/` (LM2), `~/saii-backup-lm2/` (LM1) | Sicherungen, siehe [Runbook](../docs/RUNBOOK.md#backup) | nein |
| `~/.ssh/saii_backup` (LM1) | Schlüssel, der auf LM2 nur die neueste Sicherung lesen darf | nein |
| `lm1/generated/` | Prometheus- und Grafana-Konfiguration mit Adressen, aus `lm1/templates/` | nein |
| alles andere | Compose-Dateien, Konfiguration, Skripte | ja |

Passwörter nachschlagen: `grep MM_ADMIN_PASSWORD ~/saii-deploy/lm2/.env` (nicht in Screenshots oder Videos zeigen).

## Bestehende Umgebung übernehmen

Die Compose-Projekte haben dieselben Namen wie die erste Installation (`saii-ze`, `saii-mm`, `saii-elk`, `monitoring`).
Damit gelten die bestehenden Volumes mit Daten weiter. Vorher die alten Werte übernehmen, sonst passen die Passwörter nicht zu den Daten.
Bei leerem `POSTGRES_PASSWORD` und vorhandener Datenbank bricht `setup.sh` deshalb ab.

| Alt | Neu |
|---|---|
| LM2 `~/zeiterfassung-lm2/.env`: `SECRET_KEY`, `ZE_USERS` | `~/saii-deploy/lm2/.env` |
| LM2 `~/mattermost/.env`: `POSTGRES_PASSWORD`, Admin-Passwort | `~/saii-deploy/lm2/.env` (`POSTGRES_PASSWORD`, `MM_ADMIN_PASSWORD`) |
| LM2 `~/elk-stack/.env`: `KIBANA_ENCRYPTION_KEY`, `KIBANA_BIND` | `~/saii-deploy/lm2/.env` |
| LM2 `~/elk-stack/secrets/mattermost_webhook` | `~/saii-deploy/lm2/secrets/webhook_kibana` |
| LM1 `~/monitoring/grafana/secrets/mattermost_webhook` | `~/saii-deploy/lm2/secrets/webhook_grafana` |
| LM1 `~/monitoring/alertmanager/secrets/mattermost_webhook` | `~/saii-deploy/lm2/secrets/webhook_alertmanager` |
| Grafana-Demo-Passwort (stand im Compose) | `GRAFANA_ADMIN_PASSWORD` in `~/saii-deploy/lm1/.env` |

Fehlt eine Webhook-Datei, legt `setup.sh` den Webhook neu an oder verwendet einen bestehenden mit demselben Namen.

## Grenzen

- Kibana und Elasticsearch haben keine Anmeldung (Basic-Lizenz, `xpack.security` aus). Kibana lauscht auf allen Schnittstellen von LM2; die IPFire darf Port 5601 nur aus dem LAN zulassen. Elasticsearch lauscht nur auf `127.0.0.1`.
- Die Filebeat-Agenten auf den Kali-Hosts gehören nicht dazu, siehe `docs/Tag11/kali-agents/`.
- Die Prometheus-Regel `ZeiterfassungNichtBereit` (Tag 10) und die Grafana-Regel UC1 melden denselben Ausfall doppelt (bekannt, siehe Incident Report).
