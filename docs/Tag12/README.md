# Tag 12 — Alarme in Mattermost (27.11.2026)

Grafana und Kibana melden Alarme in Mattermost (LM2, Team `brandstifter`, Kanal `alerts`).
Folien: `SAII_Tag12_final.pdf`. Abgabe im Teams-Ordner `Tag12`: Screenshots, Konfiguration ohne Secrets, Funktionstest.

| Datei / Ordner | Inhalt |
|---|---|
| [`lm1-monitoring/grafana/provisioning/alerting/mattermost.yaml`](lm1-monitoring/grafana/provisioning/alerting/mattermost.yaml) | Grafana Contact Point und Notification Policy |
| [`lm1-monitoring/grafana/provisioning/alerting/usecases.yaml`](lm1-monitoring/grafana/provisioning/alerting/usecases.yaml) | Grafana Alert Rules UC1 und UC2 |
| [`lm1-monitoring/docker-compose.yml`](lm1-monitoring/docker-compose.yml) | Monitoring-Stack LM1, neu mit Secret-Mount für Grafana |
| [`lm2-elk/compose.yaml`](lm2-elk/compose.yaml) | ELK-Stack LM2, neu mit Encryption Key für Kibana, Weiterleiter und Filebeat-Hostname |
| [`lm2-elk/kibana-alerting.sh`](lm2-elk/kibana-alerting.sh) | legt Kibana-Connector und Rules (SSH, UC4) an, wiederholbar |
| [`lm2-elk/forwarder/mm-forwarder.py`](lm2-elk/forwarder/mm-forwarder.py) | Weiterleiter Index `saii-alerts` → Mattermost |
| [`runbooks.md`](runbooks.md) | Runbooks zu allen Alarmen (Prüfschritte, Massnahme, Erfolgskriterium) |
| [`incident-report.md`](incident-report.md) | Incident Report mit Zeitlinie zum kontrollierten Ausfall |

## Alarmwege

```
Grafana:  Prometheus ─► Alert Rule (Pending → Firing) ─► Notification Policy (environment=dmz, team=saii)
                       ─► Contact Point «Mattermost alerts» ─► Incoming Webhook «Grafana» ─► #alerts
Kibana:   Filebeat ─► Logstash ─► Elasticsearch ─► Kibana Rule (jede Minute)
                       ─► Index-Connector ─► Index saii-alerts ─► saii-mm-forwarder ─► Webhook «Kibana» ─► #alerts
Tag 10:   Prometheus-Regeln ─► Alertmanager ─► Webhook «Alertmanager» ─► #alerts
```

## Kontroll- und Abgabecheckliste

| Prüfpunkt (Folien) | Stand | Nachweis |
|---|---|---|
| Mattermost auf LM2 mit PostgreSQL und Volumes | ✅ seit Tag 11 | `saii-mattermost` 12.1.0 und `saii-mm-postgres` healthy, Volumes `saii-mm_*` |
| Admin, Team, Kanal «alerts» | ✅ | Team `brandstifter`, Kanal `alerts` (Folie: Team «SAII», bei uns der Gruppenname) |
| Incoming Webhook geschützt | ✅ | drei Webhooks (Alertmanager, Grafana, Kibana), alle auf `alerts` beschränkt. URLs nur in `secrets/`-Dateien auf LM1/LM2 (`.gitignore`) |
| Testnachricht | ✅ | 15:44:26 «🧪 Connector-Test Kibana → Mattermost» |
| Grafana Contact Point | ✅ | «Mattermost alerts», Resolved aktiviert |
| Notification Policy | ✅ | Matcher `environment=dmz`, `team=saii` · Group by alertname, service, instance · 30 s / 5 min / 4 h · Default Policy als Auffangnetz auf denselben Kanal |
| Service down → Firing → Recovery → Resolved | ✅ | Stop 15:38:33 · FIRING 15:44:30 · Start 15:47:15 · RESOLVED 15:49:30 → [`incident-report.md`](incident-report.md) |
| Kibana Rule ≥ 3 SSH-Fehlversuche in 5 min | ✅ | Rule «SSH: mind. 3 fehlgeschlagene Logins in 5 Min», gruppiert nach `source.ip` |
| Nachricht mit Host, Benutzer, Quell-IP, Zeit, Runbook | ✅ | Tabelle pro Fehlversuch und Links zu Discover und Runbook |
| Fehlversuche kontrolliert auslösen | ✅ | 15:44:48–55 vier Logins `angreifer@192.168.120.60` von LM1 · FIRING 15:45:26 · RESOLVED 15:50:26 |
| Screenshots für Teams | ✅ | siehe Abschnitt «Screenshots» |

## Screenshots

### Mattermost: Kanal «alerts»
Connector-Test, FIRING und RESOLVED von Grafana (UC1) und Kibana (SSH), dazu die Meldungen des Alertmanagers (Tag 10).
Die Grafana-Nachrichten zeigen noch rohe `|`-Zeichen: Mattermost stellt Markdown-Tabellen in Anhängen (Slack-Format)
nicht dar. Seit 16:16 schickt Grafana einfache Zeilen statt einer Tabelle.

![Mattermost Kanal alerts](../bilder/tag12-mattermost-alerts.png)

### Grafana: Contact Point
«Mattermost alerts» vom Typ Slack, provisioniert und von zwei Policies verwendet.

![Grafana Contact Point](../bilder/tag12-grafana-contactpoint.png)

### Grafana: Notification Policy
Default Policy als Auffangnetz, Child Policy mit `environment=dmz` und `team=saii`, gruppiert nach alertname, service, instance, 30 s / 5 min / 4 h.

![Grafana Notification Policy](../bilder/tag12-grafana-policy.png)

### Grafana: Verlauf der Regel UC1
Pending 15:39:00 → Alerting 15:44:00 → Normal 15:47:30 während des kontrollierten Ausfalls.

![Grafana UC1 History](../bilder/tag12-grafana-uc1-history.png)

### Kibana: Rule SSH-Fehlversuche
Elasticsearch-Query auf `logs-*`, jede Minute, Actions «Mattermost alerts» bei Statuswechsel (Firing und Recovered).

![Kibana Rule SSH](../bilder/tag12-kibana-rule-ssh.png)

### Kibana: Rule UC4 abgelehnte Zugriffe
Elasticsearch-Query auf `logs-zeiterfassung-*` nach Status 401, 403 und 409.

![Kibana Rule UC4](../bilder/tag12-kibana-rule-uc4.png)

## Entscheidungen

| Entscheidung | Grund |
|---|---|
| Grafana-Integration **Slack** statt Webhook | Der Grafana-Typ «Webhook» schickt ein eigenes JSON ohne Feld `text`, Mattermost lehnt das ab. Mattermost versteht das Slack-Format. |
| Grafana-Konfiguration als **Provisioning-Dateien** | wiederholbar und im Repo prüfbar. Die Webhook-URL liest Grafana mit `$__file{/etc/grafana/secrets/mattermost_webhook}`. |
| Kibana **Index-Connector + Weiterleiter** statt Webhook-Connector | Der Webhook-Connector braucht eine kostenpflichtige Elastic-Lizenz («Action type .webhook is disabled because your basic license does not support it»). Eine 30-Tage-Testlizenz hätte nach Ablauf die Alarme stillgelegt. |
| `XPACK_ENCRYPTEDSAVEDOBJECTS_ENCRYPTIONKEY` | Ohne diesen Schlüssel kann Kibana keine Connectors speichern (Fehler 500). Der Schlüssel steht nur in `.env` auf LM2. |
| Ein Webhook pro Absender | Bei einem Leck lässt sich ein Webhook allein sperren. In Mattermost sieht man, wer gesendet hat. |
| Rules gruppiert nach `source.ip` | Use Case 4 und SSH verlangen die Zählung pro Quelle (White-Box-Test T 4.3). |

## Use Cases (Stand)

| UC | Wo | Stand |
|---|---|---|
| UC1 Zeiterfassung nicht erreichbar | Grafana `usecases.yaml` | ✅ getestet (Incident Report) |
| UC2 VM-Speicher LM2 | Grafana `usecases.yaml` | ✅ Regel aktiv, Test mit `fallocate` offen |
| UC3 Pod-Ausfall in ze-prod | — | ❌ offen: Auf LM2 läuft die App als Docker-Container, nicht in k3s. Es gibt kein `kube_deployment_status_replicas_ready`. |
| UC4 abgelehnte Zugriffe | Kibana-Rule | ✅ Regel aktiv, Test (T 4.1–4.3) offen |
| UC5 Fehlerrate 5xx | — | ❌ offen: Die App hat kein `/metrics`. Möglich wäre eine Kibana-Rule auf `http.response.status_code >= 500`, allerdings nur als Anzahl, nicht als Anteil. |

## Betrieb

```bash
# LM1: Grafana-Alerting neu einlesen (nach Änderungen an provisioning/alerting/)
cd ~/monitoring && sudo docker compose restart grafana

# LM2: Kibana-Connector und Rules neu anlegen
cd ~/elk-stack && bash kibana-alerting.sh

# LM2: Weiterleiter prüfen
sudo docker logs --tail 20 saii-mm-forwarder
```

## Sicherheit und Grenzen
- Kibana hat keine Anmeldung (`xpack.security.enabled: false`, siehe Tag 11). Wer Kibana im Tailnet erreicht, kann Rules ändern. Die Webhook-URL kennt Kibana nicht, nur der Weiterleiter.
- Das Grafana-Admin-Passwort steht seit Tag 10 im Klartext in `docker-compose.yml` (Demo-Passwort). Für den echten Betrieb gehört es in eine `.env`.
- Grafana und Kibana nennen in den Nachrichten die Zeit in **UTC**.
- Für denselben Ausfall melden sich Grafana (UC1, 5 min) und der Alertmanager (Tag 10, 1 min). Siehe Verbesserung im Incident Report.
