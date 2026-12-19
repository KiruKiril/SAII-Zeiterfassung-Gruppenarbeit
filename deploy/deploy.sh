#!/usr/bin/env bash
# Ganze Umgebung von einem Admin-Rechner aus einrichten (macOS oder Linux, braucht nur ssh und tar).
#
#   ./deploy/deploy.sh <ssh-ziel-lm1> <ssh-ziel-lm2> [--yes]
#   Beispiel:  ./deploy/deploy.sh vmlm1 vmlm2
#
# Ablauf: Dateien nach ~/saii-deploy auf beide VMs kopieren → LM2 einrichten → Webhook-Dateien
# direkt von LM2 nach LM1 kopieren (laufen nur durch die Pipe, werden nie angezeigt) → LM1 einrichten.
# .env und secrets/ auf den VMs werden nie überschrieben.
set -euo pipefail
cd "$(dirname "$0")"
# shellcheck source=lib.sh
. ./lib.sh

[[ $# -ge 2 ]] || die "Aufruf: $0 <ssh-ziel-lm1> <ssh-ziel-lm2> [--yes]"
LM1=$1 LM2=$2; shift 2
REMOTE=saii-deploy

copy() {   # copy <host> <ordner>
  COPYFILE_DISABLE=1 tar --no-xattrs -cf - --exclude .env --exclude secrets --exclude generated lib.sh "$2" \
    | ssh "$1" "mkdir -p ~/$REMOTE && tar -xf - -C ~/$REMOTE"
  ok "$2 → $1:~/$REMOTE/$2"
}

info "Dateien kopieren"
copy "$LM2" lm2
copy "$LM1" lm1

# Ohne --yes zuerst auf beiden VMs die .env anlegen, damit ein Durchlauf zum Prüfen reicht
if [[ " $* " != *" --yes "* && " $* " != *" -y "* ]]; then
  fresh=()
  for hd in "$LM2:lm2" "$LM1:lm1"; do
    host=${hd%%:*} d=${hd#*:}
    ssh "$host" "test -f ~/$REMOTE/$d/.env" && continue
    rc=0; ssh -t "$host" "~/$REMOTE/$d/setup.sh" || rc=$?
    [[ $rc == 3 ]] || die "setup.sh auf $host fehlgeschlagen (Exit $rc)"
    fresh+=("$host:~/$REMOTE/$d/.env")
  done
  [[ ${#fresh[@]} -gt 0 ]] && die "Neu angelegt: ${fresh[*]}. Adressen prüfen (auf den Kurs-VMs passen die Vorgaben), dann erneut mit --yes."
fi

info "LM2 einrichten"
rc=0; ssh -t "$LM2" "~/$REMOTE/lm2/setup.sh $*" || rc=$?
[[ $rc == 3 ]] && die "Auf $LM2 wurde ~/$REMOTE/lm2/.env angelegt. Adressen prüfen, dann erneut mit --yes."
[[ $rc == 0 ]] || die "setup.sh auf $LM2 fehlgeschlagen (Exit $rc)"

info "Webhooks LM2 → LM1"
for f in webhook_grafana webhook_alertmanager; do
  ssh "$LM2" "cat ~/$REMOTE/lm2/secrets/$f" \
    | ssh "$LM1" "umask 077; mkdir -p ~/$REMOTE/lm1/secrets && cat > ~/$REMOTE/lm1/secrets/$f && chmod 644 ~/$REMOTE/lm1/secrets/$f"
  ok "$f kopiert"
done

info "LM1 einrichten"
rc=0; ssh -t "$LM1" "~/$REMOTE/lm1/setup.sh $*" || rc=$?
[[ $rc == 3 ]] && die "Auf $LM1 wurde ~/$REMOTE/lm1/.env angelegt. Adressen prüfen, dann erneut mit --yes."
[[ $rc == 0 ]] || die "setup.sh auf $LM1 fehlgeschlagen (Exit $rc)"

info "Sicherung LM2 → LM1"
# Der Schlüssel von LM1 darf auf LM2 nur die neueste Sicherung lesen (command= und restrict)
pub=$(ssh "$LM1" "cat ~/.ssh/saii_backup.pub")
user=$(ssh "$LM2" whoami)
printf '%s\n' "$pub" | ssh "$LM2" "umask 077; mkdir -p ~/.ssh; touch ~/.ssh/authorized_keys
  grep -v 'saii-backup@' ~/.ssh/authorized_keys > ~/.ssh/ak.neu || true
  printf 'restrict,command=\"~/$REMOTE/lm2/backup.sh --neueste\" %s\n' \"\$(cat)\" >> ~/.ssh/ak.neu
  mv ~/.ssh/ak.neu ~/.ssh/authorized_keys"
ssh "$LM1" "grep -q '^LM2_SSH_USER=' ~/$REMOTE/lm1/.env || echo 'LM2_SSH_USER=$user' >> ~/$REMOTE/lm1/.env"
# Hostschlüssel von LM2 über die bereits vertraute Admin-Verbindung bei LM1 eintragen
# (nach einem Neuaufbau von LM2 ist er neu, LM1 würde das Abholen sonst verweigern)
lm2ip=$(ssh "$LM1" "grep '^LM2_IP=' ~/$REMOTE/lm1/.env | cut -d= -f2- | tr -d \"'\"")
ssh "$LM2" "cat /etc/ssh/ssh_host_ed25519_key.pub" | cut -d' ' -f1,2 \
  | ssh "$LM1" "mkdir -p ~/.ssh; touch ~/.ssh/known_hosts; ssh-keygen -R '$lm2ip' >/dev/null 2>&1; sed 's/^/$lm2ip /' >> ~/.ssh/known_hosts"
ssh "$LM1" "~/$REMOTE/lm1/backup-holen.sh" || die "Erste Sicherung konnte nicht nach LM1 geholt werden"

ok "Umgebung eingerichtet. Abnahme: deploy/INBETRIEBNAHME.md, Abschnitt «Abnahmetest»."
