# Runbooks LM2

> **Nachweis-Stand des Kurstags.** Gültig ist das zusammengeführte [Platform-Runbook](../RUNBOOK.md); Pfade wie `~/zeiterfassung-lm2` oder `~/elk-stack` gelten seit dem 04.12.2026 nicht mehr (jetzt `~/saii-deploy`).

Kurze Schritt-für-Schritt-Anleitungen zu den Alerts in
[`lm2-monitoring/prometheus/alerts.yml`](lm2-monitoring/prometheus/alerts.yml).
Zuständig: Team `platform`. Grafana (Port 3000) und Prometheus (Port 9090, Seite `/alerts`) laufen auf LM1 und sind nur intern erreichbar.

## LM2 Node down
Alert `LM2NodeDown` (critical): Prometheus erreicht den Node Exporter seit einer Minute nicht.

1. In Prometheus unter *Status → Target health* prüfen, ob `lm2-node` auf DOWN steht.
2. Auf LM2: `sudo docker ps`. Läuft `saii-node-exporter` nicht, mit `sudo docker start saii-node-exporter` starten.
3. Läuft der Container, aber das Target bleibt DOWN: `sudo docker logs saii-node-exporter` lesen.
4. Ursache dokumentieren.
5. Prüfen, ob der Alert wieder auf *Resolved* wechselt.

## LM2 RAM hoch
Alert `LM2HighMemoryUsage` (warning): RAM-Auslastung seit fünf Minuten über 85 %.

1. In Grafana prüfen, seit wann und wie schnell der Wert steigt (RAM-Verlauf).
2. Auf LM2 `free -h` ausführen.
3. Verursacher suchen: `ps aux --sort=-%mem` (erste Zeilen) oder `top` und mit `M` nach Speicher sortieren.
4. Container prüfen: `sudo docker stats --no-stream`.
5. Ursache dokumentieren. Fehlerhaften Prozess oder Container nur bei Bedarf kontrolliert neu starten.
6. Prüfen, ob der Alert wieder auf *Resolved* wechselt.

## LM2 CPU hoch
Alert `LM2HighCpuUsage` (warning): CPU-Auslastung seit fünf Minuten über 85 %.

1. In Grafana prüfen, seit wann die CPU-Auslastung hoch ist (CPU-Verlauf).
2. Auf LM2 mit `top` oder `htop` den verursachenden Prozess suchen.
3. Docker-Container mit `sudo docker stats --no-stream` kontrollieren.
4. Ursache dokumentieren.
5. Fehlerhaften Prozess oder Container nur bei Bedarf kontrolliert neu starten.
6. Prüfen, ob der Alert wieder auf *Resolved* wechselt.

## LM2 Festplatte voll
Alert `LM2DiskAlmostFull` (warning): Root-Dateisystem seit zehn Minuten über 85 % belegt.

1. In Grafana (Gauge „LM2 Festplatte /") den aktuellen Wert und den Trend ansehen.
2. Auf LM2 `df -h /` ausführen.
3. Grösste Verbraucher suchen: `sudo du -xh / --max-depth=2 2>/dev/null` (Ausgabe nach Grösse lesen), typisch `/var/lib/docker`, `/var/log`, `/var/lib/rancher`.
4. Docker aufräumen, wenn es der Verursacher ist: `sudo docker system df`, danach gezielt `sudo docker image prune` (nichts löschen, was laufende Dienste brauchen; die Zeiterfassungs-Daten liegen unter `/var/lib/rancher/k3s/storage` und dürfen nicht gelöscht werden).
5. Ursache dokumentieren.
6. Prüfen, ob der Alert wieder auf *Resolved* wechselt.

## Zeiterfassung nicht bereit

Alert `ZeiterfassungNichtBereit` (critical): `/ready` auf LM2 antwortet seit einer Minute nicht mit 2xx.

1. Auf LM2 prüfen: `sudo docker ps -a --filter name=saii-zeiterfassung`
2. Log ansehen: `sudo docker logs --tail 50 saii-zeiterfassung`
3. Gestoppt oder abgestürzt: `cd ~/zeiterfassung-lm2 && sudo docker compose up -d`
4. Daten liegen im Volume `saii-ze_zeiterfassung-data`, nie mit `down -v` löschen.
5. Nach dem Neustart wechselt der Alert innerhalb von zwei Minuten auf «Behoben».

