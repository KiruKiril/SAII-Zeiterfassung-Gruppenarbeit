# Gemeinsame Funktionen für deploy/lm1/setup.sh und deploy/lm2/setup.sh (wird mit «source» geladen).
# shellcheck shell=bash

info() { printf '\033[1;34m▶\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m✔\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m✘\033[0m %s\n' "$*" >&2; exit 1; }

# Docker direkt oder über sudo (auf den Kurs-VMs ist vmadmin nicht in der Gruppe docker)
init_docker() {
  local missing=()
  command -v docker >/dev/null || missing+=(docker.io docker-compose-v2)
  for c in python3 curl; do command -v "$c" >/dev/null || missing+=("$c"); done
  if [[ ${#missing[@]} -gt 0 ]]; then
    command -v apt-get >/dev/null || die "Fehlt: ${missing[*]} (bitte von Hand installieren)"
    info "Installiere ${missing[*]}"
    sudo apt-get update -qq && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${missing[@]}" >/dev/null \
      || die "Installation fehlgeschlagen: ${missing[*]}"
    sudo systemctl enable --now docker >/dev/null 2>&1 || true
  fi
  if ! docker compose version >/dev/null 2>&1 && ! sudo -n docker compose version >/dev/null 2>&1; then
    command -v apt-get >/dev/null && sudo apt-get install -y -qq docker-compose-v2 >/dev/null || true
  fi
  if docker info >/dev/null 2>&1; then DOCKER=(docker)
  elif sudo -n docker info >/dev/null 2>&1 || sudo docker info >/dev/null 2>&1; then DOCKER=(sudo docker)
  else die "Docker läuft nicht oder ist nicht erreichbar"; fi
  "${DOCKER[@]}" compose version >/dev/null 2>&1 || die "Docker Compose Plugin fehlt"
}
# Abgeleitete Werte (z. B. APP_BIND=LM2_IP) stehen in generated/runtime.env. Exportierte Variablen
# reichen nicht: «sudo docker» setzt die Umgebung zurück.
runtime_env() {
  local k; mkdir -p "$HERE/generated"; : > "$HERE/generated/runtime.env"
  for k in "$@"; do printf "%s='%s'\n" "$k" "${!k}" >> "$HERE/generated/runtime.env"; done
  chmod 600 "$HERE/generated/runtime.env"
}
dc() {
  local files=(--env-file "$ENV_FILE")
  [[ -f $HERE/generated/runtime.env ]] && files+=(--env-file "$HERE/generated/runtime.env")
  "${DOCKER[@]}" compose "${files[@]}" "$@"
}

# Setzt KEY='wert' in der .env (ersetzt eine bestehende Zeile, sonst anhängen).
set_env() {
  python3 - "$ENV_FILE" "$1" "$2" <<'P'
import re, sys
path, key, val = sys.argv[1:]
lines = open(path).read().splitlines()
new = f"{key}='{val}'"
for i, l in enumerate(lines):
    if re.match(rf"^\s*{re.escape(key)}=", l):
        lines[i] = new
        break
else:
    lines.append(new)
open(path, "w").write("\n".join(lines) + "\n")
P
}

load_env() { set -a; # shellcheck disable=SC1090
  . "$ENV_FILE"; set +a; }

# .env aus .env.example anlegen. Rückgabe in FRESH (1 = neu angelegt).
ensure_env() {
  FRESH=0
  if [[ ! -f $ENV_FILE ]]; then
    cp "$ENV_FILE.example" "$ENV_FILE"; FRESH=1
  fi
  chmod 600 "$ENV_FILE"
  load_env
}

# Leere Variablen mit Zufallswerten füllen (nur beim ersten Lauf leer).
# fill_secret KEY [VOLUME]: Gibt es VOLUME schon, wird kein neuer Wert erzeugt, sondern abgebrochen,
# weil ein neues Passwort nicht zu den bestehenden Daten passt.
fill_secret() {
  local key=$1 vol=${2:-}
  if [[ -z ${!key:-} ]]; then
    if [[ -n $vol ]] && volume_exists "$vol"; then
      die "$key ist leer, aber das Volume $vol existiert schon.
  Den Wert der bestehenden Installation in $ENV_FILE eintragen (INBETRIEBNAHME.md,
  «Bestehende Umgebung übernehmen»). Ein neuer Zufallswert passt nicht zu den Daten."
    fi
    set_env "$key" "$(python3 -c 'import secrets;print(secrets.token_hex(24))')"
    ok "$key zufällig erzeugt (steht nur in .env)"
  fi
}

# Ersetzt __NAME__ durch den Wert der Umgebungsvariablen NAME. Bricht ab, wenn ein Platzhalter offen bleibt.
render() {
  python3 - "$1" "$2" <<'P'
import os, re, sys
src, dst = sys.argv[1:]
txt = open(src).read()
def sub(m):
    v = os.environ.get(m.group(1))
    if not v:
        sys.exit(f"Platzhalter __{m.group(1)}__ in {src}: Variable {m.group(1)} fehlt in .env")
    return v
# nur Platzhalter aus Grossbuchstaben, nicht Grafanas __expr__ oder Prometheus' __address__
txt = re.sub(r"__([A-Z][A-Z0-9_]+)__", sub, txt)
os.makedirs(os.path.dirname(dst), exist_ok=True)
open(dst, "w").write(txt)
P
}

# Wartet, bis ein Befehl erfolgreich ist: wait_for <sekunden> <beschreibung> <befehl...>
wait_for() {
  local secs=$1 what=$2; shift 2
  local end=$((SECONDS + secs))
  until "$@" >/dev/null 2>&1; do
    (( SECONDS > end )) && die "$what: nach ${secs}s nicht bereit"
    sleep 3
  done
  ok "$what bereit"
}

volume_exists() { "${DOCKER[@]}" volume inspect "$1" >/dev/null 2>&1; }

# Cron-Eintrag für ein Skript setzen oder ersetzen (idempotent). Ausgabe nach ~/<skript>.log
cron_set() {   # cron_set <skript> <zeitplan>
  command -v crontab >/dev/null || { sudo apt-get install -y -qq cron >/dev/null; sudo systemctl enable --now cron >/dev/null 2>&1 || true; }
  local log; log=$HOME/$(basename "$1" .sh).log
  { crontab -l 2>/dev/null | grep -vF "$1" || true; echo "$2 $1 >> $log 2>&1"; } | crontab -
  ok "Cron: $(basename "$1") um $2 (Log $log)"
}
