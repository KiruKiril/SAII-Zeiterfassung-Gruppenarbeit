# SAII Zeiterfassung — Team Brandstifter

**Team Brandstifter · Klasse 26A**
Arno Egli · Luca Glogger · Kiril Rothacher
Zeiterfassung mit Monitoring, Logging und Alarmierung in der **Smartlearn-Laborumgebung** der Schule:
LM1 (Monitoring, LAN) und LM2 (Zeiterfassung, Mattermost, ELK, DMZ) hinter der IPFire-Firewall.

**Architektur, Datenflüsse und Ports:** [`docs/ARCHITEKTUR.md`](docs/ARCHITEKTUR.md) (Plan als Diagramm, wird auf GitHub direkt angezeigt).

---

## Einstieg für die Gruppe

```bash
git clone https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit.git
cd SAII-Zeiterfassung-Gruppenarbeit
claude          # CLAUDE.md wird automatisch geladen
```

| Datei | Wofür |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | Kontext für eine neue Chat-Sitzung — **zuerst** |
| [`docs/CHAT_EXPORT.md`](docs/CHAT_EXPORT.md) | Wie das Projekt entstand, Entscheidungen und bekannte Fehler |
| [`docs/Ablauf_Arbeitspakete.md`](docs/Ablauf_Arbeitspakete.md) | Arbeitspakete und Stand |
| [`docs/Tag8/`](docs/Tag8/) | Abgabe zur Kurzplanung |
| [`deploy/INBETRIEBNAHME.md`](deploy/INBETRIEBNAHME.md) | Umgebung LM1/LM2 aufbauen, Zugriff, Abnahmetest |
| [`docs/DOKU.md`](docs/DOKU.md) | **Schlussdokumentation** in 7 Kapiteln. PDF für die Abgabe: `python docs/build-doku.py` (Anleitung im Skript) |
| [`docs/ARCHITEKTUR.md`](docs/ARCHITEKTUR.md) | Netzwerk- und Architekturplan, Datenflüsse, alle Komponenten und Ports |
| [`docs/RUNBOOK.md`](docs/RUNBOOK.md) | Betrieb, Alarme, Known Issues, Eskalation |
| [`docs/SECURITY.md`](docs/SECURITY.md) · [`docs/RISIKOLISTE.md`](docs/RISIKOLISTE.md) | Scan, Secrets, Berechtigungen, Härtung, Risiken |
| [`docs/ABGABE_STAND.md`](docs/ABGABE_STAND.md) | Stand der Projektabgabe (16.01.2027) |
| [`docs/Tag10/`](docs/Tag10/) · [`Tag11/`](docs/Tag11/) · [`Tag12/`](docs/Tag12/) · [`Tag13/`](docs/Tag13/) · [`Tag14/`](docs/Tag14/) | Nachweise der Kurstage: Monitoring, ELK, Alarme, Restore, Alarmtests und Incident Report |
| [`docs/Netzwerkplan.svg`](docs/Netzwerkplan.svg) · [`docs/Tag10/architektur.svg`](docs/Tag10/architektur.svg) | frühere Pläne (Entwicklung mit k3s, Monitoring Tag 10) |

---

## Schnellstart

```bash
docker compose up --build      # http://localhost:8080
```

Nur für den **lokalen Start** mit `docker compose` (Testdaten, auch von `app/test_app.py` verwendet).
Auf LM1/LM2 gelten diese Passwörter nicht: Dort erzeugt `deploy/` zufällige Passwörter (geprüft am 19.12.2026).

| Benutzer | Passwort | Rolle |
|---|---|---|
| `kiril` | `geheim123` | admin |
| `anna` | `anna123` | user |

## Tests

```bash
python3 -m venv .venv && .venv/bin/pip install -r app/requirements.txt
.venv/bin/python app/test_app.py      # 227 Tests
```

## Betrieb in der Smartlearn-Umgebung (LM1/LM2)

Die Zeiterfassung läuft auf **LM2** als Docker-Container (`ghcr.io/kirukiril/zeiterfassung`), überwacht von **LM1**.
Aufbau und Aktualisierung mit einem Befehl vom Admin-Rechner (SSH-Zugang über Tailscale):

```bash
./deploy/deploy.sh vmlm1 vmlm2 --yes
```

| VM | Dienste |
|---|---|
| LM1 `192.168.110.60` (LAN) | Prometheus, Grafana, Alertmanager, Blackbox, Node Exporter |
| LM2 `192.168.120.60` (DMZ) | Zeiterfassung, Mattermost, Elasticsearch, Kibana, Logstash, Filebeat, Node Exporter |

Alarme gehen nach Mattermost (Team `brandstifter`, Kanal `alerts`). Details: [`deploy/INBETRIEBNAHME.md`](deploy/INBETRIEBNAHME.md),
Betrieb und Störungen: [`docs/RUNBOOK.md`](docs/RUNBOOK.md).

Passwörter und Webhook-URLs liegen nur auf den VMs (`~/saii-deploy/*/.env`, `secrets/`), nie im Repo.

## Variante Kubernetes (k3s)

Die Manifeste unter `k8s/` stammen aus der ersten Projektphase (Kursaufgabe Kubernetes, `ze-dev`/`ze-prod`).
In der Smartlearn-Umgebung werden sie nicht verwendet, laufen aber auf jedem k3s-Knoten:

```bash
./k8s/make-secret.sh ze-prod "kiril:<passwort>:admin" "anna:<passwort>:user"
kubectl apply -k k8s/overlays/prod
kubectl -n ze-prod rollout status deploy/zeiterfassung
```

Der Ingress-Host in `k8s/overlays/prod/ingress.yaml` ist ein Platzhalter.

## Benutzer

Das Secret bzw. `ZE_USERS` legt nur die Start-Benutzer an. Weitere Benutzer, Passwort-Resets,
Rollen und Deaktivierungen verwalten Admins in der App unter **Benutzer verwalten**.

---

## Oberfläche

| Stempeln | Admin-Ansicht | Löschen |
|---|---|---|
| ![Stempeln](docs/bilder/01-stempeln.jpg) | ![Admin](docs/bilder/02-admin-filter.jpg) | ![Löschen](docs/bilder/03-loeschen-rueckfrage.jpg) |

## Ablauf

![Ablauf](docs/bilder/04-ablauf.jpg)

---

## Zusammenarbeit

`main` bleibt lauffähig. Jede Änderung über einen Branch und einen Pull
Request, Review vor dem Merge, Secrets nie ins Repository. Kein Arbeitspaket
gilt als fertig ohne Nachweis. Ablauf und Regeln: [`CLAUDE.md`](CLAUDE.md#zusammenarbeit).
