# Security: Scan, Secrets, Berechtigungen, Härtung

Kapitel «Security» der Abgabe (Checkliste Punkt 4). Stand 19.12.2026.
Die Risiken mit Bewertung stehen in der [Risikoliste](RISIKOLISTE.md), die Wiederherstellung im [Restore-Protokoll](Tag13/restore-protokoll.md).

**Grundsätze**
1. **Keine Secrets im Repo.** Passwörter, Schlüssel und Webhook-URLs erzeugt `deploy/` bei der Einrichtung zufällig. Sie bleiben auf der jeweiligen VM.
2. **Nur öffnen, was gebraucht wird.** Dienste ohne Anmeldung lauschen auf `127.0.0.1` oder nur auf der DMZ-Adresse.
3. **Wenig Rechte.** Die App läuft im Container nicht als root, der Backup-Zugang darf nur eine Sicherung lesen.
4. **Prüfen statt hoffen.** Jedes Image-Release läuft durch Tests und einen Trivy-Scan.

## 1 Security-Scan (Trivy)

Scanner `aquasec/trivy:0.69.0` (Schwachstellen und Secrets), 19.12.2026.

| Image | Debian-Pakete | davon behebbar | Python-Pakete | Secrets |
|---|---|---|---|---|
| `ghcr.io/kirukiril/zeiterfassung:1.4` | 292 (0 kritisch, 63 hoch) | 12 hohe: glibc, OpenSSL, zlib, zstd, shadow | 8 (Flask 3.1.0, pip) | 0 |
| `…:1.5` (gehärtet, PR #22) | 202 (0 kritisch, 51 hoch) | 0 | 0 | 0 |

**Bewertung**
- Es gibt keine kritischen Lücken. Alle behebbaren Lücken sind in 1.5 behoben.
- Die 202 übrigen Funde betreffen Pakete des Debian-Basisimages, für die es noch keinen Fix gibt (u. a. util-linux, ncurses, perl).
  Die App ruft keines davon auf. Sie braucht kein QUIC, keine Mounts und keine Shell-Programme. Der Container läuft als uid 10001.
- **Massnahme auf Dauer:** Der Workflow [`image`](../.github/workflows/image.yml) baut jedes Release neu, und neue Debian-Fixes kommen dabei automatisch mit.
  Er bricht ab, wenn eine **kritische** Lücke behebbar ist.

## 2 Secrets: wo liegt was

Alle Werte entstehen bei der Einrichtung (`deploy/lm1/setup.sh`, `deploy/lm2/setup.sh`). Im Repo steht nur die Vorlage `.env.example` ohne Werte.

| Secret | Ort | Erzeugt von | Rechte | Wer liest es | In der Sicherung |
|---|---|---|---|---|---|
| `SECRET_KEY` (Sitzungen der App) | LM2 `~/saii-deploy/lm2/.env` | `setup.sh`, Zufall | 600 vmadmin | Container `saii-zeiterfassung` | ja (`konfiguration.tar.gz`) |
| `ZE_USERS` (Start-Benutzer, nur PBKDF2-Hashes) | LM2 `.env` | `setup.sh` | 600 | App | ja |
| Admin-Passwort der App | LM2 `secrets/ze_admin_password` (nur bei Neuaufbau) | `setup.sh`, Zufall | 600 in Ordner 700 | Betrieb | ja |
| `POSTGRES_PASSWORD` | LM2 `.env` | Zufall | 600 | Mattermost, PostgreSQL | ja |
| `MM_ADMIN_PASSWORD` | LM2 `.env` | Zufall | 600 | Betrieb (Anmeldung Mattermost) | ja |
| `KIBANA_ENCRYPTION_KEY` (verschlüsselt Connectors und Rules) | LM2 `.env` | Zufall | 600 | Kibana | ja |
| Webhooks Grafana, Alertmanager, Kibana | LM2 `secrets/webhook_*`, Kopie der ersten zwei auf LM1 `secrets/` | Mattermost über `setup.sh`, `deploy.sh` kopiert | 644 in Ordner 700 | Grafana, Alertmanager, Weiterleiter | ja |
| `GRAFANA_ADMIN_PASSWORD` | LM1 `~/saii-deploy/lm1/.env` | Zufall (auf der laufenden LM1 am 19.12. neu gesetzt, vorher Demo-Passwort) | 600 | Betrieb, `setup.sh` (API) | nein, LM1 wird bei Verlust neu aufgebaut |
| SSH-Schlüssel für die Sicherung | LM1 `~/.ssh/saii_backup` | `lm1/setup.sh` | 600 | Cron `backup-holen.sh` | nein |
| Kubernetes-Secret (nur k3s-Variante) | im Cluster, Namespace `ze-prod` | `k8s/make-secret.sh` zur Laufzeit | RBAC des Clusters | Pods | – |

**Wer hat Zugriff:** nur wer sich als `vmadmin` auf LM1/LM2 anmelden kann (siehe 3). Die Sicherungen auf LM2 und die Kopien
auf LM1 liegen in Ordnern mit Rechten 700. Sie enthalten die `.env` und deshalb Passwörter (Risiko R5).

**Bewusst akzeptiert:** Die Webhook-Dateien sind 644, weil Grafana und Alertmanager im Container unter einem eigenen Benutzer lesen.
Auf LM2 schützt der Ordner (700) sie, auf LM1 liegt die gerenderte Grafana-Konfiguration mit Webhook (`generated/alerting/mattermost.yaml`) lesbar für lokale Benutzer.
Auf beiden VMs gibt es nur den Benutzer `vmadmin`.

## 3 Berechtigungen

### Anwendungen

| Dienst | Anmeldung | Rollen |
|---|---|---|
| Zeiterfassung | Benutzername + Passwort (PBKDF2), Sitzung mit Prüfsumme des Hashes, CSRF-Schutz, Login-Bremse 5 Versuche/Minute pro IP | `admin`: alle Daten, Benutzer verwalten. `user`: nur eigene Buchungen. Admins sehen nie ein Passwort |
| Grafana | `admin` + Zufallspasswort, Registrierung aus (`GF_USERS_ALLOW_SIGN_UP=false`) | nur Admin |
| Mattermost | Admin + Zufallspasswort, Team `brandstifter` | Team-Mitglieder lesen `alerts`. Die Webhooks sind auf diesen Kanal gesperrt (`--lock-to-channel` in `lm2/setup.sh`) |
| Kibana, Prometheus | **keine** (Kibana Basic ohne `xpack.security`, Prometheus ohne Auth) | jeder, der sie erreicht. Schutz nur über das Netz (Risiko R7) |
| Elasticsearch | keine | nur `127.0.0.1` auf LM2 |

### Betriebssystem und SSH

| Zugang | Rechte | Bemerkung |
|---|---|---|
| Benutzer `vmadmin` auf LM1/LM2 | `sudo` ohne Passwort (Vorlage der Schule) | nötig für Docker. Das Team meldet sich nur mit SSH-Schlüssel an |
| SSH-Schlüssel des Teams | voll | in `~/.ssh/authorized_keys` |
| Schlüssel `adm-remote@sladm-sr20.smartlearn.lan` | voll | stammt aus der VM-Vorlage der Schule (Smartlearn-Betrieb), bewusst belassen |
| Schlüssel `saii-backup@li264-vmLM1` auf LM2 | **nur** `backup.sh --neueste` (`restrict,command=…`) | LM1 kann damit keine Shell öffnen und nichts verändern (geprüft: `ssh … id` liefert nur das Tar) |
| Container `saii-zeiterfassung` | uid 10001, kein pip | Volume `/data` gehört uid 10001 |
| Filebeat | root im Container | liest `/var/log` und Docker-Logs des Hosts, nur lesend eingebunden |

### Netz

| VM | Port | Dienst | Bindung | Anmeldung | Erreichbar von |
|---|---|---|---|---|---|
| LM2 | 8080 | Zeiterfassung | alle | ja | DMZ, LAN, Tailnet, **Internet über Funnel** (`https://li264-vmlm2.tail4f14cb.ts.net`) |
| LM2 | 8065 | Mattermost | alle | ja | DMZ, LAN, Tailnet |
| LM2 | 5601 | Kibana | alle | **nein** | DMZ, LAN, Tailnet (IPFire leitet von aussen nichts weiter) |
| LM2 | 5044 | Logstash (Beats) | DMZ-Adresse | nein | Hosts in LAN/DMZ, die Logs schicken |
| LM2 | 9100 | Node Exporter | DMZ-Adresse | nein | Prometheus auf LM1 |
| LM2 | 9200, 9600, 5000 | Elasticsearch, Logstash-API, Test-Eingang | `127.0.0.1` | – | nur LM2 selbst |
| LM1 | 3000 | Grafana | alle | ja | LAN, Tailnet |
| LM1 | 9090 | Prometheus | alle | **nein** | LAN, Tailnet |
| LM1 | 9100 | Node Exporter | alle | nein | LAN, Tailnet |
| LM1 | 9093 | Alertmanager | `127.0.0.1` | – | nur LM1 |
| beide | 22 | SSH | alle | Schlüssel | LAN/DMZ, Tailnet |

## 4 Härtung: Vorher und Nachher

| # | Massnahme | Vorher | Nachher | Beleg |
|---|---|---|---|---|
| H1 | Secrets aus dem Repo | Grafana-Passwort `saii-demo` in den Compose-Dateien von Tag 10/12 | `deploy/` erzeugt alle Passwörter zufällig in `.env` | PR #14, #17 |
| H2 | Grafana-Admin auf der laufenden LM1 | Demo-Passwort aus dem Repo gültig (Login mit `saii-demo` → 200) | Zufallspasswort, `saii-demo` → **401** | 19.12., siehe unten |
| H3 | Images gepinnt | `grafana/grafana:latest`, `prom/prometheus:latest`, `prom/node-exporter:latest` (Tag 10/12) | jede Version fest, z. B. `grafana/grafana:13.3.1`, `prom/prometheus:v3.16.0` | `deploy/*/compose.yaml` |
| H4 | Ports minimiert | Node Exporter auf LM2 auf allen Adressen (`9100:9100`, Tag 10) | Node Exporter und Beats-Eingang nur auf der DMZ-Adresse. Elasticsearch, Logstash-API und Test-Eingang lauschen seit Tag 11 nur auf `127.0.0.1` | Tabelle Netz |
| H5 | App-Image | 12 behebbare hohe Lücken, pip im Image | Updates beim Bauen, ohne pip, uid 10001 | Trivy oben, PR #22 |
| H6 | Lieferkette | Image von Hand mit persönlichem Token gepusht | Workflow baut, testet, scannt und pusht. Actions auf Commit-SHA gepinnt | PR #22 |
| H7 | Backup-Zugang | – | eingeschränkter Schlüssel, Prüfsummen, Ordner 700 | PR #19 |
| H8 | Alarme bei Missbrauch | – | SSH-Fehlversuche und UC4 (abgelehnte Zugriffe) melden in Mattermost | [Alarmtests](Tag14/alarmtests.md) |

Beleg H2, Prüfung auf LM1 (Ausgabe ohne Passwort):

```
neu: 200     ← Anmeldung mit dem neuen Passwort aus .env
demo: 401    ← Anmeldung mit saii-demo abgewiesen
600 .env
```

## 5 Offene Punkte

| Punkt | Risiko | Vorschlag |
|---|---|---|
| Kibana und Prometheus ohne Anmeldung | R7 | `xpack.security` in Elasticsearch/Kibana einschalten (in der Basic-Lizenz enthalten). Dafür brauchen Logstash, Kibana und der Weiterleiter eigene Benutzer. Prometheus nur auf `127.0.0.1` und Zugriff über Grafana |
| Quell-IP hinter Funnel/Tailscale ist immer `172.18.0.1` | R11 | Reverse Proxy mit `X-Forwarded-For` vor der App, oder Docker mit `userland-proxy: false` |
| Sicherung enthält Passwörter, keine Kopie ausserhalb der Umgebung | R4, R5 | Archiv mit `age` verschlüsseln und verschlüsselt ausserhalb von Smartlearn ablegen |
| Demo-Passwort steht noch in alten Tagesabgaben | R8 | in `docs/Tag10–12` durch einen Platzhalter ersetzen ([#12](https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/issues/12)) |
