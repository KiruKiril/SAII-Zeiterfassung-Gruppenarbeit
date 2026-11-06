# SAII Zeiterfassung — Team Brandstifter

**Team Brandstifter · Klasse 26A**
Arno Egli · Luca Glogger · Kiril Rothacher
Zeiterfassung auf Kubernetes, Zielumgebung Homeserver mit k3s

![Netzwerkplan](docs/bilder/00-netzwerkplan.jpg)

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
| [`Brandstifter_26A_SAII_AblaufProjekt.docx`](Brandstifter_26A_SAII_AblaufProjekt.docx) | Abgabe zur Kurzplanung |
| [`docs/Netzwerkplan.svg`](docs/Netzwerkplan.svg) | Netzwerkplan |

---

## Schnellstart

```bash
docker compose up --build      # http://localhost:8080
```

| Benutzer | Passwort | Rolle |
|---|---|---|
| `kiril` | `geheim123` | admin |
| `anna` | `anna123` | user |

## Tests

```bash
python3 -m venv .venv && .venv/bin/pip install -r app/requirements.txt
.venv/bin/python app/test_app.py      # 227 Tests
```

## Auf dem Homeserver (k3s)

```bash
curl -sfL https://get.k3s.io | sh -
sudo cp /etc/rancher/k3s/k3s.yaml ~/.kube/config && sudo chown $USER ~/.kube/config

docker build -t ghcr.io/kirukiril/zeiterfassung:1.0 app/
docker push ghcr.io/kirukiril/zeiterfassung:1.0

./k8s/make-secret.sh ze-prod "kiril:<passwort>:admin" "anna:<passwort>:user"
kubectl apply -k k8s/overlays/prod
kubectl -n ze-prod rollout status deploy/zeiterfassung
```

Das Secret legt nur die Start-Benutzer an. Weitere Benutzer, Passwort-Resets,
Rollen und Deaktivierungen verwalten Admins in der App unter **Benutzer verwalten**.

Der Ingress-Host in `k8s/overlays/prod/ingress.yaml` ist noch ein Platzhalter
(`zeiterfassung.homeserver.local`) und muss angepasst werden.

---

## Oberfläche

| Stempeln | Admin-Ansicht | Löschen |
|---|---|---|
| ![Stempeln](docs/bilder/01-stempeln.jpg) | ![Admin](docs/bilder/02-admin-filter.jpg) | ![Löschen](docs/bilder/03-loeschen-rueckfrage.jpg) |

## Ablauf

![Ablauf](docs/bilder/04-ablauf.jpg)

---

## Zusammenarbeit

`main` bleibt lauffähig. Jede Änderung über einen Branch, Review vor dem
Merge, Secrets nie ins Repository. Kein Arbeitspaket gilt als fertig ohne
Nachweis.
