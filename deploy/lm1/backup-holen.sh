#!/usr/bin/env bash
# Neueste Sicherung von LM2 nach LM1 holen, damit sie einen Totalausfall von LM2 übersteht.
# Läuft stündlich per Cron (eingerichtet von setup.sh). Der Schlüssel ~/.ssh/saii_backup darf auf LM2
# nur «backup.sh --neueste» ausführen (Eintrag in authorized_keys mit command= und restrict, von deploy.sh).
#
#   ./backup-holen.sh      Sicherung nach ~/saii-backup-lm2/<zeitstempel>.tar holen
#
# Aufbewahrung: BACKUP_KEEP_DAYS (Vorgabe 7).
set -euo pipefail
cd "$(dirname "$0")"
HERE=$PWD
# shellcheck source=../lib.sh
. ../lib.sh
ENV_FILE=$HERE/.env
load_env

ZIEL=${BACKUP_DIR:-$HOME/saii-backup-lm2}
KEEP=${BACKUP_KEEP_DAYS:-7}
KEY=$HOME/.ssh/saii_backup
[[ -f $KEY ]] || die "$KEY fehlt (wird von setup.sh angelegt)"
umask 077
mkdir -p "$ZIEL"

tmp=$ZIEL/.unterwegs.tar
ssh -i "$KEY" -o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=accept-new \
  "${LM2_SSH_USER:-vmadmin}@${LM2_IP}" > "$tmp"
name=$(tar -tf "$tmp" | head -1 | cut -d/ -f1)
[[ $name =~ ^20[0-9]{6}-[0-9]{6}$ ]] || { rm -f "$tmp"; die "unerwarteter Inhalt von LM2"; }
# Prüfsummen schon hier kontrollieren, nicht erst beim Restore
chk=$(mktemp -d); trap 'rm -rf "$chk"' EXIT
tar -xf "$tmp" -C "$chk"
(cd "$chk/$name" && sha256sum -c --quiet SHA256SUMS) || { rm -f "$tmp"; die "Prüfsummen falsch: $name"; }
mv "$tmp" "$ZIEL/$name.tar"
ok "Sicherung $name von LM2 geholt ($(du -h "$ZIEL/$name.tar" | cut -f1))"

find "$ZIEL" -maxdepth 1 -name '20*.tar' -mtime +"$KEEP" -delete
# Zeitpunkt der Sicherung (nicht der Abholung) für Prometheus (Node Exporter, Textfile-Collector):
# Bleibt die Sicherung auf LM2 stehen, holt LM1 immer dieselbe, und der Alarm BackupVeraltet greift.
gesichert=$(date -d "${name:0:8} ${name:9:2}:${name:11:2}:${name:13:2}" +%s)
tf=$HERE/generated/textfile
mkdir -p "$tf"; chmod 755 "$tf"
printf '# HELP saii_backup_last_success_timestamp_seconds Letzte geprüfte Sicherung von LM2 auf LM1\n# TYPE saii_backup_last_success_timestamp_seconds gauge\nsaii_backup_last_success_timestamp_seconds %s\n' \
  "$gesichert" > "$tf/backup.prom.tmp"
chmod 644 "$tf/backup.prom.tmp"; mv "$tf/backup.prom.tmp" "$tf/backup.prom"
