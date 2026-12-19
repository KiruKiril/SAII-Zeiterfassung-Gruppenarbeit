#!/usr/bin/env bash
# LM2 (DMZ) einrichten: Zeiterfassung, Node Exporter, Mattermost (inkl. Team, Kanal, Webhooks), ELK mit Kibana-Alarmen.
# Wiederholbar: Was schon existiert, bleibt bestehen. Daten-Volumes werden nie gelöscht.
#
#   ./setup.sh          beim ersten Lauf: .env anlegen und anhalten (Adressen prüfen)
#   ./setup.sh --yes    .env übernehmen und alles starten
#   ./setup.sh --skip-elk   ohne ELK (z. B. zum Testen auf schwacher Hardware)
set -euo pipefail
cd "$(dirname "$0")"
HERE=$PWD
# shellcheck source=../lib.sh
. ../lib.sh

YES=0; SKIP_ELK=0
for a in "$@"; do
  case $a in
    --yes|-y) YES=1 ;;
    --skip-elk) SKIP_ELK=1 ;;
    *) die "Unbekannte Option: $a" ;;
  esac
done

ENV_FILE=$HERE/.env
init_docker
ensure_env
if [[ $FRESH == 1 && $YES == 0 ]]; then
  ok ".env aus .env.example angelegt: $ENV_FILE"
  warn "Bitte LM2_IP prüfen, dann erneut mit --yes starten."
  exit 3
fi

umask 077
mkdir -p secrets

# --- Secrets erzeugen (nur wenn leer) ---------------------------------------------------------
fill_secret SECRET_KEY
fill_secret POSTGRES_PASSWORD saii-mm_postgres-data
fill_secret MM_ADMIN_PASSWORD
fill_secret KIBANA_ENCRYPTION_KEY
load_env
if [[ -z ${ZE_USERS:-} ]]; then
  if volume_exists saii-ze_zeiterfassung-data; then
    warn "ZE_USERS leer, Volume saii-ze_zeiterfassung-data existiert: bestehende Benutzer in users.jsonl gelten weiter."
  fi
  pw=$(python3 -c 'import secrets;print(secrets.token_urlsafe(12))')
  hash=$(python3 - "$pw" <<'P'
import hashlib, os, sys
salt = os.urandom(16); it = 240_000
print(f"pbkdf2_sha256${it}${salt.hex()}${hashlib.pbkdf2_hmac('sha256', sys.argv[1].encode(), salt, it).hex()}")
P
)
  set_env ZE_USERS "${ZE_ADMIN_USER}:${hash}:admin"
  printf '%s\n' "$pw" > secrets/ze_admin_password
  ok "Zeiterfassung: Admin «${ZE_ADMIN_USER}» angelegt, Passwort in secrets/ze_admin_password"
  load_env
fi

# Leere Bind-Adressen füllen. Weboberflächen auf allen Schnittstellen (0.0.0.0): erreichbar im Schulnetz
# und, falls vorhanden, über Tailscale, ohne von Tailscale abzuhängen. Schutz nach aussen macht die IPFire.
: "${LM2_IP:?LM2_IP fehlt in .env}"
APP_BIND=${APP_BIND:-0.0.0.0} MM_BIND=${MM_BIND:-0.0.0.0} KIBANA_BIND=${KIBANA_BIND:-0.0.0.0} \
NODE_BIND=${NODE_BIND:-$LM2_IP} LOGSTASH_BIND=${LOGSTASH_BIND:-$LM2_IP} FILEBEAT_HOSTNAME=${FILEBEAT_HOSTNAME:-$(hostname)}
case $KIBANA_BIND in 0.0.0.0|127.0.0.1) KIBANA_LOCAL=127.0.0.1 ;; *) KIBANA_LOCAL=$KIBANA_BIND ;; esac
runtime_env APP_BIND MM_BIND KIBANA_BIND NODE_BIND LOGSTASH_BIND FILEBEAT_HOSTNAME

# --- 1 Zeiterfassung --------------------------------------------------------------------------
info "Zeiterfassung (ghcr.io/kirukiril/zeiterfassung:${ZE_TAG})"
dc -f zeiterfassung/compose.yaml up -d
wait_for 90 "Zeiterfassung /ready" curl -sf "http://${LM2_IP}:8080/ready"

# --- 2 Node Exporter --------------------------------------------------------------------------
# Auf der ersten Installation wurde er mit «docker run» gestartet (ohne Compose-Projekt): dann nicht anfassen.
if "${DOCKER[@]}" inspect saii-node-exporter >/dev/null 2>&1 \
   && [[ $("${DOCKER[@]}" inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' saii-node-exporter) != saii-node ]]; then
  warn "saii-node-exporter existiert schon (nicht aus deploy/), wird nicht ersetzt."
else
  info "Node Exporter"
  dc -f node-exporter/compose.yaml up -d
  wait_for 30 "Node Exporter :9100" curl -sf "http://${NODE_BIND}:9100/metrics"
fi

# --- 3 Mattermost -----------------------------------------------------------------------------
info "Mattermost"
dc -f mattermost/compose.yaml up -d
mm() { "${DOCKER[@]}" exec saii-mattermost mmctl --local "$@"; }
wait_for 180 "Mattermost" mm system status

# Namen aus einer mmctl-JSON-Ausgabe lesen (mmctl kann mehrere JSON-Blöcke hintereinander ausgeben)
names() {
  python3 -c '
import json, sys
field = sys.argv[1]; txt = sys.stdin.read(); dec = json.JSONDecoder(); i = 0; out = []
while i < len(txt):
    if txt[i].isspace(): i += 1; continue
    try: v, i = dec.raw_decode(txt, i)
    except ValueError: break
    out += v if isinstance(v, list) else [v]
for o in out:
    if isinstance(o, dict) and field in o: print(o[field])' "$1"
}

if mm user list --all --json 2>/dev/null | names username | grep -qx "$MM_ADMIN_USER"; then
  ok "Mattermost-Admin «$MM_ADMIN_USER» existiert"
else
  mm user create --username "$MM_ADMIN_USER" --email "$MM_ADMIN_EMAIL" --password "$MM_ADMIN_PASSWORD" --system-admin >/dev/null
  ok "Mattermost-Admin «$MM_ADMIN_USER» angelegt (Passwort: MM_ADMIN_PASSWORD in .env)"
fi

if mm team list --json 2>/dev/null | names name | grep -qx "$MM_TEAM"; then
  ok "Team «$MM_TEAM» existiert"
else
  mm team create --name "$MM_TEAM" --display-name "$MM_TEAM_DISPLAY" >/dev/null
  ok "Team «$MM_TEAM» angelegt"
fi
mm team users add "$MM_TEAM" "$MM_ADMIN_USER" >/dev/null 2>&1 || true

if mm channel list "$MM_TEAM" --json 2>/dev/null | names name | grep -qx "$MM_CHANNEL"; then
  ok "Kanal «$MM_CHANNEL» existiert"
else
  mm channel create --team "$MM_TEAM" --name "$MM_CHANNEL" --display-name "$MM_CHANNEL" >/dev/null
  ok "Kanal «$MM_CHANNEL» angelegt"
fi
mm channel users add "$MM_TEAM:$MM_CHANNEL" "$MM_ADMIN_USER" >/dev/null 2>&1 || true

# Ein Webhook pro Absender, auf den Kanal beschränkt. Die URL steht nur in secrets/webhook_<name>.
webhook() {
  local display=$1 file=secrets/webhook_$2 id
  if [[ -s $file ]]; then ok "Webhook «$display»: $file vorhanden"; return; fi
  id=$(mm webhook list "$MM_TEAM" --json 2>/dev/null | python3 -c '
import json, sys
name = sys.argv[1]; txt = sys.stdin.read(); dec = json.JSONDecoder(); i = 0
while i < len(txt):
    if txt[i].isspace(): i += 1; continue
    try: v, i = dec.raw_decode(txt, i)
    except ValueError: break
    for o in (v if isinstance(v, list) else [v]):
        if isinstance(o, dict) and o.get("display_name") == name and "channel_locked" in o:
            print(o["id"]); sys.exit()' "$display" || true)
  if [[ -z $id ]]; then
    id=$(mm webhook create-incoming --channel "$MM_TEAM:$MM_CHANNEL" --user "$MM_ADMIN_USER" \
           --display-name "$display" --description "Alarme von $display" --lock-to-channel --json \
         | names id | head -1)
    [[ -n $id ]] || die "Webhook «$display» konnte nicht angelegt werden"
  fi
  printf 'http://%s:8065/hooks/%s\n' "$LM2_IP" "$id" > "$file"
  chmod 644 "$file"   # lesbar für den Container-Benutzer; der Ordner secrets/ bleibt 700
  ok "Webhook «$display» → $file"
}
webhook Alertmanager alertmanager
webhook Grafana grafana
webhook Kibana kibana

# --- 4 ELK ------------------------------------------------------------------------------------
if [[ $SKIP_ELK == 1 ]]; then
  warn "ELK übersprungen (--skip-elk)"
else
  info "ELK-Stack (Start dauert einige Minuten)"
  dc -f elk/compose.yaml up -d
  health() { [[ $("${DOCKER[@]}" inspect -f '{{.State.Health.Status}}' "$1" 2>/dev/null) == healthy ]]; }
  wait_for 600 "Kibana" health saii-kibana
  export KIBANA="http://${KIBANA_LOCAL}:5601"
  # «healthy» kommt manchmal, bevor die Saved-Objects-API antwortet: Import bis zu 3 Minuten wiederholen
  wait_for 180 "Kibana-Import" curl -sf -X POST "$KIBANA/api/saved_objects/_import?overwrite=true" \
       -H 'kbn-xsrf: setup' --form file=@elk/kibana/gespeicherte-suchen.ndjson
  ok "Kibana: Data View logs-*, gespeicherte Suchen und Dashboard importiert"
  bash elk/kibana-alerting.sh
fi

# --- 5 Sicherung --------------------------------------------------------------------------------
info "Sicherung"
cron_set "$HERE/backup.sh" "17 * * * *"
"$HERE/backup.sh"

# --- Übersicht --------------------------------------------------------------------------------
echo
ok "LM2 fertig"
cat <<T
  Zeiterfassung  http://${LM2_IP}:8080
  Mattermost     http://${LM2_IP}:8065   (Team ${MM_TEAM}, Kanal ${MM_CHANNEL}, Admin ${MM_ADMIN_USER})
  Kibana         http://${LM2_IP}:5601
  Für LM1:       secrets/webhook_grafana und secrets/webhook_alertmanager nach deploy/lm1/secrets/ kopieren
                 (deploy.sh macht das automatisch)
T
"${DOCKER[@]}" ps --filter name=saii- --format '  {{.Names}}\t{{.Status}}'
