# Betriebsübergabeprotokoll Plattform Zeiterfassung

Checkliste Punkt 5. Übergabe der Plattform auf LM1/LM2 in den Betrieb. Grundlage: [Runbook](RUNBOOK.md),
[Inbetriebnahme](../deploy/INBETRIEBNAHME.md), [Architektur](ARCHITEKTUR.md), [Security](SECURITY.md).

| | |
|---|---|
| System | Zeiterfassung mit Monitoring, Logging und Alarmierung |
| Umgebung | Smartlearn: LM1 `li264-vmLM1` (LAN), LM2 `li264-vmLM2` (DMZ) |
| Stand | Release-Tag: ________ · Commit: ________ |
| Übergabedatum | ________ |

## 1 Verantwortlichkeiten

> Vom Team auszufüllen. Vorschlag: pro Bereich eine verantwortliche und eine vertretende Person.

| Bereich | Umfang | Verantwortlich | Vertretung |
|---|---|---|---|
| Plattform LM2 | Zeiterfassung, Mattermost, ELK, Updates (`setup.sh`) | | |
| Monitoring LM1 | Prometheus, Grafana, Alertmanager, Regeln | | |
| Alarm-Bereitschaft | Kanal `alerts` beobachten, Stufe 1 der [Eskalation](RUNBOOK.md#eskalation) | | |
| Sicherung und Restore | Backup-Alarm, Restore-Übung | | |
| Anwendung | Code, Tests, Image-Release (`v<version>`) | | |
| Benutzer der Zeiterfassung | Anlegen, Zurücksetzen, Deaktivieren in der App | | |
| Repository | Reviews, Merges, Issues | | |

## 2 Übergebene Zugänge

Keine Passwörter in diesem Dokument. Wo das Secret liegt, steht in [SECURITY.md](SECURITY.md#2-secrets-wo-liegt-was).

| Zugang | Wie | Übergeben an | Erledigt |
|---|---|---|---|
| SSH `vmadmin` auf LM1/LM2 | eigener SSH-Schlüssel in `~/.ssh/authorized_keys` | | ☐ |
| Tailscale (Zugriff von eigenen Geräten) | Einladung ins Tailnet | | ☐ |
| Grafana `admin` | `GRAFANA_ADMIN_PASSWORD` in `~/saii-deploy/lm1/.env` | | ☐ |
| Mattermost Admin | `MM_ADMIN_USER`/`MM_ADMIN_PASSWORD` in `~/saii-deploy/lm2/.env`, sonst eigenes Konto im Team `brandstifter` | | ☐ |
| Zeiterfassung Admin | eigenes Konto mit Rolle `admin`, angelegt in der App | | ☐ |
| GitHub-Repository | Collaborator mit Schreibrecht | | ☐ |
| Lehrperson | GitHub `ryogeswaran` (Einladung offen) | | ☐ |

## 3 Betriebsunterlagen

| Dokument | Inhalt | Geprüft |
|---|---|---|
| [RUNBOOK.md](RUNBOOK.md) | Betrieb, jeder Alarm mit Prüfschritt, Massnahme, Erfolgskriterium, Known Issues, Eskalation | ☐ |
| [INBETRIEBNAHME.md](../deploy/INBETRIEBNAHME.md) | Aufbau mit einem Befehl, Abnahmetest | ☐ |
| [ARCHITEKTUR.md](ARCHITEKTUR.md) | Plan, Datenflüsse, Ports | ☐ |
| [SECURITY.md](SECURITY.md), [RISIKOLISTE.md](RISIKOLISTE.md) | Secrets, Rechte, Härtung, Risiken | ☐ |
| [Restore-Protokoll](Tag13/restore-protokoll.md) | Sicherung, Wiederherstellung, RTO/RPO | ☐ |
| [ABNAHMEPROTOKOLL.md](ABNAHMEPROTOKOLL.md) | Ergebnis der Abnahme | ☐ |

## 4 Offene Punkte zum Übergabezeitpunkt

Stand 19.12.2026, vor der Übergabe nachführen.

| Punkt | Risiko | Wer | Bis |
|---|---|---|---|
| Kibana und Prometheus ohne Anmeldung | R7 | | |
| Quell-IP hinter Funnel/Tailscale immer `172.18.0.1` | R11 | | |
| Sicherung ohne Kopie ausserhalb der Umgebung, Passwörter im Archiv | R4, R5 | | |
| Doppelte Alarme Alertmanager/Grafana | R10 | | |
| LM2 mit 1 CPU | R9 | | |

## 5 Bestätigung

| | Name | Datum | Unterschrift / Bestätigung im Teams-Kanal |
|---|---|---|---|
| Übergibt | | | |
| Übernimmt | | | |
| Übernimmt | | | |
