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

Nur für den **lokalen Start** mit `docker compose` (Testdaten, auch von `app/test_app.py` verwendet).
Auf LM1/LM2 gelten diese Passwörter nicht: Dort erzeugt `deploy/` zufällige Passwörter (geprüft am 19.12.2026).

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

Drei Personen arbeiten gleichzeitig am Projekt, teils mit Claude Code. Diese
Regeln gelten für **alle**, Menschen wie Claude.

### Die fünf Regeln

1. **`main` ist der Standard-Branch und bleibt lauffähig.** Niemand committet oder pusht direkt auf `main`.
2. **Jede Änderung läuft über einen Branch und einen Pull Request** nach `main`, auch kleine Doku-Korrekturen.
3. **Review durch jemand anderen als den Autor**, erst dann Merge. Wer reviewt, merged.
4. **Nie Force-Push auf `main`, nie `main` umschreiben.** Den eigenen, noch nicht gemergten Branch nur mit `--force-with-lease` überschreiben (siehe «Saubere Historie»).
5. **Secrets nie ins Repo.** Passwörter, Webhook-URLs und Schlüssel stehen nur in `.env` und `secrets/` auf den VMs.

Kein Arbeitspaket gilt als fertig ohne Nachweis: Testlauf, Logzeile oder
Screenshot, im PR oder unter `docs/`.

### Ablauf

```bash
git switch main
git pull --ff-only                       # immer vom aktuellen Stand ausgehen
git switch -c feature/<kurz>             # oder fix/<kurz>
# … ändern, testen …
git add <dateien>
git commit -S --signoff                  # Nachricht nach «Commit-Nachrichten» unten
git push -u origin feature/<kurz>
gh pr create --base main                 # oder auf GitHub «Compare & pull request»
```

- Ein Thema pro Branch und PR. Lieber zwei kleine PRs als einen grossen.
- PR-Beschreibung: *Warum*, *Was*, *Nachweis*.
- Ist `main` weitergelaufen: `git rebase origin/main`, dann mit
  `--force-with-lease=<branch>:<erwarteter-sha>` pushen.
- Nach dem Merge: Branch löschen, lokal `git switch main && git pull --ff-only`.
- Zuständigkeit über Issues: Wer ein Issue anfängt, weist es sich zu
  (Milestone «Projektabgabe 09.01.2027»).

### Umgebung LM1/LM2

Die VMs zeigen den Stand von `main`. Ausgerollt wird **nach dem Merge**:
`./deploy/deploy.sh vmlm1 vmlm2 --yes`. Wer zum Testen einen Branch
ausrollt, vermerkt das im PR. Änderungen von Hand auf den VMs gehen verloren,
immer erst im Repo ändern.

### Für Claude Code

- Vor jeder Änderung `git fetch` und vom aktuellen `origin/main` aus einen
  Branch anlegen. Die Historie kann sich durch andere geändert haben.
- Jede Änderung endet als Pull Request nach `main`. Mergen nur, wenn die
  Person es ausdrücklich sagt; Reviewer nicht ungefragt eintragen.

### Commit-Nachrichten

Jede Commit-Nachricht ist ein Eintrag im Changelog. Sie beantwortet zwei
Fragen: **Was ändert sich für die Person, die das Ergebnis nutzt?** und
**Warum?** Welche Datei, welche Funktion, welche Zeile — das steht im Diff,
nicht in der Nachricht. Es gilt [Conventional Commits](https://www.conventionalcommits.org/de/v1.0.0/),
geschrieben auf Deutsch.

```
<typ>[(scope)][!]: <betreff>

[rumpf: ein Satz, höchstens zwei]

[BREAKING CHANGE: <was man anpassen muss>]
[refs: #<ticket>]
```

Beispiel:

```
feat(admin): benutzer in der app anlegen, zurücksetzen und deaktivieren

Lass Admins Benutzer selbst verwalten, statt für jeden neuen Benutzer das Secret neu zu erzeugen.

refs: #6
```

#### Typ

Massstab ist immer das **letzte Release** (Tag `v1.x`), nicht `main`.

| Typ | Wofür | Im Changelog |
|---|---|---|
| `feat` | neue Funktion, die man sieht oder nutzt | Features |
| `fix` | Fehler in einem **bereits ausgelieferten** Release behoben | Bug Fixes |
| `perf` | gleiches Verhalten, messbar schneller oder sparsamer | Performance |
| `revert` | früheren Commit zurücknehmen | Reverts |
| `refactor` | Umbau ohne geänderte Wirkung, oder Korrektur an noch nicht Ausgeliefertem | — |
| `style` | nur Formatierung, keine Wirkung | — |
| `test` | Tests ergänzt oder angepasst, Produkt unverändert | — |
| `docs` | Doku, Tagesabgaben, Diagramme, Word- und PDF-Dateien | — |
| `ci` | Build, Image, Deploy-Skripte (`deploy/`, `k8s/`), Pipelines | — |
| `chore` | alles andere, z.B. `.gitignore`, Abhängigkeiten, Aufräumen | — |

- **`fix` nur für Ausgeliefertes.** Ein Fehler, der im laufenden Zyklus
  entstand und noch in keinem Release war, ist kein `fix`: in den Commit
  einfalten, der ihn eingeführt hat, oder als `refactor` committen. Ein
  Bug-Ticket allein macht noch keinen `fix`.
- **Ein Feature mit seinen Tests ist ein `feat`-Commit.** Später
  nachgelieferte Tests sind ein eigener `test`-Commit.
- **Mehrere Typen in einem Commit** heisst: aufteilen.
- Releases: `ci(k8s): prod-overlay auf image 1.5 umstellen`

#### Scope

Optional, aber erwünscht. Ein Bereich, den Lesende wiedererkennen: `app`,
`admin`, `k8s`, `deploy`, `alerting`, `tag10`. Keine Ticketnummern, keine
Klassen- oder Dateinamen.

#### Betreff

- **Kleingeschrieben**, ausser Marken (Grafana, Kibana, Mattermost,
  Kubernetes) und Abkürzungen (API, VM, LM2, RAM).
- **Imperativ**: «anlegen», «entfernen», «umstellen» — nicht «angelegt»,
  «entfernt».
- **Ohne den Typ verständlich**: `fix: button` sagt nichts,
  `fix(app): doppelten login nach zurück verhindern` schon.
- Kein Punkt am Ende, keine Ticketnummer.

#### Rumpf

- **Ein Satz** ist das Ziel, **zwei** nur, wenn das *Warum* nicht in
  denselben Satz passt. Drei sind fast immer zu viel. Das *Warum* passt
  meist in einen «damit …», «weil …» oder «statt …»-Teilsatz.
- **Imperativ und aktiv**, wie der Betreff: «Leite X auf Y um», nicht
  «X wird umgeleitet» (Passiv) und nicht «X leitet jetzt um» (Zustand).
- **Zuerst die Änderung, dann das Problem** als Nebensatz — nicht den
  alten Fehler beschreiben.
- **Gegenstand ausschreiben**: nicht «es» oder «die Komponente», sondern
  wie man danach suchen würde.
- **Für wen?** Betrifft es Benutzer der Zeiterfassung, ohne Fachjargon
  schreiben. Betrifft es den Betrieb (Deploy, Monitoring), dürfen
  Begriffe der Schnittstelle vorkommen — aber nie Datei-, Klassen- oder
  Funktionsnamen.
- **Kein Rumpf** nötig, wenn der Betreff alles sagt (Release, Tippfehler,
  Formatierung, einfacher Upload).
- Den Diff nicht nacherzählen und den Betreff nicht wiederholen.
- Nachweise (Testlauf, Logzeile, Screenshot) gehören in den PR oder die
  Doku unter `docs/`, nicht in die Commit-Nachricht.

#### Tickets

Am Ende eine eigene Zeile `refs: #12` (GitHub-Issue) bzw. `refs: ZE-3`.
**Nie** `Closes #`, `Fixes #` oder `Resolves #`. Die Zeile gehört nur an
Commits, die liefern, was das Ticket verlangt — nicht an Vorarbeit oder
Aufräumen nebenbei.

#### Breaking Changes

Muss jemand etwas anpassen (Umgebungsvariable, Konfiguration,
Datenformat, Deploy-Ablauf), braucht der Commit **beide** Markierungen:
`!` nach Typ/Scope und eine Zeile `BREAKING CHANGE:` mit der Anleitung,
was zu tun ist.

```
ci(deploy)!: <was sich ändert>

BREAKING CHANGE: <Variable oder Datei> auf LM1/LM2 anpassen und setup.sh erneut ausführen.
```

#### Signieren und Autorschaft

- Jeder Commit **signiert und mit Sign-off**: `git commit -S --signoff`.
  Das Sign-off ist immer die eigene Identität aus der lokalen Git-Config.
- **Keine KI als Autor**: kein `Co-Authored-By: Claude`, kein
  «Generated with Claude Code», kein `Claude-Session:`-Link. Wer
  committet, ist verantwortlich. Ein menschlicher Co-Autor darf genannt
  werden.
- Kein «Add files via upload»: Dateien über einen Branch mit eigener
  Nachricht hinzufügen, nicht über den Upload-Knopf auf GitHub.

#### Saubere Historie

- Korrekturen an einem **noch nicht gemergten** Branch gehören in den
  ursprünglichen Commit: `git commit --amend` für den letzten,
  `git commit --fixup <sha>` plus `git rebase -i --autosquash <basis>`
  für ältere. Keine Commits wie «fix tests» oder «review-anmerkungen».
- Nach dem Umschreiben nur mit
  `git push --force-with-lease=<branch>:<erwarteter-sha>` pushen, nie mit
  `--force`.
- `main` wird nicht umgeschrieben. Die Historie bis Dezember 2026 wurde
  einmalig auf dieses Schema bereinigt; seither gilt die Regel für jeden
  neuen Commit.
