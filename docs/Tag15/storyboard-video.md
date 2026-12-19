# Storyboard Video-Proof (max. 5 min)

Abgabe als `Brandstifter_26A_SAII_Video.mp4`. Inhalt nach Checkliste Punkt 6. Doku, Video und Repository zeigen denselben Release-Stand.

**Vor der Aufnahme**
- **Keine Secrets zeigen:** kein `.env`, kein `secrets/`, keine Webhook-URL, kein Passwortfeld mit Inhalt. Browser-Autofill aus.
- **Keine echten Kundendaten:** Die Zeiterfassung auf LM2 hat echte Benutzer. Für das Video einen Testbenutzer `video` anlegen und nur dessen Buchungen zeigen. Die Admin-Liste nicht zeigen oder unscharf machen.
- **Vorbereitung:** Tabs vorbereiten (Grafana, Kibana, Mattermost `alerts`, Terminal mit SSH auf LM2), Schrift gross, Benachrichtigungen aus.
- **Störung:** Der Ausfall ist kontrolliert (Container stoppen). UC1 braucht 5 min bis FIRING, deshalb die Wartezeit schneiden und die Uhrzeit im Bild lassen.

| # | Zeit | Bild | Sprecher | Beleg im Bild |
|---|---|---|---|---|
| 1 | 0:00–0:20 | GitHub: Release-Seite `v<final>`, Commit-ID. Terminal: `git describe` | Release und Umgebung nennen: «Release …, LM1 im LAN, LM2 in der DMZ der Smartlearn-Umgebung» | Tag, Commit, `hostname` beider VMs |
| 2 | 0:20–0:50 | Architekturplan (DOKU Kapitel 2), dann `./deploy/deploy.sh vmlm1 vmlm2 --yes` (Ausschnitt, beschleunigt) | Wie die Plattform aufgebaut und ausgerollt wird | Abschluss «Umgebung eingerichtet» |
| 3 | 0:50–1:30 | Zeiterfassung über Funnel: Login als `video`, ein- und ausstempeln, Korrektur | Die Anwendung | Buchung erscheint |
| 4 | 1:30–2:00 | Grafana «LM2 Kundenmonitoring», Prometheus Targets alle UP | Metriken | Dashboard mit Zeitachse |
| 5 | 2:00–2:30 | Kibana Discover, gespeicherte Suche «Zeiterfassung – Fehler und Warnungen» | Logsuche | Treffer mit Zeitstempel |
| 6 | 2:30–3:40 | `sudo docker stop saii-zeiterfassung` → Mattermost FIRING UC1 → Runbook-Link öffnen → Prüfschritte → `sudo docker start saii-zeiterfassung` → RESOLVED | Störung diagnostizieren, beheben, Resolved nachweisen | FIRING und RESOLVED mit Uhrzeit |
| 7 | 3:40–4:40 | Restore: Stand anzeigen (`ls ~/saii-backup`), Testbuchung von `video` löschen bzw. Volume-Restore nach Runbook «Wiederherstellung», danach Buchung wieder da | Recovery | Vorher/Nachher der Testbuchung |
| 8 | 4:40–5:00 | Abnahmeprotokoll, Repo | Zusammenfassung, wo die Doku liegt | – |

**Use-Case-Videos (Tag 12):** zusätzlich max. 1 min pro Person zu den Use Cases. Vorschlag zur Aufteilung:
- Kiril: UC1 und UC5
- Arno: UC2 und UC3
- Luca: UC4 und SSH

Die Abläufe stehen in [`../Tag14/alarmtests.md`](../Tag14/alarmtests.md).

**Offen:** Wer nimmt auf, wer schneidet, Termin. Restore im Video nur auf einer Test-Umgebung oder nur mit Testdaten, nie mit echten Volumes von LM2.
