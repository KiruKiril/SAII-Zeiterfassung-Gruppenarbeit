#!/usr/bin/env bash
# Sicherung der Daten auf LM2: Zeiterfassung, Mattermost (Datenbank, Dateien, Konfiguration), .env und secrets/.
# Container werden nicht gesichert: Sie entstehen aus den Images und dem Repo neu. Gesichert werden die Volumes.
#
#   ./backup.sh            Sicherung nach ~/saii-backup/<zeitstempel>/ schreiben
#   ./backup.sh --neueste  neueste vorhandene Sicherung als tar auf stdout ausgeben (LM1 holt sie so per SSH ab)
#
# Aufbewahrung lokal: BACKUP_KEEP_HOURS (Vorgabe 72). Läuft stündlich per Cron, eingerichtet von setup.sh.
set -euo pipefail
cd "$(dirname "$0")"
HERE=$PWD
# shellcheck source=../lib.sh
. ../lib.sh

ZIEL=${BACKUP_DIR:-$HOME/saii-backup}
if [[ ${1:-} == --neueste ]]; then
  last=$(find "$ZIEL" -mindepth 1 -maxdepth 1 -type d -name '20*' 2>/dev/null | sort | tail -1)
  [[ -n $last && -f $last/SHA256SUMS ]] || die "keine vollständige Sicherung in $ZIEL"
  exec tar -cf - -C "$ZIEL" "$(basename "$last")"
fi

ENV_FILE=$HERE/.env
[[ -f $ENV_FILE ]] || die "$ENV_FILE fehlt"
init_docker
load_env
KEEP=${BACKUP_KEEP_HOURS:-72}
TOOL=alpine:3.22

ts=$(date +%Y%m%d-%H%M%S)
d=$ZIEL/$ts
umask 077
mkdir -p "$d"
chmod 700 "$ZIEL"

vol_tar() {   # vol_tar <volume> <datei>
  "${DOCKER[@]}" run --rm -v "$1":/v:ro -v "$d":/b "$TOOL" tar -czf "/b/$2" -C /v .
}

# Zeiterfassung: Daten sind JSONL-Dateien, an die angehängt wird. Für die Sekunde der Sicherung
# pausieren, damit keine halb geschriebene Zeile im Archiv landet.
"${DOCKER[@]}" pause saii-zeiterfassung >/dev/null
trap '"${DOCKER[@]}" unpause saii-zeiterfassung >/dev/null 2>&1 || true' EXIT
vol_tar saii-ze_zeiterfassung-data zeiterfassung-data.tar.gz
"${DOCKER[@]}" unpause saii-zeiterfassung >/dev/null
trap - EXIT

# Mattermost: Datenbank im laufenden Betrieb konsistent mit pg_dump, dazu Dateien und Konfiguration
"${DOCKER[@]}" exec saii-mm-postgres pg_dump -U mattermost -Fc mattermost > "$d/mattermost-db.dump"
vol_tar saii-mm_mattermost-data mattermost-data.tar.gz
vol_tar saii-mm_mattermost-config mattermost-config.tar.gz

# Passwörter und Webhooks: ohne sie passen Datenbank und Daten nach einem Neuaufbau nicht zusammen
tar -czf "$d/konfiguration.tar.gz" -C "$HERE" .env secrets

"${DOCKER[@]}" run --rm -v "$d":/b "$TOOL" chown -R "$(id -u):$(id -g)" /b
(cd "$d" && sha256sum -- *.gz *.dump > SHA256SUMS)
# SHA256SUMS zuletzt: erst damit gilt die Sicherung als vollständig
ok "Sicherung $d ($(du -sh "$d" | cut -f1))"

# Alte Sicherungen entfernen
find "$ZIEL" -mindepth 1 -maxdepth 1 -type d -mmin +$((KEEP * 60)) -exec rm -rf {} +
