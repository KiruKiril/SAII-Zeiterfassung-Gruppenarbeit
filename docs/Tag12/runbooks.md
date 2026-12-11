# Runbooks Tag 12: Alarme in Mattermost

> **Nachweis-Stand des Kurstags.** Gültig ist das zusammengeführte [Platform-Runbook](../RUNBOOK.md); Pfade wie `~/zeiterfassung-lm2` oder `~/elk-stack` gelten seit dem 04.12.2026 nicht mehr (jetzt `~/saii-deploy`).

Jede Alarmnachricht in Mattermost (Team `brandstifter`, Kanal `alerts`) verlinkt auf einen Abschnitt hier.
Aufbau pro Runbook: **Prüfschritte → sichere Massnahme → Erfolgskriterium.**

| Absender in Mattermost | Weg | Konfiguration |
|---|---|---|
| **Grafana** | Prometheus → Grafana Alert Rule → Notification Policy → Contact Point → Mattermost | [`lm1-monitoring/grafana/provisioning/alerting/`](lm1-monitoring/grafana/provisioning/alerting/) |
| **Kibana** | Elasticsearch → Kibana Rule → Index-Connector → `saii-alerts` → Weiterleiter → Mattermost | [`lm2-elk/kibana-alerting.sh`](lm2-elk/kibana-alerting.sh), [`lm2-elk/forwarder/`](lm2-elk/forwarder/) |
| **Alertmanager** | Prometheus-Regeln von Tag 10 → Alertmanager → Mattermost | [`../Tag10/lm2-monitoring/`](../Tag10/lm2-monitoring/) |

Grafana: <http://100.91.131.48:3000> (Alerting → Alert rules, Ordner SAII) · Kibana: <http://100.83.113.67:5601> (Stack Management → Rules) · beide nur intern bzw. im Tailnet.

---

## UC1 Zeiterfassung nicht erreichbar
Grafana-Regel `UC1 Zeiterfassung nicht erreichbar` (critical): `probe_success` der Blackbox-Probe auf `/ready` ist seit 5 Minuten kleiner als 1.

**Prüfschritte**
1. In Grafana unter *Alerting → Alert rules* den Zustand ansehen (Pending/Firing) und im Dashboard „LM2 Kundenmonitoring“ den Verlauf prüfen.
2. Von LM1 aus: `curl -s -o /dev/null -w '%{http_code}\n' http://192.168.120.60:8080/ready`
3. Auf LM2: `sudo docker ps -a --filter name=saii-zeiterfassung` und `sudo docker logs --tail 50 saii-zeiterfassung`
4. In Kibana (Data View `logs-*`) im Zeitraum des Alarms nach `service.name: zeiterfassung` und nach `docker stop` im Index `logs-lm2-system-*` suchen: Wurde der Container gestoppt oder ist er abgestürzt?

**Sichere Massnahme**
- Gestoppt oder abgestürzt: `cd ~/zeiterfassung-lm2 && sudo docker compose up -d`
- Nie `docker compose down -v`: Die Buchungen liegen im Volume `saii-ze_zeiterfassung-data`.

**Erfolgskriterium:** `/ready` liefert 200, in Mattermost erscheint `✅ RESOLVED · UC1 Zeiterfassung nicht erreichbar`.

## UC2 VM-Speicher auf LM2 läuft voll
Grafana-Regel `UC2 VM-Speicher auf LM2 läuft voll` (warning): Belegung von `/` auf LM2 seit 10 Minuten über 85 %.

**Prüfschritte**
1. Gauge „LM2 Festplatte /“ in Grafana: aktueller Wert und Trend.
2. Auf LM2: `df -h /` und `sudo du -xh / --max-depth=2 2>/dev/null | sort -h | tail -15`
3. Docker-Anteil: `sudo docker system df`. Elasticsearch-Indizes: `curl -s 'localhost:9200/_cat/indices?v&s=store.size:desc' | head`

**Sichere Massnahme**
- Testdateien aus dem White-Box-Test (`fallocate`) löschen.
- Unbenutzte Images: `sudo docker image prune`. Alte Log-Indizes gezielt löschen, zum Beispiel `curl -X DELETE localhost:9200/logs-lm2-docker-2026.11.20`.
- Nicht löschen: Volumes der Zeiterfassung, von Mattermost (`saii-mm_*`) und von Elasticsearch.

**Erfolgskriterium:** Belegung unter 85 %, Mattermost zeigt `✅ RESOLVED · UC2`.

## SSH fehlgeschlagene Logins
Kibana-Regel `SSH: mind. 3 fehlgeschlagene Logins in 5 Min`: mindestens 3 Ereignisse mit `event.action: ssh-login` und `event.outcome: failure` von derselben Quell-IP in 5 Minuten (Indizes `logs-*`, also LM2 und später die Kali-Hosts).

**Prüfschritte**
1. In der Mattermost-Nachricht Host, Benutzer und Quell-IP lesen.
2. In Kibana Discover: `event.action: "ssh-login" and source.ip: "<IP>"`. Gab es danach ein `event.outcome: success`? Dann war der Angriff vielleicht erfolgreich.
3. Ist die Quell-IP bekannt? 192.168.110.60 = LM1, 192.168.110.x = lan0 (Kali-Clients).

**Sichere Massnahme**
- Bekannte Quelle (Test, vergessenes Passwort): Person informieren, dokumentieren.
- Unbekannte Quelle: an der Firewall die IP sperren. Bei `success` nach den Fehlversuchen: Passwort des Benutzers ändern und `last`/`journalctl -u ssh` prüfen.

**Erfolgskriterium:** Keine neuen Fehlversuche, nach 5 Minuten meldet Mattermost `✅ RESOLVED · SSH-Login-Fehlversuche`.

## UC4 Auffällig viele abgelehnte Zugriffe
Kibana-Regel `UC4: mind. 5 abgelehnte Zugriffe derselben IP in 10 Min`: mindestens 5 Antworten 401, 403 oder 409 der Zeiterfassung an dieselbe Quell-IP in 10 Minuten.

**Prüfschritte**
1. Quell-IP und Pfade aus der Mattermost-Nachricht lesen.
2. Kibana: `service.name: zeiterfassung and http.response.status_code >= 400 and source.ip: "<IP>"`
3. 409 auf `/aus` = Ausstempeln ohne Einstempeln (Bedienfehler). 401/403 gehäuft = Rateversuche.

**Sichere Massnahme**
- Bedienfehler: Benutzer anleiten.
- Rateversuche: IP an der Firewall sperren, betroffene Benutzer per Einmal-Passwort zurücksetzen (siehe `CLAUDE.md`).

**Erfolgskriterium:** Keine weiteren abgelehnten Anfragen, Mattermost meldet `✅ RESOLVED · UC4` nach 10 Minuten.

## Weiterleiter Kibana → Mattermost ausgefallen
Kein eigener Alarm. Symptom: Kibana zeigt eine Rule als *Active*, in Mattermost kommt aber nichts an.

1. `sudo docker logs --tail 20 saii-mm-forwarder` auf LM2.
2. Offene Alarme: `curl -s 'localhost:9200/saii-alerts/_search?q=NOT%20forwarded:true&size=5'`
3. Container starten: `cd ~/elk-stack && sudo docker compose up -d mm-forwarder`. Offene Alarme werden danach nachgeliefert.
