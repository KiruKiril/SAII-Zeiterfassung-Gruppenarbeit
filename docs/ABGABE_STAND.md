# Stand Projektabgabe

**Abgabe: Samstag, 16.01.2027, 08:00** (verschoben, vorher 09.01.) · Kiril gibt als Gruppenchef über die Zuweisung in Teams ab · jeder Tag Verspätung 1 Note Abzug
Letzter Unterrichtstag: Freitag, 15.01.2027 (Tag 16, Präsenz, offene Fragen klären).
Grundlage: `SAII_Projektabgabe_Checkliste.pdf` (Teams, Ordner TAG11), Modulplan SAII HS2026 und die Aufträge in Teams bis Tag 15.
Offene Punkte sind GitHub-Issues im Milestone **«Projektabgabe 16.01.2027»**: <https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/milestone/1>

> **Massstab der Checkliste:** Eine fremde Fachperson muss die Plattform ohne mündliche Zusatzinformation
> prüfen, in Betrieb nehmen, betreiben und bei einem Fehler wiederherstellen können.
> Alle Dateien liegen im Teams-Projektordner und verweisen auf **denselben finalen Release-Stand**.

Stand: 19.12.2026 (nach Tag 15, Release 1.5, Sichtung Teams). Legende: ✅ erledigt · ⚠️ teilweise · ❌ offen

## Vorgaben aus Teams (gesichtet 19.12.2026)

Quelle: Zuweisung «LB 3 – Projektabgabe Zeiterfassungsplattform 26A Brandstifter», Beiträge im Kanal Allgemein (Tag 12–15) und im Kanal Brandstifter.

| Vorgabe | Stand | Was zu tun ist |
|---|---|---|
| **Repository auf git.gibb.ch**, `ryo120888` eingeladen (mind. Reporter) | ❌ | Unser Repo liegt auf GitHub. Die Lehrperson hat den GitHub-Link am 14.12. bestätigt, die Zuweisung verlangt aber git.gibb.ch. Spiegel auf git.gibb.ch anlegen und `ryo120888` einladen, oder am 15.01. klären ([#29](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/29)) |
| In der Zuweisung abgeben: `Brandstifter_26A_SAII_Doku.pdf`, `…_Video.mp4`, `…_Checkliste.docx` (Vorlage `SAII_Projektabgabe_Checkliste_v2.docx` im Anhang) | ⚠️ | Doku-PDF wird mit `docs/build-doku.py` erzeugt. Video und ausgefüllte Checkliste fehlen |
| Doku: Titelseite mit Teamname, Klasse, allen Mitgliedern, Repo-Link, Release-Tag oder Commit-ID. Aufbau nach Punkt 1 bis 5 der Checkliste | ✅ | [`DOKU.md`](DOKU.md), 7 Kapitel (Tag 15) mit Zuordnung zur Checkliste in Anhang A |
| Teams-Kanal: ein Ordner pro Tag (8 bis 15), keine leeren Dokumente, keine losen Dateien, ToDo-Liste aktuell | ❌ | Ordner `Abgaben Tag12` ist **leer**, `Tag14` und `Tag15` fehlen, Namen uneinheitlich (`Abgabe Tag13` vs. `Abgaben Tag08`) ([#11](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/11)) |
| Dateinamen nach Schema `Teamname_Klasse_SAII_…` | ⚠️ | In Teams gemischt: `INF2026A`, `HFI2026A`, `2026A`, `Tag10_…_Brandstifter`. Vorgabe-Beispiel: `Naruto_26A_SAII_Doku.pdf` |
| Jede Person baut alles in der eigenen Umgebung (wird kontrolliert, sonst Einzelnote) | ⏳ | Arno und Luca, [`Tag15/nachbau-protokoll.md`](Tag15/nachbau-protokoll.md) ([#6](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/6)) |
| Use-Case-Videos max. 1 min pro Person (Tag 12) | ❌ | Aufteilung im [Storyboard](Tag15/storyboard-video.md) ([#10](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/10)) |
| Keine Passwörter oder Tokens in Doku, Video oder Repository | ✅ | Repo bereinigt (#25). Für das Video: Regeln im Storyboard |
| Fragen bis Fr 15.01.2027 im Unterricht stellen | – | Frage git.gibb.ch vorher klären |

## Prioritäten bis 16.01.2027

Reihenfolge nach Risiko: Was eine Einzelnote oder ein ganzes Checklisten-Kapitel kostet, kommt zuerst.

| Prio | Was | Warum zuerst | Issue | Bis |
|---|---|---|---|---|
| 1 | **Eigene Umgebung pro Person** mit dem Schnellstart in [`deploy/INBETRIEBNAHME.md`](../deploy/INBETRIEBNAHME.md), Rückfragen und Fehler protokollieren («Nachbau nach Doku») | Tag 15: jede Person baut alles selbst, wird kontrolliert, sonst Einzelnote | #6, #7 | 28.12. |
| 2 | **Backup und Restore** der drei Daten-Volumes mit Restore-Protokoll (7 Schritte), Vorher-Nachher, RTO/RPO | Auftrag Tag 13, ganzes Kapitel «Recovery» fehlt | #1 | ✅ 19.12. |
| 3 | **Incident Report** mit Zeitlinie und Belegen, UC2 bis UC5 testen und alarmieren | Aufträge Tag 12 und 14, Pflicht für das Video | #4, #8 | ✅ 19.12. |
| 4 | **Security**: Scan (z. B. Trivy), Risikoliste inkl. Backup, Härtung, Übersicht Secrets und Berechtigungen | Kapitel «Security» fehlt fast ganz. Scan und Teil der Härtung erledigt | #2, #3 | 06.01. |
| 5 | **Schlussdoku in 7 Kapiteln** (Management Summary, Architektur, Installation, Betrieb, Security, Recovery, Übergabe), Architekturplan und Ports, Abnahme- und Übergabeprotokoll | baut auf 1 bis 4 auf | #5, #7, #9, #11 | 10.01. |
| 6 | **Video-Proof** (Storyboard, max. 5 min, ohne Secrets und echte Daten), Repo bereinigen, Release-Tag, formale Endkontrolle | erst wenn der Stand eingefroren ist | #10, #12 | 14.01. |

## Issues

| # | Thema | Checkliste |
|---|---|---|
| ✅ [#1](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/1) | Backup und Restore mit Nachweis, RTO und RPO | 4 |
| [#2](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/2) | Security-Scan, Risikoliste, Secrets und Berechtigungen | 4 |
| [#3](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/3) | Härtung umsetzen (Modulplan Tag 12/13) | 4 |
| ✅ [#4](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/4) | Use Cases UC2 bis UC5 alarmieren und testen | 3 |
| [#5](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/5) | Architekturplan und Ports-Tabelle aktualisieren | 2 |
| [#6](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/6) | Inbetriebnahme-Checkliste und Startanleitung für LM1/LM2 | 1, 2 |
| [#7](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/7) | Abnahmetests und Abnahmeprotokoll | 2, 5 |
| ✅ [#8](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/8) | Platform-Runbook, Known Issues und Eskalationswege | 3, 5 |
| [#9](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/9) | Betriebsübergabeprotokoll mit Verantwortlichkeiten | 5 |
| [#10](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/10) | Video Proof (Gruppe max. 5 min, Use Cases 1 min pro Person) | 6 |
| [#11](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/11) | Gesamtdokument, Projektjournal und Teams-Ordnerstruktur | alle |
| [#12](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/12) | Release-Tag, Secrets im Repo bereinigen, formale Endkontrolle | 1, Endkontrolle |

Wer ein Issue übernimmt, weist es sich auf GitHub zu. Erledigte Punkte hier auf ✅ setzen.

## 1 Projektstand und Quellcode

| Punkt | Stand | Wo / Was fehlt |
|---|---|---|
| Repository-URL und finaler Release-Tag oder Commit-ID | ⚠️ | Repo ok. `v1.5` am 19.12. veröffentlicht (ghcr.io) und auf LM2 in Betrieb. Finaler Tag für die Abgabe fehlt, Repo noch nicht auf git.gibb.ch (#29) |
| Vollständiger Quellcode, Compose- oder Kubernetes-Manifeste, Konfiguration | ✅ | `app/`, `k8s/`, `docs/Tag10–12/` |
| Build- und Startanleitung mit Voraussetzungen | ✅ | `README.md` für App und k3s, [`deploy/INBETRIEBNAHME.md`](../deploy/INBETRIEBNAHME.md) für LM1/LM2 (ein Befehl `deploy/deploy.sh`), auf leeren VMs getestet (#17). Nachbau durch Arno und Luca offen (#6) |
| Keine Passwörter, Tokens, privaten Schlüssel im Repo | ✅ | In `deploy/` alles in `.env`/`secrets/` (Zufallswerte). Demo-Passwort entfernt (#25), Demo-Logins gelten nur lokal. Details [`SECURITY.md`](SECURITY.md) |

## 2 Architektur und Inbetriebnahme

| Punkt | Stand | Wo / Was fehlt |
|---|---|---|
| Netzwerk- und Architekturplan mit LAN, DMZ, Git und Datenflüssen | ✅ | [`docs/ARCHITEKTUR.md`](ARCHITEKTUR.md): Plan mit LAN, DMZ, Internet/Funnel, GitHub/ghcr.io, 10 Datenflüsse |
| Komponenten und Ports dokumentiert | ✅ | Tabelle aller Container mit Image, Port und Bindung in [`ARCHITEKTUR.md`](ARCHITEKTUR.md#komponenten-und-ports), Sicherheitssicht in [`SECURITY.md`](SECURITY.md#netz) |
| Schrittweise Inbetriebnahmecheckliste | ✅ | [`deploy/INBETRIEBNAHME.md`](../deploy/INBETRIEBNAHME.md) mit Abnahmetest, auf leeren VMs getestet (#17). Nachbau durch Arno und Luca: [`Tag15/nachbau-protokoll.md`](Tag15/nachbau-protokoll.md) |
| Abnahmetests für App, Telemetrie, Alarmierung, Daten | ✅ | 22 Testfälle in [`ABNAHMEPROTOKOLL.md`](ABNAHMEPROTOKOLL.md) (Anwendung, Plattform, Alarmierung, Daten) |

## 3 Betrieb und Observability

| Punkt | Stand | Wo / Was fehlt |
|---|---|---|
| Grafana-Dashboard und Prometheus-Abfragen exportiert | ✅ | `docs/Tag10/lm2-monitoring/`, `docs/Tag12/lm1-monitoring/` |
| ELK Data Views, gespeicherte Suchen, Dashboards | ⚠️ | Data View und 4 Suchen in `docs/Tag11/kibana/`. Kibana-Dashboard fehlt |
| Mattermost-Routing mit Firing- und Resolved-Nachweis | ✅ | `docs/Tag12/README.md`, Screenshots `docs/bilder/tag12-*` |
| Platform-Runbook mit Diagnose, Massnahmen, Erfolgskriterien | ✅ | [`docs/RUNBOOK.md`](RUNBOOK.md): Betrieb, alle Alarme inkl. UC1–UC5, Known Issues, Eskalation |
| Alle 5 Use Cases alarmieren in Mattermost (Tag 12, «auf das nächste Mal») | ✅ | Alle 5 mit Firing und Resolved getestet: [`docs/Tag14/alarmtests.md`](Tag14/alarmtests.md). UC3 prüft Dienste statt Pods, UC5 zählt Logs |

## 4 Security und Recovery

| Punkt | Stand | Wo / Was fehlt |
|---|---|---|
| Security-Scan oder Policy-Finding mit Bewertung | ✅ | Trivy auf 1.4 und das gehärtete Image, Bewertung in [#2](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/2). Der Workflow `image` scannt jedes Release |
| Secrets und Berechtigungen beschrieben | ✅ | [`docs/SECURITY.md`](SECURITY.md): alle Secrets mit Ort und Rechten, Rollen, SSH-Schlüssel, Ports |
| Aktualisierte Risikoliste mit Massnahmen | ⚠️ | [`RISIKOLISTE.md`](RISIKOLISTE.md) mit Backup und Restore. Security-Punkte vervollständigen (#2) |
| Backup-Verfahren, Restore-Nachweis, RTO- und RPO-Bewertung | ✅ | stündlich, Kopie auf LM1, Alarm `BackupVeraltet`. [Restore-Protokoll](Tag13/restore-protokoll.md) mit 2 Übungen, RTO/RPO. Restore-Video fehlt noch |
| Härtung (Modulplan Tag 12/13) | ⚠️ | 8 Massnahmen mit Vorher/Nachher in [`SECURITY.md`](SECURITY.md), gehärtetes Image 1.5 auf LM2 in Betrieb. Offen: Kibana-Security, R11 ([#3](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/3)) |

## 5 Incident und Übergabe

| Punkt | Stand | Wo / Was fehlt |
|---|---|---|
| Incident Report mit Zeitlinie und Belegen (benotet) | ✅ | Tag 12: Ausfall (`docs/Tag12/incident-report.md`), Tag 14: Serverfehler trotz grünem `/ready` ([`docs/Tag14/incident-report.md`](Tag14/incident-report.md)), zusätzlich `docs/Tag11/root-cause-zeitleiste.md` |
| Known Issues und Eskalationswege | ✅ | [`docs/RUNBOOK.md`](RUNBOOK.md#known-issues) |
| Betriebsübergabeprotokoll mit Verantwortlichkeiten | ⚠️ | Vorlage [`UEBERGABEPROTOKOLL.md`](UEBERGABEPROTOKOLL.md). Verantwortlichkeiten und Bestätigung trägt das Team ein |
| Ausgefülltes Abnahmeprotokoll | ⚠️ | [`ABNAHMEPROTOKOLL.md`](ABNAHMEPROTOKOLL.md): Vorabnahme 19.12. ausgefüllt, Schlussabnahme auf dem Release-Stand offen |

## 6 Video Proof (max. 5 min pro Gruppe)

⚠️ [Storyboard](Tag15/storyboard-video.md) steht, Aufnahme fehlt. Inhalt laut Checkliste: Commit/Release und Umgebung nennen, Deployment und App zeigen,
Metrik, Logsuche und Mattermost-Alarm, Störung diagnostizieren, beheben und Resolved zeigen, Recovery oder Restore
zeigen. Keine Secrets und keine echten Kundendaten (die Zeiterfassung auf LM2 hat echte Benutzer!).
Zusätzlich verlangt Tag 12: Video-Proof max. 1 min pro Person zu den 5 Use Cases.

## Formale Endkontrolle (kurz vor der Abgabe)

- [ ] Dateinamen eindeutig
- [ ] Links funktionieren mit den abgegebenen Berechtigungen (Repo öffentlich oder Dozentin eingeladen?)
- [ ] Screenshots und Nachweise datiert und lesbar
- [ ] Doku und Video beziehen sich auf denselben Release-Stand
- [ ] Eine fremde Person kann die Übergabe ohne mündliche Zusatzinformation nachvollziehen

## Geplanter Aufbau der Abgabe

Abgabe in der Zuweisung: `Brandstifter_26A_SAII_Doku.pdf` (aus [`DOKU.md`](DOKU.md) mit `docs/build-doku.py`), `Brandstifter_26A_SAII_Video.mp4`, `Brandstifter_26A_SAII_Checkliste.docx`.
Im Teams-Kanal laut Zuweisung ein Ordner pro Tag (8 bis 15). Die Checkliste empfiehlt zusätzlich:
`01 Projektdateien` (inkl. Projektjournal) · `02 Architektur` · `03 Inbetriebnahme` · `04 Betrieb und Runbooks` ·
`05 Übergabe` (in der Vorlage nicht belegt) · `06 Security und Recovery` · `07 Incident Reports` · `08 Video`
