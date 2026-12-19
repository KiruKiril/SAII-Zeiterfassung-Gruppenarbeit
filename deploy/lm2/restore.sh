#!/usr/bin/env bash
# Wiederherstellung auf LM2 aus einer Sicherung von backup.sh.
#
#   ./restore.sh <sicherung> [--nur ze|mm] [--yes]
#   <sicherung>  Ordner ~/saii-backup/<zeitstempel> oder ein von LM1 geholtes <zeitstempel>.tar
#
# Ersetzt den Inhalt der Volumes durch den Stand der Sicherung. Alles, was danach erfasst wurde, geht verloren.
# Neue VM (Totalausfall): zuerst konfiguration.tar.gz nach ~/saii-deploy/lm2/ entpacken, setup.sh --yes,
# dann dieses Skript. Ablauf im Runbook, Abschnitt «Wiederherstellung».
set -euo pipefail
cd "$(dirname "$0")"
HERE=$PWD
# shellcheck source=../lib.sh
. ../lib.sh

SRC=${1:-}; shift || true
NUR=alle YES=0
while [[ $# -gt 0 ]]; do
  case $1 in
    --nur) NUR=${2:?ze oder mm}; shift ;;
    --yes|-y) YES=1 ;;
    *) die "Unbekannte Option: $1" ;;
  esac
  shift
done
[[ -n $SRC ]] || die "Aufruf: $0 <sicherung> [--nur ze|mm] [--yes]"

ENV_FILE=$HERE/.env
[[ -f $ENV_FILE ]] || die "$ENV_FILE fehlt. Zuerst konfiguration.tar.gz aus der Sicherung hier entpacken und setup.sh --yes ausführen."
init_docker
load_env
TOOL=alpine:3.22

# Ein tar von LM1 zuerst auspacken
if [[ -f $SRC ]]; then
  tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
  tar -xf "$SRC" -C "$tmp"
  SRC=$(find "$tmp" -mindepth 1 -maxdepth 1 -type d | head -1)
fi
SRC=$(cd "$SRC" && pwd)
info "Prüfsummen"
(cd "$SRC" && sha256sum -c --quiet SHA256SUMS) || die "Sicherung beschädigt: Prüfsummen stimmen nicht"
ok "Sicherung $(basename "$SRC") vollständig"

if [[ $YES == 0 ]]; then
  warn "Ersetzt die Daten ($NUR) durch den Stand $(basename "$SRC"). Weiter mit --yes."
  exit 3
fi

vol_restore() {   # vol_restore <volume> <datei>
  # Mit den Compose-Labels anlegen, sonst warnt Compose bei jedem Start über ein «fremdes» Volume
  volume_exists "$1" || "${DOCKER[@]}" volume create --label "com.docker.compose.project=${1%%_*}" \
    --label "com.docker.compose.volume=${1#*_}" "$1" >/dev/null
  "${DOCKER[@]}" run --rm -v "$1":/v -v "$SRC":/b:ro "$TOOL" \
    sh -c 'find /v -mindepth 1 -delete && tar -xzpf "/b/$0" -C /v' "$2"
}

start=$SECONDS
if [[ $NUR == alle || $NUR == ze ]]; then
  info "Zeiterfassung"
  dc -f zeiterfassung/compose.yaml stop >/dev/null 2>&1 || true
  vol_restore saii-ze_zeiterfassung-data zeiterfassung-data.tar.gz
  dc -f zeiterfassung/compose.yaml up -d
  wait_for 90 "Zeiterfassung" curl -sf "http://${LM2_IP}:8080/ready"
  ok "Zeiterfassung wiederhergestellt"
fi

if [[ $NUR == alle || $NUR == mm ]]; then
  info "Mattermost"
  dc -f mattermost/compose.yaml up -d postgres
  wait_for 90 "PostgreSQL" "${DOCKER[@]}" exec saii-mm-postgres pg_isready -U mattermost
  "${DOCKER[@]}" stop saii-mattermost >/dev/null 2>&1 || true
  vol_restore saii-mm_mattermost-data mattermost-data.tar.gz
  vol_restore saii-mm_mattermost-config mattermost-config.tar.gz
  "${DOCKER[@]}" exec -i saii-mm-postgres pg_restore -U mattermost -d mattermost --clean --if-exists --no-owner \
    < "$SRC/mattermost-db.dump"
  dc -f mattermost/compose.yaml up -d
  wait_for 180 "Mattermost" curl -sf "http://${LM2_IP}:8065/api/v4/system/ping"
  ok "Mattermost wiederhergestellt"
fi

ok "Wiederherstellung fertig in $((SECONDS - start)) s"
