# Kontext für Claude Code — SAII Zeiterfassung, Team Brandstifter

Diese Datei wird beim Öffnen des Repos automatisch geladen und bringt jede
neue Sitzung auf denselben Stand.

**Antworte auf Deutsch.** Commits auf Deutsch nach Conventional Commits
(siehe «Commit-Nachrichten» unten): Betreffzeile knapp, Begründung im Rumpf —
nicht nur *was*, sondern *warum*.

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

Das Secret enthält nur die **Start-Benutzer**. Alle weiteren legen Admins in
der App unter `/admin/benutzer` an; dort werden auch Passwortwechsel verlangt
oder Einmal-Passwörter vergeben,
Rollen geändert und Benutzer deaktiviert. Diese Änderungen liegen append-only
in `/data/users.jsonl` und haben Vorrang vor dem Secret.

## Starten

```bash
docker compose up --build           # schnell, http://localhost:8080
python3 app/test_app.py             # 227 Tests, müssen alle grün sein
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
| Benutzer werden bei jeder Anfrage aus der Datei gelesen | Drei Pods teilen `users.jsonl`; ein Cache in einem Pod kennt Benutzer nicht, die ein anderer angelegt hat |
| Zurücksetzen auf zwei Wegen | *Wechsel verlangen*: altes Passwort gilt für einen Login, danach Pflicht zum Wechsel. *Einmal-Passwort*: altes gilt sofort nicht mehr, für vergessene oder bekannt gewordene Passwörter. Kein Admin kennt je ein echtes Passwort |
| Passwort-Reset beendet Sitzungen | Die Sitzung trägt eine Prüfsumme des Hashes; nach einem Reset passt sie nicht mehr |
| Jede Aktion endet mit einer Umleitung (Post/Redirect/Get) | Neu laden oder Zurück schickt kein Formular doppelt ab; das Einmal-Passwort wird genau einmal angezeigt |
| Pflicht-Wechsel unter eigener Adresse `/passwort/neu` | Die Seite existiert nur, solange der Wechsel aussteht; Zurück führt danach zur Startseite |
| Notfall ohne Admin | `users.jsonl` umbenennen → es gelten wieder nur die Benutzer aus dem Secret |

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

`develop` ist der Standard-Branch und bleibt lauffähig. Jede Änderung über
einen Branch `feature/<kurz>` oder `fix/<kurz>` und einen Pull Request nach
`develop`, Review durch jemand anderen als den Autor, erst dann Merge. Secrets nie ins Repository. Kein Arbeitspaket gilt als fertig ohne
Nachweis: Testlauf, Logzeile oder Screenshot.

### Commit-Nachrichten

Ab Dezember 2026 gilt [Conventional Commits](https://www.conventionalcommits.org/de/v1.0.0/).
Ältere Commits bleiben, wie sie sind; die Historie wird nicht umgeschrieben.

```
<typ>[(scope)]: <betreff>

<rumpf: was und warum>
```

| Typ | Wofür |
|---|---|
| `feat` | neue Funktion der Zeiterfassung oder der Umgebung |
| `fix` | Fehlerbehebung |
| `docs` | Doku, Tagesabgaben, Diagramme, Word- und PDF-Dateien |
| `ci` | Build, Image, Deploy-Skripte (`deploy/`, `k8s/`), Pipelines |
| `test` | Tests nachgeliefert oder angepasst |
| `refactor` | Umbau ohne geänderte Wirkung |
| `perf` | schneller oder sparsamer |
| `style` | nur Formatierung |
| `chore` | alles andere, z.B. `.gitignore`, Aufräumen |
| `revert` | Commit zurücknehmen |

- Scope optional und klein: `app`, `k8s`, `deploy`, `tag10`, `ze-3` …
- Betreff klein, Imperativ, ohne Punkt: `fix(app): doppelten login nach zurück verhindern`
- Ein Feature mit seinen Tests ist **ein** `feat`-Commit, kein separater `test`.
- Releases: `ci(k8s): prod-overlay auf image 1.5 umstellen`
- Kein «Add files via upload»: Dateien über einen Branch mit eigener
  Nachricht hinzufügen, nicht über den Upload-Knopf auf GitHub.
