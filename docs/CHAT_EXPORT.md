# Chat-Export: wie dieses Projekt entstanden ist

Diese Datei ersetzt das Mitlesen der ursprünglichen Chat-Sitzung. Sie hält
fest, was gebaut wurde, welche Entscheidungen warum getroffen wurden und
welche Fehler schon einmal auftraten — damit niemand zweimal danach sucht.

Vorgeschichte: Der Einzelauftrag SAII Tag 4/5 wurde am 19.09.2026 in einer
Sitzung mit Claude Code umgesetzt und abgegeben. Dieses Repo ist der saubere
Neustart als Gruppenarbeit von **Team Brandstifter** — Arno Egli, Luca Glogger
und Kiril Rothacher — mit der Anwendung als Fundament.

---

## 1. Worum es geht

Eine Zeiterfassung, die auf Kubernetes läuft und Arbeitszeiten behält, wenn
Kubernetes den Pod ersetzt. Die Kursanleitung sah den **Hermes Agent** mit
lokalem Ollama-Modell vor; verwendet wurde **Claude Code**. Das Vorgehen ist
dasselbe: planen, prüfen, umsetzen, nachweisen.

---

## 2. Was die Anwendung kann

Alles in einer Datei: `app/app.py`. Flask, keine Datenbank, kein JavaScript.

- **Stempeln** `EIN → PAUSE → ZURÜCK → AUS`, serverseitig als Zustandsautomat
  erzwungen. Ein unerlaubter Übergang gibt 409, keine stille Doppelbuchung.
- **Persistenz** append-only JSONL unter `/data/times.jsonl`, mit `flock` und
  `fsync` geschrieben. Defekte Zeilen werden beim Lesen übersprungen.
- **Korrekturen** Ein Admin kann ändern, entfernen und für andere nachtragen.
  Nichts wird überschrieben: es werden Datensätze mit `type: correction` bzw.
  `type: delete` angehängt und erst beim Lesen angewendet.
- **Rollen** `user` sieht nur eigene Einträge; `admin` zusätzlich `/admin` mit
  Filtern und Summen je Benutzer.
- **Zeitzone** gespeichert wird UTC, angezeigt und eingegeben wird Ortszeit
  (`ZE_TZ`, Vorgabe `Europe/Zurich`).
- **Healthchecks** `/health` (Liveness, kein I/O) und `/ready` (Readiness,
  prüft Schreibzugriff auf `/data`).

**Demo-Zugänge:** `kiril` / `geheim123` (admin), `anna` / `anna123` (user).
Passwörter liegen nirgends im Klartext, nur als PBKDF2-Hashes.

---

## 3. Entscheidungen und ihre Gründe

Bevor ihr etwas davon „aufräumt" — das sind die Gründe:

| Entscheidung | Grund |
|---|---|
| `strategy: Recreate` statt RollingUpdate | Der PVC ist ReadWriteOnce. Bei einem RollingUpdate wartet der neue Pod auf den Claim, den der alte hält — der Rollout bleibt hängen. |
| Korrekturen als angehängte Datensätze | Bei Arbeitszeiten muss nachvollziehbar bleiben, wer wann was geändert hat. Überschreiben würde das zerstören. |
| Kein JavaScript in der Oberfläche | Die CSP ist `default-src 'self'` ohne `unsafe-inline`. Inline-Handler werden blockiert. Lieber eine Bestätigungsseite als eine aufgeweichte CSP. |
| `Cache-Control: no-store` | Ohne das zeigt der Zurück-Knopf eine veraltete Seite mit falschen Schaltflächen; ein Klick darauf endet in 409. |
| 3 Replicas trotz ReadWriteOnce | Kursvorgabe. Funktioniert auf einem Einzelknoten, weil RWO mehrere Pods auf demselben Node erlaubt — auf mehreren Nodes nicht. |
| Nachträge prüfen die Reihenfolge nicht | Sonst liesse sich eine kaputte Abfolge gar nicht reparieren. Bewusst so. |

---

## 4. Fehler, die schon auftraten

Alle behoben — aber die Ursachen sind lehrreich und können wiederkommen:

| Symptom | Ursache | Lehre |
|---|---|---|
| „Method Not Allowed" | GET auf eine reine POST-Route nach Zurück/Neuladen | Fehlerseiten für 400/403/404/405/409 abfangen |
| Erfasste Zeit aktualisiert sich nicht | Zweimal `EIN` ohne Ende dazwischen überschrieb den Startzeitpunkt — Stunden verschwanden | Offene Intervalle schliessen, nicht überschreiben |
| Zeiten passen nicht zur Uhr | Alles lief in UTC statt Ortszeit (2 h im Sommer) | UTC speichern, Ortszeit anzeigen |
| Löschen tut nichts | `<button>` in einem `<a>` ist ungültiges HTML; Safari schickte GET statt POST | Niemals interaktive Elemente verschachteln |
| Keine Rückfrage vor dem Löschen | `onsubmit` wurde von der eigenen CSP blockiert | Bestätigung serverseitig lösen |
| Nach dem Pflicht-Passwortwechsel führt Zurück wieder auf das Passwortformular, ein weiteres Zurück auf den Login | Die Seiten prüften nicht, ob sie im aktuellen Zustand noch passen; Ergebnisseiten kamen direkt aus einem POST | Jede Seite prüft beim Aufruf, ob sie gerade gilt, sonst Umleitung; nach jedem POST umleiten |
| „Die ganze App läuft nicht mehr" | Nur der Port-Forward war abgestürzt, die App lief weiter | Zuerst `kubectl get pods` und Logs, dann die App verdächtigen |

Zwei weitere Stolpersteine beim Shell-Umgang, beide durch `$` in den
PBKDF2-Hashes: zsh liest `$H:a` als History-Modifier (`${H}` schreiben),
und Docker Compose interpoliert `$` (als `$$` schreiben). Beide fielen nur
auf, weil der Login danach wirklich ausprobiert wurde.

---

## 5. Arbeitsweise, die sich bewährt hat

- **Erst reproduzieren, dann ändern.** Jeder Fehler oben wurde zuerst
  nachgestellt — im Log, im Test oder im echten Browser.
- **Nach jeder Änderung die Tests.** Sie fanden mehrfach echte Defekte.
- **Im echten Browser gegenprüfen.** Zwei Fehler waren nur dort sichtbar.
- **Keine Behauptung ohne Beleg.** HTTP-Code, Logzeile oder Testlauf zeigen.

---

## 6. Stand bei der Übernahme

- **128 Tests, 0 Fehler** (`python3 app/test_app.py`)
- Anwendung lief auf lokalem minikube und über `docker compose`
- `prod`-Overlay war serverseitig validiert, aber nie wirklich ausgerollt
- Monitoring und Alarmierung: **nicht umgesetzt**, nur geplant

## 7. Was sich für den Homeserver geändert hat

| Vorher | Jetzt |
|---|---|
| minikube (Entwicklungswerkzeug) | **k3s** als Dienst, übersteht Neustarts |
| `registry.hfi.local` (Platzhalter) | **ghcr.io/kirukiril/zeiterfassung** |
| kein Ingress | **Traefik-Ingress** im prod-Overlay, Host noch anzupassen |

Nicht übernommen wurden Video, Abgabe-ZIP, das persönliche Abgabedokument
und die Skripte zur Videoaufnahme — die gehören zum Einzelauftrag, nicht
in die Gruppenarbeit.
