# Tag 11 — ELK-Stack auf LM2 (20.11.2026)

Zentraler Logging-Stack auf **LM2** (`li264-vmLM2`, dmz0, 192.168.120.60): Filebeat liest die Systemlogs und die
Docker-Logs, Logstash bereitet sie auf, Elasticsearch speichert sie, Kibana sucht darin.
Die Zeiterfassung läuft dort als Docker-Container und liefert die App-Logs.

| Datei / Ordner | Inhalt |
|---|---|
| [`elk-stack/`](elk-stack/) | `compose.yaml`, `filebeat/filebeat.yml`, `logstash/pipeline/logstash.conf` und `20-ssh-auth.conf`, Index-Vorlage |
| [`zeiterfassung-lm2/`](zeiterfassung-lm2/) | Compose-Datei der Zeiterfassung als Logquelle |
| [`kibana/gespeicherte-suchen.ndjson`](kibana/gespeicherte-suchen.ndjson) | Data View `logs-*` und vier gespeicherte Suchen (Import: Kibana → Stack Management → Saved Objects) |
| [`root-cause-zeitleiste.md`](root-cause-zeitleiste.md) | kontrollierter Fehler mit Zeitleiste und Erklärung |
| [`Tag11_Abgabe_Brandstifter.docx`](Tag11_Abgabe_Brandstifter.docx) | kurze Abgabe als Word |
| [`Brandstifter_INF2026A_SAII_UseCases.docx`](Brandstifter_INF2026A_SAII_UseCases.docx) | Use Cases und White-Box-Tests (Arbeit der Gruppe) |

## Kontroll- und Abgabecheckliste

| Prüfpunkt | Soll | Nachweis |
|---|---|---|
| Elasticsearch | erreichbar auf Port 9200 | Cluster `saii-elk`, Version 9.5.6, Status green |
| Kibana | erreichbar auf Port 5601 | `HTTP 200` auf `/api/status`, Discover und Data Views laden |
| Logstash | API auf Port 9600 erreichbar | Version 9.5.6, Status green, Pipeline-Test `Configuration OK` |
| Filebeat | mit Logstash verbunden | Log: `Connection to backoff(async(tcp://logstash:5044)) established` |
| Systemindex | `logs-lm2-system-*` | `logs-lm2-system-2026.11.20`, 3310 Dokumente |
| Dockerindex | `logs-lm2-docker-*` | `logs-lm2-docker-2026.11.20`, 1643 Dokumente |
| App-Index | `logs-zeiterfassung-*` | `logs-zeiterfassung-2026.11.20`, 26 Dokumente |
| Data View | `logs-*` erstellt | `logs-*` mit Zeitfeld `@timestamp`, Screenshot `bilder/kibana-dataview.png` |
| Compose validiert | fehlerfrei | `docker compose config -q` ohne Ausgabe, alle vier Container laufen |

```
NAME                 STATUS
saii-elasticsearch   Up (healthy)   127.0.0.1:9200
saii-kibana          Up (healthy)   100.83.113.67:5601
saii-logstash        Up (healthy)   127.0.0.1:9600, 127.0.0.1:5000
saii-filebeat        Up
```

## Datenfluss in eigenen Worten

1. Die Linux-Systeme und die Container schreiben Logzeilen, zum Beispiel `auth.log` und die JSON-Logdateien von Docker.
2. **Filebeat** liest diese Dateien, merkt sich die Leseposition, ergänzt Hostname, Containername und Image und schickt die Zeilen an Logstash auf Port 5044.
3. **Logstash** zerlegt die Zeilen in Felder: bei SSH `source.ip`, `user.name`, `event.action` und `event.outcome`, bei der App Statuscode, Pfad und Level. Es setzt die Zeit des Ereignisses und wählt den Ziel-Index.
4. **Elasticsearch** speichert jedes Ereignis als JSON-Dokument im Index `logs-lm2-system-*`, `logs-lm2-docker-*` oder `logs-zeiterfassung-*`.
5. **Kibana** greift über den Data View `logs-*` auf alle drei Indizes zu. Dort sucht man in Discover, zum Beispiel `event.action: "ssh-login" and event.outcome: "failure"`.

## Start und Betrieb

```bash
cd ~/elk-stack
cp .env.example .env          # KIBANA_BIND auf die gewünschte Adresse setzen
docker compose config -q      # validieren
docker compose up -d          # starten
docker compose ps             # alle vier Container prüfen
curl http://127.0.0.1:9200/_cat/indices/logs-*?v
```

Pipeline vor dem Start testen:
```bash
docker run --rm -v $PWD/logstash/pipeline:/usr/share/logstash/pipeline:ro -v $PWD/logstash/templates:/usr/share/logstash/templates:ro \
  docker.elastic.co/logstash/logstash:9.5.6 logstash --config.test_and_exit
```

## Test: vier falsche Anmeldungen

Von LM1 (192.168.110.60) aus vier SSH-Anmeldungen als `vmadmin` mit falschem Passwort auf LM2, 16:31:45 bis 16:32:06.
Die Suche «LM2 – fehlgeschlagene SSH-Logins» findet genau vier Treffer mit `source.ip: 192.168.110.60`, `user.name: vmadmin`,
`level: WARNING` (Screenshot `bilder/kibana-ssh-failed.png`). Die Quell-IP bleibt erhalten, weil die Firewall zwischen lan0 und dmz0 nicht umschreibt.

## Kontrollierter Fehler

Siehe [`root-cause-zeitleiste.md`](root-cause-zeitleiste.md): Die Zeiterfassung wird 55 Sekunden gestoppt, die Ursachenkette
ist aus App-Log und Systemlog rekonstruiert (Screenshot `bilder/kibana-rootcause.png`).

## Leitfragen

1. **Weshalb hat die Zeiterfassungs-App einen eigenen Index?** Ihre Logs lassen sich getrennt suchen, aufbewahren und löschen und bekommen eigene Zugriffsrechte, was bei Arbeitszeitdaten wichtig ist. Sie haben eigene Felder (Statuscode, Pfad, Quell-IP) und gehen nicht im Rauschen der übrigen Container unter, die allein über 1600 Zeilen erzeugen.
2. **Aufgabe von Filebeat?** Logdateien und Container-Logs einlesen, Metadaten ergänzen und an Logstash weiterleiten.
3. **Aufgabe von Logstash?** Zeilen zerlegen und filtern (grok), Felder ergänzen (`service.name`, `level`, `event.*`), die Ereigniszeit setzen und den Ziel-Index bestimmen.
4. **Wo werden die Logdokumente gespeichert?** In Elasticsearch, als JSON-Dokumente in Indizes. Die Daten liegen im Docker-Volume `saii-elk_elasticsearch-data` auf LM2.
5. **Index und Data View?** Ein Index ist die Sammlung der Dokumente in Elasticsearch. Ein Data View ist die Sicht von Kibana darauf: ein Muster wie `logs-*` über mehrere Indizes mit festgelegtem Zeitfeld.
6. **Weshalb muss bei der Suche der Zeitraum kontrolliert werden?** Kibana zeigt nur das eingestellte Fenster. Liegt der Fehler davor, findet man nichts. Ist das Fenster zu gross, ist es langsam und unübersichtlich. Zudem speichert Elasticsearch in UTC, Kibana zeigt Ortszeit.

## Sicherheit und Grenzen

- **Elasticsearch und Kibana laufen ohne Anmeldung** (`xpack.security.enabled: false`). Deshalb ist Elasticsearch nur auf `127.0.0.1` erreichbar und Kibana nur auf einer Adresse im internen Netz. Beide dürfen so nicht ins Internet. Kibana in Version 9 weist selbst darauf hin («Your data is not secure»).
- Die Zeiterfassung läuft auf LM2 mit den echten Benutzern und Buchungen vom Stand 13.11. (Export aus dem früheren k3s auf dem Homeserver). Die Zugangsdaten stehen nur in der `.env` auf LM2, nicht im Repo. Port 8080 ist nur an die DMZ-Adresse gebunden. Von aussen ist die Anwendung über HTTPS erreichbar (Funnel auf Port 443, Login Pflicht, Cookie `Secure` durch `ZE_ENV: prod`). Kibana, Elasticsearch, Grafana, Prometheus und Mattermost sind bewusst nicht öffentlich. Zeiten, die seit dem 13.11. auf der früheren Schul-VM erfasst wurden, sind mit dieser VM verloren gegangen.
- LM2 hat nur **1 CPU**. Der Stack startet dort langsam (Kibana rund 5 Minuten), läuft danach aber stabil.
- Der Node Exporter allein meldet den Ausfall der Zeiterfassung nicht, siehe Zeitleiste. Dafür prüft jetzt ein Blackbox Exporter auf LM1 die Adresse `/ready` (Alert `ZeiterfassungNichtBereit`). Eine Auswertung von Latenz und Fehlerrate (`/metrics` in der App) gibt es weiterhin **nicht**.

## Alarmierung nach Mattermost

Prometheus (LM1) wertet die Regeln aus und gibt sie an den Alertmanager (LM1) weiter. Dieser schickt sie über einen Webhook an Mattermost (LM2, Kanal «Alerts», Compose-Stack in `mattermost/`). Der Webhook steht nur in `alertmanager/secrets/mattermost_webhook` auf LM1, nicht im Repo.

Test am 20.11.2026: Container `saii-zeiterfassung` auf LM2 um 16:57:33 gestoppt, Blackbox-Probe schlug fehl, Alert ab 16:58:53 `firing`, Meldung «[CRITICAL] ZeiterfassungNichtBereit» in Mattermost um 16:58. Nach dem Start um 16:59:12 folgte die Meldung «[BEHOBEN]» um 16:59. Beleg: `bilder/mattermost-alerts.png`.

![Mattermost](bilder/mattermost-alerts.png)

## Kali-Hosts

Konfiguration für Node Exporter und Filebeat auf KL1 und KL2: `kali-agents/`. Logstash nimmt sie auf Port 5044 an (`LOGSTASH_BIND` in der `.env` des ELK-Stacks).
