# Zeiterfassungsplattform – Schlussdokumentation

| | |
|---|---|
| **Team** | Brandstifter |
| **Klasse** | 26A (HFI Informatik), Modul SA II – Cloud-native Platform Engineering, HS2026 |
| **Mitglieder** | Arno Egli · Luca Glogger · Kiril Rothacher (Gruppenchef, gibt ab) |
| **Repository** | <https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit> |
| **Release-Stand** | `{{RELEASE}}` (Commit `{{COMMIT}}`, erzeugt am {{DATUM}}). Im PDF eingesetzt, im Repository siehe Tags |
| **Abgabe** | Samstag, 16.01.2027, 08:00, über die Zuweisung in Teams |

Diese Dokumentation folgt den 7 Kapiteln aus Tag 15 und deckt die Punkte 1 bis 5 der Abgabecheckliste ab.
Die Zuordnung zur Checkliste steht in Anhang A.
Die Detaildokumente aus dem Repository sind ab Anhang B vollständig angehängt (im PDF; im Repository als eigene Dateien).
Für den Betrieb gilt die Fassung im Repository, nicht ein Ausdruck.

---

## 1 Management Summary

**Was:** Eine Zeiterfassung für Mitarbeitende (Ein- und Ausstempeln, Korrekturen, Benutzerverwaltung) mit einer
Betriebsplattform, die Ausfälle erkennt, meldet und behebbar macht. Sie läuft auf zwei VMs der Smartlearn-Umgebung
der Schule:

- **LM2** in der DMZ: die Anwendung, Mattermost für die Alarme und der ELK-Stack für die Logs.
- **LM1** im LAN: das Monitoring mit Prometheus, Grafana und Alertmanager.

Von unseren Geräten aus ist die Zeiterfassung über Tailscale Funnel per HTTPS erreichbar.

**Ergebnis:**

| Bereich | Stand |
|---|---|
| Anwendung | Image `ghcr.io/kirukiril/zeiterfassung:1.5`. 227 automatische Tests. Bei jedem Release-Tag bauen, scannen (Trivy) und veröffentlichen |
| Aufbau | Ein Befehl (`deploy/deploy.sh`) baut beide VMs vom leeren Zustand auf, getestet in 11 min 40 s |
| Monitoring und Logs | 7 Prometheus-Ziele, Grafana-Dashboard «LM2 Kundenmonitoring», Kibana mit Data View, 4 gespeicherten Suchen und Dashboard «SAII Betrieb» |
| Alarmierung | 5 Use Cases (UC1–UC5) plus SSH-Fehlversuche, alle mit Firing und Resolved in Mattermost getestet. Jede Nachricht verlinkt das Runbook |
| Recovery | Stündliche Sicherung mit Kopie auf LM1. RPO ≤ 1 h. RTO 35 s (Daten) bzw. 11 min 46 s (ganze LM2), beides geübt |
| Security | Trivy ohne behebbare kritische Lücken, Secrets nur auf den VMs (Zufallswerte), 8 Härtungsmassnahmen mit Vorher/Nachher |

**Wichtigste Entscheidungen:**

| Entscheidung | Begründung |
|---|---|
| Docker Compose statt Kubernetes auf den VMs | LM2 hat 1 CPU, ELK und Mattermost brauchen den Platz. Die Checkliste erlaubt beides. Die Kubernetes-Variante liegt unter `k8s/` |
| Monitoring auf einer anderen VM als die Anwendung | Fällt LM2 aus, merkt LM1 es trotzdem |
| Alle Alarme in einem Kanal | Ein Ort für Bereitschaft und Nachweis |
| Korrekturen werden angehängt, nie überschrieben | Arbeitszeiten sind lohnrelevant, Änderungen müssen nachvollziehbar bleiben |

**Offene Punkte zur Abgabe** stehen in Kapitel 7.4.

---

## 2 Architektur

<!-- MERMAID_ARCHITEKTUR -->

Der Plan als Diagramm: [Architektur und Ports](ARCHITEKTUR.md#netzwerk--und-architekturplan) (im PDF hier eingefügt).

| Netz | Adresse | Inhalt |
|---|---|---|
| LAN | 192.168.110.0/24 | LM1 `li264-vmLM1` · 192.168.110.60 · Monitoring |
| DMZ | 192.168.120.0/24 | LM2 `li264-vmLM2` · 192.168.120.60 · Anwendung, Mattermost, ELK |
| Internet | Tailscale Funnel, GitHub, ghcr.io | Zugriff von aussen, Quellcode, Images |

Die IPFire-Firewall der Schulumgebung trennt LAN und DMZ. Alle Verbindungen zwischen den Netzen gehen von LM1 aus: Abfragen (Node Exporter, Blackbox, Ready-Prüfung),
Webhooks der Alarme nach Mattermost und das Abholen der Sicherung per SSH. Von aussen kommt nur der Funnel auf die Zeiterfassung.

**Git und Release-Fluss:**
- Änderungen laufen über Branch, Pull Request und Review nach `main`.
- Ein Tag `v<version>` startet den GitHub-Workflow `image`: Tests, Build, Trivy-Scan, Push nach ghcr.io.
- Der Rollout auf LM1/LM2 läuft mit `deploy/deploy.sh` vom Stand `main`.

Die vollständige Liste der 10 Datenflüsse, aller 14 Container mit Port und Bindung sowie der Volumes steht in
[Anhang B.1 Architektur und Ports](ARCHITEKTUR.md).

---

## 3 Installation

### 3.1 Voraussetzungen
- Zwei Ubuntu-VMs mit Benutzer `vmadmin`, sudo und SSH-Zugang vom eigenen Rechner (Details in Anhang B.2).
- Auf dem eigenen Rechner: `git`, `ssh` und `bash`.
- Docker installiert das Setup selbst.

### 3.2 Inbetriebnahme in 3 Schritten
1. Repository klonen und in `~/.ssh/config` die Hosts `vmlm1` und `vmlm2` eintragen.
2. `./deploy/deploy.sh vmlm1 vmlm2 --yes` ausführen. Das Skript:
   - kopiert die Konfiguration;
   - erzeugt alle Passwörter zufällig auf den VMs;
   - startet alle Dienste;
   - richtet Alarmierung und Sicherung ein.
3. Den Abnahmetest (10 Prüfungen) durchgehen.

Die schrittweise Checkliste mit allen Befehlen, Zugriffen und dem Abnahmetest steht in
[Anhang B.2 Inbetriebnahme](../deploy/INBETRIEBNAHME.md).

### 3.3 Nur die Anwendung (lokal oder Kubernetes)
- **Lokal:** `docker compose up --build` startet die Zeiterfassung auf <http://localhost:8080>. `python3 app/test_app.py` führt die 227 Tests aus.
- **Kubernetes (k3s):** `./k8s/make-secret.sh` erzeugt die Start-Benutzer. Danach `kubectl apply -k k8s/overlays/prod`.

### 3.4 Abnahme
Die Abnahmetests decken Anwendung, Plattform, Alarmierung sowie Daten und Wiederherstellung ab (22 Testfälle).
Die Vorabnahme vom 19.12.2026 ist ausgefüllt, siehe [Anhang B.8 Abnahmeprotokoll](ABNAHMEPROTOKOLL.md).

---

## 4 Betrieb

### 4.1 Monitoring (Prometheus und Grafana, LM1)

| Was | Wo |
|---|---|
| Ziele | `lm2-node`, `lm1-node`, `zeiterfassung-ready`, `lm2-dienste` (Zeiterfassung, Mattermost, Kibana), `prometheus` |
| Dashboard | «LM2 Kundenmonitoring»: CPU, RAM, Festplatte, Erreichbarkeit. Als Datei: `deploy/lm1/grafana/dashboards/lm2-overview.json` |
| Abfragen | siehe unten |

```promql
up{job="lm2-node"}
100 * (1 - node_memory_MemAvailable_bytes{job="lm2-node"} / node_memory_MemTotal_bytes{job="lm2-node"})
100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{job="lm2-node",mode="idle"}[5m])))
sum(probe_success{job="lm2-dienste"})
```

**SLO:** Verfügbarkeit der Zeiterfassung ≥ 99,5 % pro Monat, gemessen mit der Ready-Prüfung.

### 4.2 Logs (ELK, LM2)
Der Logfluss: Container-Logs → Filebeat → Logstash → Elasticsearch → Kibana.
- **Data View:** `logs-*`.
- **Gespeicherte Suchen:**
  - «LM2 – fehlgeschlagene SSH-Logins»
  - «Zeiterfassung – Fehler und Warnungen»
  - «Root-Cause Zeiterfassung-Ausfall»
  - «LM2 – Systemlogs»
- **Dashboard:** «SAII Betrieb – Zeiterfassung und LM2» zeigt die vier Suchen auf einer Seite, Zeitraum 24 h. Es ist der Einstieg bei einem Alarm.
- **Export:** `deploy/lm2/elk/kibana/gespeicherte-suchen.ndjson` (Data View, Suchen, Dashboard). `setup.sh` importiert die Datei bei jedem Aufbau, von Hand unter *Stack Management → Saved Objects*.

![Kibana-Dashboard SAII Betrieb](bilder/tag15-kibana-dashboard.jpg)

### 4.3 Alarmierung (Mattermost, Kanal `alerts`)

| Use Case | Regel | Quelle | Schwelle |
|---|---|---|---|
| UC1 Zeiterfassung nicht erreichbar | Grafana | Ready-Prüfung | 5 min nicht bereit |
| UC2 Speicher LM2 knapp | Grafana | Node Exporter | > 85 % während 10 min |
| UC3 Plattformdienst ausgefallen | Grafana | Blackbox | < 3 von 3 Diensten während 10 min |
| UC4 abgelehnte Zugriffe | Kibana | App-Logs | ≥ 5 abgelehnte Logins einer Quelle in 5 min |
| UC5 hohe Fehlerrate | Kibana (ES\|QL) | App-Logs | > 5 % Serverfehler bei ≥ 10 Anfragen in 5 min |
| SSH-Fehlversuche | Kibana | Systemlogs | ≥ 3 in 5 min |

- Jede Nachricht enthält Messwert, Schwelle und den Link auf den passenden Abschnitt im Runbook.
- Alle Regeln wurden am 27.11. und 19.12.2026 mit Firing und Resolved getestet, einschliesslich der Gegenprobe unter der Schwelle. Das Protokoll steht in [Anhang B.7](Tag14/alarmtests.md).

### 4.4 Runbook
Das Platform-Runbook beschreibt pro Alarm **Prüfschritte → sichere Massnahme → Erfolgskriterium**, dazu Betrieb, Known Issues und Eskalation.
Vollständig in [Anhang B.3](RUNBOOK.md).

---

## 5 Security

| Thema | Umsetzung |
|---|---|
| Scan | Trivy prüft jedes Release im Workflow `image` und bricht bei behebbaren kritischen Lücken ab. Release 1.5: 0 kritisch, 0 behebbar |
| Secrets | Nur auf den VMs in `.env` und `secrets/` (Rechte 600/700), bei der Inbetriebnahme zufällig erzeugt. Im Repo nur PBKDF2-Hashes für den lokalen Start |
| Berechtigungen | Anwendung mit Rollen `admin`/`user`. Container laufen ohne root (uid 10001). Sicherungs-Schlüssel auf einen einzigen Befehl beschränkt |
| Netz | Elasticsearch, Logstash-API und Alertmanager nur auf `127.0.0.1`. Kibana und Grafana nur aus LAN/Tailnet |
| Härtung | 8 Massnahmen mit Vorher/Nachher (gepinnte Images, Zufalls-Passwörter, Portbindungen, schlankes Image ohne pip, Actions per SHA gepinnt u. a.) |

Risiken mit Bewertung und Massnahmen: Risikoliste mit 12 Einträgen.
Die Details stehen in [Anhang B.4 Security](SECURITY.md) und [Anhang B.5 Risikoliste](RISIKOLISTE.md).

---

## 6 Recovery

| | |
|---|---|
| Was wird gesichert | Zeiterfassung (Volume mit Buchungen und Benutzern), Mattermost (PostgreSQL-Dump und Daten), `.env` und `secrets/` |
| Bewusst nicht gesichert | Container und Images (lassen sich neu bauen), Elasticsearch-Logs (Risiko R6, akzeptiert), Grafana (vollständig aus dem Repo provisioniert) |
| Wie oft, wohin | Stündlich um :17 auf LM2, um :27 holt LM1 eine Kopie mit einem eingeschränkten Schlüssel. Aufbewahrung 72 h auf LM2, 7 Tage auf LM1 |
| Überwachung | Alarm `BackupVeraltet`, wenn auf LM1 drei Stunden lang keine neue Sicherung ankommt |
| Wiederherstellung | `deploy/lm2/restore.sh <stand>`, Ablauf im Runbook unter «Wiederherstellung» |

| | Ziel | Gemessen |
|---|---|---|
| RPO | ≤ 1 h | ≤ 1 h (stündlich) |
| RTO Daten verloren, LM2 läuft | ≤ 15 min | 35 s Restore + ~5 min Diagnose |
| RTO LM2 komplett verloren | ≤ 1 h | 11 min 46 s + Bereitstellen der VM |

**Verbesserung:** Sicherung zusätzlich verschlüsselt ausserhalb der Smartlearn-Umgebung ablegen (Risiken R4, R5).
Das Restore-Protokoll mit Befehlen, Uhrzeiten und Vorher/Nachher steht in [Anhang B.6](Tag13/restore-protokoll.md).

---

## 7 Übergabe

### 7.1 Incident Reports
| Datum | Vorfall | Dauer | Ursache |
|---|---|---|---|
| 27.11.2026 | Zeiterfassung auf LM2 nicht erreichbar (UC1) | ~5 min | Container gestoppt (kontrollierter Ausfall) |
| 19.12.2026 | Serverfehler trotz «bereit» (UC5) | 6 min 19 s | Datei mit den Benutzern nicht lesbar. Die Bereitschaftsprüfung erkannte das nicht |

Beide mit Zeitlinie, Belegen, Root Cause und Verbesserung in [Anhang B.9](Tag14/incident-report.md).

### 7.2 Known Issues und Eskalation
Die Known Issues (12 Einträge) und die drei Eskalationsstufen stehen im Runbook ([Anhang B.3](RUNBOOK.md)).

### 7.3 Betriebsübergabe
Das Übergabeprotokoll legt fest:
- Verantwortlichkeiten pro Bereich;
- übergebene Zugänge, ohne Secrets;
- Betriebsunterlagen;
- offene Punkte zum Übergabezeitpunkt.

Siehe [Anhang B.10](UEBERGABEPROTOKOLL.md).

### 7.4 Offene Punkte
Den laufenden Stand führt `docs/ABGABE_STAND.md` im Repository, die Aufgaben stehen als GitHub-Issues im Milestone «Projektabgabe 16.01.2027».

---

## Anhang A Zuordnung zur Abgabecheckliste

| Checkliste | Punkt | Kapitel / Nachweis |
|---|---|---|
| 1 | Repository-URL, Release-Tag oder Commit | Titelseite |
| 1 | Quellcode, Compose-/Kubernetes-Manifeste, Konfiguration | Repository: `app/`, `deploy/`, `k8s/` |
| 1 | Build- und Startanleitung mit Voraussetzungen | 3, B.2 |
| 1 | Keine Passwörter, Tokens, Schlüssel im Repository | 5, B.4 Abschnitt 2 |
| 2 | Netzwerk- und Architekturplan mit LAN, DMZ, Git, Datenflüssen | 2, B.1 |
| 2 | Komponenten und Ports | B.1 |
| 2 | Schrittweise Inbetriebnahmecheckliste | 3.2, B.2 |
| 2 | Abnahmetests für App, Telemetrie, Alarmierung, Daten | 3.4, B.8 |
| 3 | Grafana-Dashboard und Prometheus-Abfragen | 4.1 |
| 3 | ELK Data Views, gespeicherte Suchen, Dashboards | 4.2 |
| 3 | Mattermost-Routing mit Firing und Resolved | 4.3, B.7 |
| 3 | Platform-Runbook mit Diagnose, Massnahmen, Erfolgskriterien | 4.4, B.3 |
| 4 | Security-Scan mit Bewertung | 5, B.4 |
| 4 | Secrets und Berechtigungen | 5, B.4 |
| 4 | Risikoliste mit Massnahmen | B.5 |
| 4 | Backup, Restore-Nachweis, RTO/RPO | 6, B.6 |
| 5 | Incident Report mit Zeitlinie und Belegen | 7.1, B.9 |
| 5 | Known Issues und Eskalationswege | 7.2, B.3 |
| 5 | Betriebsübergabeprotokoll mit Verantwortlichkeiten | 7.3, B.10 |
| 5 | Ausgefülltes Abnahmeprotokoll | B.8 |

## Anhang B Detaildokumente

<!-- ANHANG -->

Im PDF folgen hier die Detaildokumente B.1 bis B.10. Im Repository sind es die in den Kapiteln verlinkten Dateien.
