#!/usr/bin/env bash
# LM1 (Monitoring-Zentrale) einrichten: Prometheus, Alertmanager, Blackbox, Node Exporter, Grafana mit Alarmen.
# Voraussetzung: LM2 ist eingerichtet und die Webhook-Dateien liegen in secrets/ (deploy.sh kopiert sie).
# Wiederholbar: Konfiguration wird neu erzeugt, Daten-Volumes bleiben.
#
#   ./setup.sh          beim ersten Lauf: .env anlegen und anhalten (Adressen prüfen)
#   ./setup.sh --yes    .env übernehmen und alles starten
set -euo pipefail
cd "$(dirname "$0")"
HERE=$PWD
# shellcheck source=../lib.sh
. ../lib.sh

YES=0
for a in "$@"; do
  case $a in
    --yes|-y) YES=1 ;;
    *) die "Unbekannte Option: $a" ;;
  esac
done

ENV_FILE=$HERE/.env
init_docker
ensure_env
if [[ $FRESH == 1 && $YES == 0 ]]; then
  ok ".env aus .env.example angelegt: $ENV_FILE"
  warn "Bitte LM1_IP und LM2_IP prüfen, dann erneut mit --yes starten."
  exit 3
fi

if [[ -z ${GRAFANA_ADMIN_PASSWORD:-} ]] && volume_exists monitoring_grafana-data; then
  warn "Grafana-Volume existiert schon: Das neue GRAFANA_ADMIN_PASSWORD gilt erst nach einem Reset
  (docker exec saii-grafana grafana cli admin reset-admin-password <pw>)."
fi
fill_secret GRAFANA_ADMIN_PASSWORD
load_env
: "${LM1_IP:?LM1_IP fehlt in .env}" "${LM2_IP:?LM2_IP fehlt in .env}"
LM1_BIND=${LM1_BIND:-0.0.0.0}
case $LM1_BIND in 100.*) warn "LM1_BIND=$LM1_BIND ist eine Tailscale-Adresse: Ohne Tailscale startet der Stack nicht. Empfohlen: 0.0.0.0" ;; esac
export GRAFANA_URL=${GRAFANA_URL:-http://${LM1_IP}:3000}
runtime_env LM1_BIND GRAFANA_URL

# --- Webhooks von LM2 -------------------------------------------------------------------------
for f in webhook_grafana webhook_alertmanager; do
  [[ -s secrets/$f ]] || die "secrets/$f fehlt. Zuerst LM2 einrichten, dann die Datei von
  deploy/lm2/secrets/ hierher kopieren (oder deploy.sh verwenden)."
done
chmod 700 secrets; chmod 644 secrets/webhook_*

# --- Konfiguration mit Adressen erzeugen ------------------------------------------------------
render templates/prometheus.yml   generated/prometheus.yml
render templates/mattermost.yaml  generated/alerting/mattermost.yaml
render templates/usecases.yaml    generated/alerting/usecases.yaml
ok "Konfiguration für LM2_IP=$LM2_IP in generated/ erzeugt"

# --- Sicherung von LM2 abholen ----------------------------------------------------------------
# Eigener Schlüssel nur dafür; deploy.sh trägt ihn auf LM2 mit command= und restrict ein.
mkdir -p generated/textfile; chmod 755 generated/textfile
[[ -f $HOME/.ssh/saii_backup ]] || { mkdir -p "$HOME/.ssh"; ssh-keygen -q -t ed25519 -N "" -C "saii-backup@$(hostname)" -f "$HOME/.ssh/saii_backup"; }
cron_set "$HERE/backup-holen.sh" "27 * * * *"

# --- Starten ----------------------------------------------------------------------------------
info "Monitoring-Stack"
dc up -d --remove-orphans
dc restart grafana prometheus alertmanager >/dev/null   # geänderte Konfiguration sicher einlesen
wait_for 90 "Prometheus" curl -sf "http://${LM1_IP}:9090/-/ready"
wait_for 120 "Grafana" curl -sf "http://${LM1_IP}:3000/api/health"

# --- Prüfen -----------------------------------------------------------------------------------
sleep 20   # erster Scrape
curl -s "http://${LM1_IP}:9090/api/v1/targets" | python3 -c '
import json, sys
bad = 0
for t in json.load(sys.stdin)["data"]["activeTargets"]:
    h = t["health"]; bad += h != "up"
    mark = "✔" if h == "up" else "✘"
    print("  %s %-22s %-50s %s" % (mark, t["labels"]["job"], t["scrapeUrl"], h))
if bad: print(f"  {bad} Ziel(e) nicht erreichbar: Firewall lan0 → dmz0 (Ports 8080, 9100) und LM2 prüfen")'

rules=$(curl -s -u "admin:${GRAFANA_ADMIN_PASSWORD}" "http://${LM1_IP}:3000/api/v1/provisioning/alert-rules" \
        | python3 -c 'import json,sys
try: print(", ".join(r["title"] for r in json.load(sys.stdin)))
except Exception: print("")' || true)
if [[ -n $rules ]]; then ok "Grafana-Alarmregeln: $rules"
else warn "Grafana-Regeln nicht abfragbar (Admin-Passwort aus einem älteren Volume?). In Grafana unter Alerting prüfen."; fi

echo
ok "LM1 fertig"
cat <<T
  Grafana     ${GRAFANA_URL}   (admin, Passwort GRAFANA_ADMIN_PASSWORD in .env)
  Prometheus  http://${LM1_IP}:9090
T
"${DOCKER[@]}" ps --filter name=saii- --format '  {{.Names}}\t{{.Status}}'
