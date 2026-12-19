# Platform-Runbook Zeiterfassung (Smartlearn-Umgebung LM1/LM2)

Das ist das gültige Runbook für Betrieb und Störungen. Es fasst die Runbooks von Tag 10 und Tag 12 zusammen
und ergänzt Betrieb, Known Issues und Eskalation. Die Alarmnachrichten in Mattermost verlinken auf die Abschnitte
unter [Alarme](#alarme).

Aufbau pro Alarm: **Prüfschritte → sichere Massnahme → Erfolgskriterium.**
Goldene Regel: **Nie `docker compose down -v` und nie Volumes löschen.** Darin liegen die Buchungen,
die Mattermost-Datenbank und die Logs.

## Inhalt
- [Überblick](#überblick)
- [Zugriff](#zugriff)
- [Betrieb](#betrieb): Status, Start und Stopp, Update, Logs, Backup, Wiederherstellung
- [Alarme](#alarme)
- [Known Issues](#known-issues)
- [Eskalation](#eskalation)

---

## Überblick

| VM | Netz | Dienste (Container) |
|---|---|---|
| **LM1** `li264-vmLM1` | LAN `192.168.110.60`, Tailscale `100.91.131.48` | Prometheus, Grafana, Alertmanager, Blackbox, Node Exporter |
| **LM2** `li264-vmLM2` | DMZ `192.168.120.60`, Tailscale `100.83.113.67` | Zeiterfassung, Mattermost + PostgreSQL, Elasticsearch, Kibana, Logstash, Filebeat, Weiterleiter, Node Exporter |

Beide VMs laufen in der Smartlearn-Umgebung der Schule (VMware). Die Konfiguration liegt im Repo unter [`deploy/`](../deploy/)
und auf den VMs unter `~/saii-deploy/`. Wie man die Umgebung neu aufbaut, steht in [`deploy/INBETRIEBNAHME.md`](../deploy/INBETRIEBNAHME.md).

**Alarmwege** (alle in Mattermost, Team `brandstifter`, Kanal `alerts`):

| Absender | Weg | Regeln |
|---|---|---|
| Grafana | Prometheus → Grafana Alert Rule → Policy `environment=dmz, team=saii` → Webhook | UC1, UC2, UC3 in `deploy/lm1/templates/usecases.yaml` |
| Alertmanager | Prometheus-Regeln → Alertmanager → Webhook | `deploy/lm1/prometheus/alerts.yml` |
| Kibana | Kibana Rule → Index `saii-alerts` → `saii-mm-forwarder` → Webhook | SSH, UC4, UC5 in `deploy/lm2/elk/kibana-alerting.sh` |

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

Anmeldungen: Grafana `admin` / `GRAFANA_ADMIN_PASSWORD` in `~/saii-deploy/lm1/.env`, Mattermost `MM_ADMIN_USER` / `MM_ADMIN_PASSWORD`
in `~/saii-deploy/lm2/.env`, Kibana und Prometheus ohne Anmeldung. SSH: im Schulnetz direkt, von aussen über Tailscale
(`~/.ssh/config`, Einträge `vmlm1`/`vmlm2`).

Sind die VMs von unseren Geräten aus nicht erreichbar, in der VMware-Konsole `tailscale status` prüfen
(siehe [Known Issues](#known-issues)). Der Betrieb selbst ist davon nicht betroffen.

---

## Betrieb

### Status
```bash
ssh vmlm2 'sudo docker ps --format "{{.Names}}\t{{.Status}}"'
ssh vmlm1 'sudo docker ps --format "{{.Names}}\t{{.Status}}"'
```
Erwartet: LM2 hat 9 Container, LM1 hat 5, alle `Up`, und die mit Healthcheck sind `(healthy)`. Prometheus → *Status → Targets*: alle 4 Ziele UP.

### Start und Stopp
Alle Container haben `restart: unless-stopped` und starten nach einem Neustart der VM von selbst.
Von Hand gestoppte Container startet Docker nicht neu, die müssen wieder gestartet werden.

```bash
# alles einrichten bzw. auf den Stand im Repo bringen (wiederholbar)
./deploy/deploy.sh vmlm1 vmlm2 --yes

# einzelner Dienst auf LM2, z. B. Zeiterfassung
ssh vmlm2 'cd ~/saii-deploy/lm2 && sudo docker compose --env-file .env --env-file generated/runtime.env -f zeiterfassung/compose.yaml up -d'
```
Die Compose-Projekte heissen: `saii-ze` (Zeiterfassung), `saii-mm` (Mattermost), `saii-elk` (ELK) auf LM2 und `monitoring` auf LM1.

### Update
- **Neue App-Version:** Image bauen und nach `ghcr.io/kirukiril/zeiterfassung:<tag>` pushen. Danach auf LM2 in `~/saii-deploy/lm2/.env` `ZE_TAG` setzen und `~/saii-deploy/lm2/setup.sh --yes` ausführen.
  Kontrolle: `/ready` = 200. Für einen Rollback den alten Tag eintragen und das Setup erneut ausführen. Die Daten im Volume bleiben unverändert.
- **Konfiguration** (Regeln, Compose): im Repo ändern, committen, `./deploy/deploy.sh vmlm1 vmlm2 --yes`.
- **Grafana-Regeln** werden beim Start von Grafana eingelesen. `setup.sh` auf LM1 startet Grafana dafür neu.

### Logs
- Kibana → Discover, Data View `logs-*`:
  - `logs-zeiterfassung-*` (App)
  - `logs-lm2-system-*` (syslog, auth.log)
  - `logs-lm2-docker-*` (übrige Container)
- Gespeicherte Suchen: «Zeiterfassung – Fehler und Warnungen», «LM2 – fehlgeschlagene SSH-Logins», «Root-Cause Zeiterfassung-Ausfall».
- Direkt: `sudo docker logs --tail 50 <container>`.

### Backup
Gesichert werden die **Daten**, nicht die Container (die entstehen aus Image und Repo neu).

| Was | Wie | Wo |
|---|---|---|
| Zeiterfassung (`saii-ze_zeiterfassung-data`) | Volume als tar, Container dafür ~1 s pausiert | LM2 `~/saii-backup/<zeit>/` |
| Mattermost-Datenbank | `pg_dump` im laufenden Betrieb | ebenda |
| Mattermost-Dateien und -Konfiguration | Volumes als tar | ebenda |
| `.env` und `secrets/` von LM2 | tar (Passwörter passen sonst nicht zur Datenbank) | ebenda |
| alles oben, geprüft per SHA-256 | LM1 holt die neueste Sicherung ab | LM1 `~/saii-backup-lm2/<zeit>.tar` |

- **Zeitplan:** LM2 sichert stündlich um :17 (`backup.sh`), LM1 holt um :27 ab (`backup-holen.sh`). Beides richten die Setup-Skripte per Cron ein.
- **Aufbewahrung:** LM2 72 Stunden, LM1 7 Tage.
- **Zugriff:** Der Schlüssel `~/.ssh/saii_backup` von LM1 darf auf LM2 nur `backup.sh --neueste` ausführen (`restrict,command=` in `authorized_keys`).
- **Nicht gesichert, bewusst:** Elasticsearch (Logs, entstehen neu), Prometheus-Verlauf, Grafana (Dashboards und Regeln kommen aus dem Repo).
- **Von Hand:** `~/saii-deploy/lm2/backup.sh` auf LM2, `~/saii-deploy/lm1/backup-holen.sh` auf LM1. Logs: `~/backup.log`, `~/backup-holen.log`.

### Wiederherstellung
Nachweis und gemessene Zeiten: [Restore-Protokoll](Tag13/restore-protokoll.md).

**Daten auf LM2 kaputt oder versehentlich gelöscht** (LM2 läuft):
```bash
ls ~/saii-backup/                                   # Stand wählen
~/saii-deploy/lm2/restore.sh ~/saii-backup/<zeit>   # prüft Prüfsummen, fragt nach
~/saii-deploy/lm2/restore.sh ~/saii-backup/<zeit> --yes            # alles
~/saii-deploy/lm2/restore.sh ~/saii-backup/<zeit> --nur ze --yes   # nur Zeiterfassung
```

**LM2 ganz verloren** (neue VM, Sicherung liegt auf LM1):
1. Neue LM2 bereitstellen, SSH-Zugang wie im [Schnellstart](../deploy/INBETRIEBNAHME.md#schnellstart-eigene-umgebung-aufbauen).
2. Auf LM1 den letzten Stand **vor dem Ausfall** wählen (`ssh vmlm1 ls -l ~/saii-backup-lm2/`) und auf die neue LM2 kopieren.
   Achtung: Sobald die neue LM2 eingerichtet ist, sichert sie ihren leeren Zustand, und LM1 holt diesen als neueste Sicherung.
   `ssh vmlm1 'cat ~/saii-backup-lm2/<zeit>.tar' | ssh vmlm2 'cat > ~/restore.tar'`
3. Auf LM2 die alte Konfiguration zurückholen, damit die Passwörter zur Datenbank passen:
   `mkdir -p ~/saii-deploy/lm2 && tar -xf ~/restore.tar -C /tmp && tar -xzf /tmp/20*/konfiguration.tar.gz -C ~/saii-deploy/lm2`
4. Vom Admin-Rechner `./deploy/deploy.sh vmlm1 vmlm2 --yes` (übernimmt `.env` und `secrets/`, baut alles auf).
5. Auf LM2 `~/saii-deploy/lm2/restore.sh ~/restore.tar --yes`.

**Erfolgskriterium:** `/ready` liefert 200, Login funktioniert, die letzten Buchungen vor der Sicherung sind da, Mattermost zeigt den Kanal `alerts` mit den alten Nachrichten.
Alles, was nach der Sicherung erfasst wurde, fehlt (höchstens eine Stunde, siehe RPO im Protokoll).

---

## Alarme

### Zeiterfassung nicht erreichbar
Ausgelöst von:
- **Grafana** `UC1 Zeiterfassung nicht erreichbar` (critical, 5 min)
- **Alertmanager** `ZeiterfassungNichtBereit` (critical, 1 min)

Beide gehen aus von `probe_success` der Blackbox-Probe auf `http://192.168.120.60:8080/ready`.

**Prüfschritte**
1. Grafana → *Alerting → Alert rules*: Zustand prüfen. Im Dashboard «LM2 Kundenmonitoring» den Verlauf ansehen.
2. Von LM1 aus: `curl -s -o /dev/null -w '%{http_code}\n' http://192.168.120.60:8080/ready`
3. Auf LM2:
   - `sudo docker ps -a --filter name=saii-zeiterfassung`
   - `sudo docker logs --tail 50 saii-zeiterfassung`
4. In Kibana im Zeitraum des Alarms suchen: `service.name: zeiterfassung` sowie `docker stop` in `logs-lm2-system-*`. So sieht man, ob der Container gestoppt wurde oder abgestürzt ist.
5. Lauscht der Container nur auf `127.0.0.1` (Spalte PORTS)? Dann fehlt `generated/runtime.env`. Abhilfe: `setup.sh` erneut ausführen.

**Sichere Massnahme:** `ssh vmlm2 '~/saii-deploy/lm2/setup.sh --yes --skip-elk'`. Das startet den Container mit der richtigen Adresse.
Alternativ startet `sudo docker start saii-zeiterfassung` den bestehenden Container.

**Erfolgskriterium:** `/ready` liefert 200, und Mattermost zeigt `✅ RESOLVED · UC1` sowie `[BEHOBEN] ZeiterfassungNichtBereit`.

### LM2 Node down
Alertmanager `LM2NodeDown` (critical): Prometheus erreicht den Node Exporter auf `192.168.120.60:9100` seit einer Minute nicht.

**Prüfschritte**
1. Prometheus → *Status → Targets*: Steht `lm2-node` auf DOWN?
2. Ist LM2 überhaupt erreichbar (`ssh vmlm2`)? Wenn nicht, ist die ganze VM betroffen → [Eskalation](#eskalation).
3. Auf LM2: `sudo docker ps -a --filter name=saii-node-exporter`, dazu `sudo docker logs saii-node-exporter`.

**Sichere Massnahme:** `sudo docker start saii-node-exporter`.

**Erfolgskriterium:** Das Target ist UP, und Mattermost zeigt `[BEHOBEN] LM2NodeDown`.

### LM2 RAM hoch
Alertmanager `LM2HighMemoryUsage` (warning): RAM-Auslastung seit 5 Minuten über 85 %.

**Prüfschritte**
1. Grafana: Seit wann steigt der RAM-Verbrauch, und wie schnell?
2. Auf LM2:
   - `free -h`
   - `sudo docker stats --no-stream`
   - `ps aux --sort=-%mem | head`

   Meist ist es Elasticsearch (1 GB Heap) oder Logstash.

**Sichere Massnahme:** Den verursachenden Container gezielt neu starten (`sudo docker restart <name>`), zuerst einen nicht kritischen wie Logstash oder Kibana.
Die Ursache dokumentieren.

**Erfolgskriterium:** Auslastung unter 85 %, Mattermost zeigt `[BEHOBEN]`.

### LM2 CPU hoch
Alertmanager `LM2HighCpuUsage` (warning): CPU seit 5 Minuten über 85 %. LM2 hat nur 1 CPU. Nach einem Start des ELK-Stacks ist eine hohe Last für einige Minuten normal.

**Prüfschritte:** Verlauf in Grafana, dazu auf LM2 `top` und `sudo docker stats --no-stream`.

**Sichere Massnahme:** Abwarten, falls ELK gerade startet. Sonst den Verursacher gezielt neu starten. Die Ursache dokumentieren.

**Erfolgskriterium:** CPU unter 85 %, Mattermost zeigt `[BEHOBEN]`.

### LM2 Festplatte voll
Ausgelöst von:
- **Grafana** `UC2 VM-Speicher auf LM2 läuft voll` (warning, 10 min)
- **Alertmanager** `LM2DiskAlmostFull` (warning)

Bedingung: `/` auf LM2 ist über 85 % belegt.

**Prüfschritte**
1. Grafana, Gauge «LM2 Festplatte /»: aktueller Wert und Trend.
2. Auf LM2:
   - `df -h /`
   - `sudo du -xh / --max-depth=2 2>/dev/null | sort -h | tail -15`
3. Docker-Anteil: `sudo docker system df`. Grösste Elasticsearch-Indizes: `curl -s 'localhost:9200/_cat/indices?v&s=store.size:desc' | head`

**Sichere Massnahme**
- Testdateien aus dem White-Box-Test (`fallocate`) löschen.
- Unbenutzte Images entfernen: `sudo docker image prune`.
- Alte Log-Indizes gezielt löschen, zum Beispiel `curl -X DELETE localhost:9200/logs-lm2-docker-2026.11.20`.
- **Nicht löschen:** die Volumes `saii-ze_*`, `saii-mm_*` und `saii-elk_elasticsearch-data`.

**Erfolgskriterium:** Belegung unter 85 %, Mattermost zeigt `✅ RESOLVED · UC2`.

### SSH Fehlversuche
Kibana `SSH: mind. 3 fehlgeschlagene Logins in 5 Min`: mindestens 3-mal `event.action: ssh-login` mit `event.outcome: failure` von derselben Quell-IP.

**Prüfschritte**
1. Host, Benutzer und Quell-IP aus der Mattermost-Nachricht lesen.
2. In Kibana Discover nach `event.action: "ssh-login" and source.ip: "<IP>"` suchen. Folgt danach ein `success`, war der Angriff womöglich erfolgreich.
3. Ist die IP bekannt? `192.168.110.60` ist LM1, `192.168.110.x` das LAN (Kali-Clients).

**Sichere Massnahme**
- Bekannte Quelle, etwa ein Test oder ein vergessenes Passwort: die Person informieren und den Vorfall dokumentieren.
- Unbekannte Quelle: die IP an der Firewall sperren.
- Bei `success` nach den Fehlversuchen: das Passwort des Benutzers ändern und `last` sowie `journalctl -u ssh` prüfen.

**Erfolgskriterium:** Keine neuen Fehlversuche. Nach 5 Minuten zeigt Mattermost `✅ RESOLVED · SSH-Login-Fehlversuche`.

### Abgelehnte Zugriffe
Kibana `UC4: mind. 5 abgelehnte Zugriffe derselben IP in 10 Min`: mindestens 5 Antworten 401, 403 oder 409 der Zeiterfassung an dieselbe Quell-IP.

**Prüfschritte**
1. Quell-IP und Pfade aus der Nachricht lesen.
2. In Kibana nach `service.name: zeiterfassung and http.response.status_code >= 400 and source.ip: "<IP>"` suchen.
3. Einordnen:
   - 409 auf `/aus` bedeutet Ausstempeln ohne vorheriges Einstempeln, also einen Bedienfehler.
   - Gehäufte 401 oder 403 deuten auf Rateversuche.

**Sichere Massnahme**
- Bedienfehler: den Benutzer anleiten.
- Rateversuche: die IP an der Firewall sperren und die betroffenen Benutzer in der App unter *Benutzer verwalten* per Einmal-Passwort zurücksetzen.

**Erfolgskriterium:** Keine weiteren abgelehnten Anfragen. Nach 10 Minuten zeigt Mattermost `✅ RESOLVED · UC4`.

### Plattformdienst ausgefallen
Grafana `UC3 Plattformdienst auf LM2 ausgefallen` (warning, 10 min): Von den drei Diensten Zeiterfassung (`/health`),
Mattermost (`/api/v4/system/ping`) und Kibana (`/api/status`) antworten nicht alle mit 2xx. Die Nachricht nennt, wie viele bereit sind.
UC3 ersetzt den geplanten Pod-Alarm: Auf LM2 läuft kein k3s, die Redundanz der Plattform sind diese drei Dienste.

**Prüfschritte**
1. Prometheus: `probe_success{job="lm2-dienste"} == 0` zeigt den ausgefallenen Dienst (Label `dienst`).
2. Auf LM2: `sudo docker ps -a --filter name=saii-` und `sudo docker logs --tail 50 <container>`
3. In Kibana im Zeitraum vor dem Alarm nach `docker stop`, `OOM` oder `exited` in `logs-lm2-system-*` suchen.

**Sichere Massnahme:** `sudo docker start <container>` oder `~/saii-deploy/lm2/setup.sh --yes`. Kibana braucht 1–2 Minuten bis *available*.

**Erfolgskriterium:** Alle drei Prüfungen liefern 1, und Mattermost zeigt `✅ RESOLVED · UC3`.

Ist Mattermost selbst der ausgefallene Dienst, kommt die Nachricht erst an, wenn Mattermost wieder läuft. Den Ausfall sieht man dann in Grafana unter *Alerting*.

### Hohe Fehlerrate
Kibana `UC5: über 5 % Serverfehler (HTTP 5xx) in 5 Min`: Mehr als 5 % der Antworten der Zeiterfassung sind 5xx,
bei mindestens 10 Anfragen im Fenster. Die Regel zählt die Zugriffslogs mit ES|QL, weil die App kein `/metrics` hat.
`/ready` kann dabei weiterhin 200 liefern, UC1 schlägt dann nicht an.

**Prüfschritte**
1. In Kibana nach `service.name: zeiterfassung and http.response.status_code >= 500` suchen: Welche Pfade sind betroffen?
2. Die Fehlermeldungen der App lesen: in Kibana `service.name: zeiterfassung and message: *Error*` (die letzte Zeile des Tracebacks nennt die Ursache, z. B. `PermissionError`) oder auf LM2 `sudo docker logs --tail 100 saii-zeiterfassung`.
3. Speicher und Rechte des Datenverzeichnisses prüfen: `df -h /` und `sudo docker exec saii-zeiterfassung ls -l /data`.

**Sichere Massnahme:** Die Ursache beheben (Platz schaffen, Rechte korrigieren). Danach `sudo docker restart saii-zeiterfassung`, wenn die App hängt.
Nie das Volume löschen.

**Erfolgskriterium:** Neue Anfragen liefern 2xx oder 3xx, und nach spätestens 5 Minuten zeigt Mattermost `✅ RESOLVED · UC5`.

### Weiterleiter ausgefallen
Dafür gibt es keinen eigenen Alarm. Symptom: Kibana zeigt eine Rule als *Active*, in Mattermost kommt aber nichts an.

**Prüfschritte**
1. Auf LM2: `sudo docker logs --tail 20 saii-mm-forwarder`
2. Noch nicht zugestellte Alarme abfragen: `curl -s 'localhost:9200/saii-alerts/_search?q=NOT%20forwarded:true&size=5'`

**Sichere Massnahme:** `sudo docker start saii-mm-forwarder` oder `~/saii-deploy/lm2/setup.sh --yes`. Offene Alarme werden danach nachgeliefert.

**Erfolgskriterium:** Das Log zeigt `weitergeleitet: …`, und die Nachrichten erscheinen in Mattermost.

### Backup veraltet
Alarm `BackupVeraltet` (Prometheus auf LM1): Die neueste Sicherung auf LM1 ist älter als drei Stunden oder es gibt keine.

**Prüfschritte**
1. Auf LM1: `tail -5 ~/backup-holen.log` (Fehler beim Abholen?)
2. Auf LM2: `tail -5 ~/backup.log` und `ls -t ~/saii-backup | head -3` (läuft die Sicherung selbst?)
3. Cron vorhanden? `crontab -l` auf beiden VMs

**Sichere Massnahme:** Auf LM2 `~/saii-deploy/lm2/backup.sh`, danach auf LM1 `~/saii-deploy/lm1/backup-holen.sh`.
Fehlen Cron-Einträge oder der Schlüssel: vom Admin-Rechner `./deploy/deploy.sh vmlm1 vmlm2 --yes`.

**Erfolgskriterium:** `backup-holen.sh` meldet «Sicherung … von LM2 geholt», der Alarm wird nach einigen Minuten RESOLVED.

---

## Known Issues

| Problem | Auswirkung | Umgehung / Plan |
|---|---|---|
| Für einen Ausfall der Zeiterfassung melden sich der Alertmanager (1 min) und Grafana (5 min) | doppelte Nachrichten | Die Regel `ZeiterfassungNichtBereit` entfernen, sobald alle UCs in Grafana/Kibana laufen |
| Kibana und Elasticsearch haben keine Anmeldung (Basic-Lizenz, `xpack.security` aus) | Wer Kibana erreicht, kann Rules ändern | Kibana nur aus LAN/Tailnet erreichbar (IPFire: keine Weiterleitung von wan0 auf 5601), ES nur auf `127.0.0.1` ([Issue #2](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/2)) |
| Tailscale auf LM2 verliert die Verbindung zum Koordinationsserver | nur Zugriff von unseren Geräten und Funnel weg, Betrieb und Alarme laufen weiter | In der VMware-Konsole `sudo systemctl restart tailscaled` |
| Alarm-Links zeigen auf Adressen im Schulnetz | Von zu Hause öffnen sie nicht direkt | Gleiche Seite über die Tailscale-Adresse öffnen (Tabelle [Zugriff](#zugriff)) |
| LM2 hat 1 CPU | ELK-Start dauert mehrere Minuten, kurz CPU-Alarm möglich | Abwarten, siehe [LM2 CPU hoch](#lm2-cpu-hoch) |
| UC3 prüft Dienste statt Pods, UC5 zählt Logs statt Metriken | Abweichung vom Use-Case-Dokument (Tag 11) | Auf LM2 läuft kein k3s, und die App hat kein `/metrics` ([Issue #4](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/4)) |
| Zugriffe über Funnel oder Tailscale erscheinen in der App als `172.18.0.1` | Die Login-Bremse und UC4 behandeln alle diese Nutzer als eine Quelle | In UC4-Nachrichten bedeutet `172.18.0.1` «über Funnel/Tailscale oder von LM2 selbst». Siehe Risiko R11 |
| Python-Tracebacks der App landen Zeile für Zeile als einzelne Dokumente in Elasticsearch | Ein Fehler erzeugt rund 20 Dokumente, die Ursache steht in der letzten Zeile | Nach `message: *Error*` suchen. Verbesserung: Multiline-Regel in Filebeat |
| Die Liste der Rules in Kibana bleibt manchmal leer | Rules in der Oberfläche nicht sichtbar | Über *Stack Management → Rules* neu laden oder über die API abfragen |
| Der Node Exporter auf LM2 wurde von Hand mit `docker run` gestartet | `setup.sh` verwaltet ihn nicht | Bewusst so belassen, das Setup überspringt ihn |
| Die alten Ordner `~/monitoring`, `~/zeiterfassung-lm2`, `~/mattermost` und `~/elk-stack` liegen noch auf den VMs | nur Verwirrungsgefahr, sie werden nicht mehr verwendet | Nach stabiler Laufzeit löschen |
| Smartlearn pausiert die ganze Lernumgebung (LM1 und LM2 gleichzeitig weg, auch Funnel) | Zeiterfassung nicht erreichbar, **kein Alarm**, weil auch LM1 pausiert ist | Auf smartlearn-hfi.gibb.ch → Lernumgebungen → «Projekt SAII HS2026» → «Fortsetzen». Nach ~1 min laufen alle Container von selbst weiter. Prüfen mit `curl https://li264-vmlm2.tail4f14cb.ts.net/ready` (Risiko R13) |
| Grafana und Kibana nennen in den Nachrichten die Zeit in UTC | Zeiten eine Stunde früher als MEZ | In den Nachrichten ist «(UTC)» vermerkt |

## Eskalation

| Stufe | Wer | Wann | Wie |
|---|---|---|---|
| 1 | Wer den Alarm in `#alerts` zuerst sieht | sofort | Mit 👀 reagieren (= übernommen), dann dieses Runbook befolgen |
| 2 | Team Brandstifter (Arno Egli, Luca Glogger, Kiril Rothacher) | Massnahme nach 15 min ohne Erfolg, oder Datenverlust droht | Im Kanal `alerts` mit @-Erwähnung und im Team-Chat melden |
| 3 | Kursleitung / Smartlearn-Betrieb | VM, Netzwerk oder Firewall der Schulumgebung defekt (VM startet nicht, kein Netz in der DMZ) | Über den Teams-Kanal des Moduls SAII |

Nach jeder Störung der Stufe 2 oder 3 einen Incident Report schreiben
(Vorlage: [`docs/Tag12/incident-report.md`](Tag12/incident-report.md)).
Verantwortlichkeiten im Betrieb regelt das Betriebsübergabeprotokoll ([Issue #9](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/9)).
