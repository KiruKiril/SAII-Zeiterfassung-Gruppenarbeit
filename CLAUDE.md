# Kontext für Claude Code — SAII Zeiterfassung, Team Brandstifter

Diese Datei wird beim Öffnen des Repos automatisch geladen und bringt jede
neue Sitzung auf denselben Stand.

**Antworte auf Deutsch.** Commits auf Deutsch: Betreffzeile knapp, Begründung
im Rumpf — nicht nur *was*, sondern *warum*.

---

## Das Projekt

Gruppenarbeit zu dritt, Klasse 26A, Modul SAII.
Team **Brandstifter**: Arno Egli (ArnoEgli), Luca Glogger (lucaglogger),
Kiril Rothacher (KiruKiril). Eine Zeiterfassung auf
Kubernetes, die Arbeitszeiten behält, wenn Kubernetes den Pod ersetzt.
Zielumgebung ist ein **Homeserver mit k3s**.

Der Kurs sah den Hermes Agent mit lokalem Ollama-Modell vor; verwendet wird
Claude Code. Das Lernziel bleibt: planen, prüfen, umsetzen, nachweisen.

**Vor der ersten Änderung lesen:** `docs/CHAT_EXPORT.md` — dort stehen die
Entscheidungen mit Begründung und die Fehler, die schon einmal auftraten.

---

## Aufbau

```
app/          app.py (die ganze Anwendung), Dockerfile, test_app.py, hashpw.py
k8s/base/     deployment, service, pvc, kustomization
k8s/overlays/ dev (1 Replica, NodePort 30080) · prod (3 Replicas, ClusterIP, Ingress, NetworkPolicy)
docs/         Chat-Export, Netzwerkplan, Ablauf und Arbeitspakete, Bilder
```

## Zugänge für die Demo

| Benutzer | Passwort | Rolle |
|---|---|---|
| `kiril` | `geheim123` | admin |
| `anna` | `anna123` | user |

Passwörter stehen nirgends im Klartext, auch nicht in `docker-compose.yml` —
dort liegen nur PBKDF2-Hashes. Echte Secrets erzeugt `k8s/make-secret.sh`
zur Laufzeit im Cluster.

## Starten

```bash
docker compose up --build           # schnell, http://localhost:8080
python3 app/test_app.py             # 128 Tests, müssen alle grün sein
```

Auf dem Homeserver (k3s):
```bash
curl -sfL https://get.k3s.io | sh -
./k8s/make-secret.sh ze-prod "kiril:<pw>:admin" "anna:<pw>:user"
kubectl apply -k k8s/overlays/prod
```

---

## Entscheidungen, die nicht offensichtlich sind

| Entscheidung | Grund |
|---|---|
| `strategy: Recreate` | PVC ist ReadWriteOnce; ein RollingUpdate bliebe hängen |
| Korrekturen werden angehängt, nie überschrieben | Bei Arbeitszeiten muss nachvollziehbar bleiben, wer was geändert hat |
| Kein JavaScript | CSP ohne `unsafe-inline`; Bestätigungen laufen serverseitig |
| `Cache-Control: no-store` | sonst zeigt der Zurück-Knopf veraltete Schaltflächen → 409 |
| 3 Replicas trotz RWO | Kursvorgabe; trägt auf einem Einzelknoten, auf mehreren nicht |

Eine ausführlichere Fassung mit den aufgetretenen Fehlern steht in
`docs/CHAT_EXPORT.md`.

---

## Offene Arbeitspakete

Planung und Stand: `docs/Ablauf_Arbeitspakete.md`

- **AP 5** Rollout auf den Homeserver (k3s, ghcr.io, Ingress-Host anpassen)
- **AP 6** Tests in der Zielumgebung inklusive Rollback-Probe
- **AP 7** Monitoring — `/health` und `/ready` existieren bereits
- **AP 8** Alarmierung

Der Ingress-Host `zeiterfassung.homeserver.local` ist ein Platzhalter und
muss beim Aufsetzen angepasst werden. Das Image `ghcr.io/kirukiril/zeiterfassung`
existiert noch nicht — es wird in AP 5 erstmals gebaut und gepusht.

---

## Zusammenarbeit

`main` bleibt lauffähig. Jede Änderung über einen Branch `feature/<kurz>`
oder `fix/<kurz>`, Review durch jemand anderen als den Autor, erst dann
Merge. Secrets nie ins Repository. Kein Arbeitspaket gilt als fertig ohne
Nachweis: Testlauf, Logzeile oder Screenshot.
