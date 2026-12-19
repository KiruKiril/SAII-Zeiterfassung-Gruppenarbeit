# Restore-Protokoll (Tag 13: Backup und Restore)

Team Brandstifter · 19.12.2026 · Uhrzeiten MEZ · Commit-Stand: `main` nach PR #19 (`3f41cbd`)

**Was gesichert wird und warum:** Die Container werden **nicht** gesichert, sie entstehen aus Image und Repo neu.
Gesichert werden die Daten in den Volumes und die Passwörter, ohne die die Daten nach einem Neuaufbau nicht passen.
Details und Befehle: [Runbook, Backup und Wiederherstellung](../RUNBOOK.md#backup).

| Daten | Volume | Verfahren |
|---|---|---|
| Buchungen und Benutzer der Zeiterfassung | `saii-ze_zeiterfassung-data` | tar, Container ~1 s pausiert (JSONL, keine halbe Zeile) |
| Mattermost-Datenbank | `saii-mm_postgres-data` | `pg_dump` im laufenden Betrieb |
| Mattermost-Dateien und -Konfiguration | `saii-mm_mattermost-data`, `-config` | tar |
| Passwörter, Webhooks | `~/saii-deploy/lm2/.env`, `secrets/` | tar |

Wohin und wie oft: stündlich auf LM2 (`~/saii-backup/`, 72 h), um :27 holt LM1 die neueste Sicherung ab und prüft die SHA-256-Summen (`~/saii-backup-lm2/`, 7 Tage).
Ein Alarm `BackupVeraltet` meldet sich, wenn LM1 drei Stunden lang keine neue Sicherung hat.

## Testumgebung

Beide Übungen liefen auf **frischen Test-VMs** (`deploy/test/frische-vms.sh`: zwei leere Ubuntu-Container als LM1 und LM2 auf LM1),
weil die Zeiterfassung auf der echten LM2 echte Benutzer hat und dort keine Daten gelöscht werden dürfen.
Aufgebaut mit genau denselben Skripten wie die echte Umgebung (`./deploy/deploy.sh t-lm1 t-lm2 --yes`).

## Übung 1: Daten auf LM2 verloren, LM2 läuft weiter

Skript: [`deploy/test/restore-uebung.sh`](../../deploy/test/restore-uebung.sh)

| # | Schritt | Zeit | Befehl / Beobachtung |
|---|---|---|---|
| 1 | Ausgangslage festhalten | 11:19:01 | Admin stempelt **EIN**, Nachricht «Übung: vor der Sicherung» in Mattermost. **Vorher: 1 Buchung, 4 Posts** |
| 2 | Sicherung erstellen | 11:19:02 | `~/saii-deploy/lm2/backup.sh` → `Sicherung …/20261219-101902 (252K)` |
| 3 | Änderung nach der Sicherung | 11:19:05 | Admin stempelt **PAUSE**, Nachricht «NACH der Sicherung». **Nachher: 2 Buchungen, 5 Posts** |
| 4 | Schaden | 11:19:06 | `docker rm -f` der drei Container, `docker volume rm` der vier Daten-Volumes. `/ready`: **nicht erreichbar** |
| 5 | Wiederherstellen | 11:19:06 | `restore.sh ~/saii-backup/20261219-101902 --yes`: Prüfsummen ok, Volumes zurück, `pg_restore` |
| 6 | Dienste starten | 11:19:42 | startet `restore.sh` selbst. `Wiederherstellung fertig in 35 s`, `/ready`: **200** |
| 7 | Daten vergleichen | 11:19:43 | **1 Buchung, 4 Posts** = Stand von Schritt 1. «vor der Sicherung» ist da, «NACH der Sicherung» fehlt. Status wieder **EIN** (PAUSE erneut möglich, HTTP 302) |

**Ergebnis:** Restore funktioniert. Alles bis zur Sicherung ist zurück, die Änderung danach fehlt wie erwartet. Dauer des Restores: **35 s**.

## Übung 2: LM2 komplett verloren

Ablauf genau nach [Runbook, «LM2 ganz verloren»](../RUNBOOK.md#wiederherstellung). LM1 diente als Admin-Rechner.

| # | Schritt | Zeit | Befehl / Beobachtung |
|---|---|---|---|
| 1 | Ausgangslage | 11:21:21 | **Vorher: 2 Buchungen, 5 Posts**. Neueste Sicherung auf LM1: `20261219-102027.tar` |
| 2 | Schaden | 11:21:22 | Test-LM2 mit allen Volumes gelöscht (`docker rm -f -v t-lm2`) |
| 3 | Neue LM2 | 11:21:30 | leere Ubuntu-VM, nur SSH-Zugang, **kein Docker** |
| 4 | Sicherung holen | 11:21:33 | `ssh lm1 'cat ~/saii-backup-lm2/20261219-102027.tar' \| ssh lm2 'cat > ~/restore.tar'` |
| 5 | Konfiguration zurück | 11:21:33 | `konfiguration.tar.gz` nach `~/saii-deploy/lm2/` (alte `.env` und Webhooks) |
| 6 | Aufbauen | 11:21:33–11:32:40 | `./deploy/deploy.sh lm1 lm2 --yes`: Docker installiert, alle Images geladen, Exit 0. Keine neuen Passwörter erzeugt |
| 7 | Daten zurück und prüfen | 11:32:40–11:33:16 | `restore.sh ~/restore.tar --yes` (36 s). **Nachher: 2 Buchungen, 5 Posts**, `/ready` 200, Webhook 200, alle Prometheus-Ziele **up** |

**Ergebnis:** Vollständiger Wiederaufbau in **11 min 46 s**, davon gut 10 min Downloads (Docker, Images) und 36 s eigentlicher Restore.

Beim Test gefunden und behoben:
- Kibana meldete «healthy», bevor der Import der gespeicherten Suchen ging → Import wird jetzt bis 3 min wiederholt.
- Eine neue LM2 hat einen neuen SSH-Hostschlüssel → `deploy.sh` trägt ihn über die Admin-Verbindung bei LM1 ein.
- Nach dem Neuaufbau sichert LM2 ihren leeren Zustand, und LM1 holt ihn als «neueste» → Runbook verlangt, den Stand vor dem Ausfall zu wählen.

## Prüfung auf der echten LM2 (ohne Datenverlust)

Nach dem Ausrollen von `main` auf LM1/LM2 am 19.12.2026 um 12:37. Die echten Daten wurden nicht verändert:
Die Sicherung wurde in ein **separates Volume** wiederhergestellt und daraus eine zweite Zeiterfassung auf `127.0.0.1:18080` gestartet.

| Prüfung | Ergebnis |
|---|---|
| erste Sicherung auf LM2 | `20261219-113739` (272 KB), Prüfsummen ok |
| Kopie auf LM1 | `~/saii-backup-lm2/20261219-113739.tar`, Prüfsummen beim Abholen ok |
| `times.jsonl`, `users.jsonl` Original gegen Wiederhergestellt | gleiche SHA-256 (`02fc66b2…`, `8b9b9c73…`), je 6 Zeilen |
| Zeiterfassung aus der Sicherung gestartet | `/ready` **200** |
| Mattermost-Dump lesbar (`pg_restore -l`) | 103 Tabellen |
| Cron | LM2 `17 * * * * backup.sh`, LM1 `27 * * * * backup-holen.sh` |
| Prometheus | Alter der Sicherung 62 s, Regel `BackupVeraltet` geladen (inactive) |

Test-Volume und Test-Container danach entfernt. Die echte Zeiterfassung lief durchgehend (`/ready` 200).

## RTO und RPO

| | Ziel | Gemessen / erreicht | Begründung |
|---|---|---|---|
| **RPO** Datenverlust, Daten kaputt | ≤ 1 h | ≤ 1 h | stündliche Sicherung |
| **RPO** LM2 ganz verloren | ≤ 2 h | ≤ 1 h 10 min | Sicherung um :17, Kopie auf LM1 um :27 |
| **RTO** Daten kaputt, LM2 läuft | ≤ 15 min | **35 s** Restore + ~5 min Diagnose | Übung 1 |
| **RTO** LM2 ganz verloren | ≤ 1 h | **11 min 46 s** + Bereitstellen der VM | Übung 2 |

Die Zeiterfassung dient der Lohnabrechnung: Eine Stunde verlorene Stempelungen lässt sich von Hand nachtragen (Admin → Nachtragen), ein halber Tag kaum. Deshalb stündlich statt täglich; die Datenmenge ist klein (unter 1 MB pro Sicherung).

**Verbesserungsvorschlag:** Die Sicherung zusätzlich **verschlüsselt ausserhalb der Smartlearn-Umgebung** ablegen (z. B. `age`-verschlüsselt auf das Team-OneDrive).
Heute liegen Original und Kopie in derselben Umgebung (Risiko R4), und das Archiv enthält Passwörter im Klartext (R5).
Für ein kürzeres RTO bei Totalausfall die Images auf LM1 vorhalten (lokale Registry), dann fallen die 10 min Download weg.

Risiken: [Risikoliste](../RISIKOLISTE.md), R1 bis R6.
