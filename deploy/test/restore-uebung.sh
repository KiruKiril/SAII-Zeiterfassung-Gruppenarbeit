#!/usr/bin/env bash
# Restore-Übung 1 (Tag 13) auf einer TEST-LM2: Testdaten erzeugen, sichern, Daten nach der Sicherung,
# Totalverlust der Daten-Volumes, restore.sh, Vorher-Nachher vergleichen.
# ZERSTÖRT DIE DATEN der Zeiterfassung und von Mattermost. Nur auf Test-VMs aus deploy/test/frische-vms.sh.
#
#   scp deploy/test/restore-uebung.sh t-lm2: && ssh t-lm2 bash restore-uebung.sh
case $(hostname) in t-lm2) ;; *) echo "Nur auf der Test-VM t-lm2 (hier: $(hostname))" >&2; exit 1 ;; esac
set -euo pipefail
cd ~/saii-deploy/lm2; . ./.env
U=http://$LM2_IP:8080; MM="sudo docker exec saii-mattermost mmctl --local"
t() { date +%T; }
stempeln() {   # Secure-Cookie: curl sendet es über http nicht selbst, daher Header von Hand
  local c csrf
  c=$(curl -s -D - -o /dev/null "$U/login" --data-urlencode user=admin --data-urlencode "password=$(cat secrets/ze_admin_password)" | grep -i '^set-cookie: session=' | sed 's/^[^:]*: //; s/;.*//')
  csrf=$(curl -s -H "Cookie: $c" "$U/" | grep -o 'name=csrf value="[^"]*"' | head -1 | cut -d'"' -f2)
  curl -s -o /dev/null -w "%{http_code}" -H "Cookie: $c" "$U/stempeln" --data-urlencode "action=$1" --data-urlencode "csrf=$csrf"
}
post() { curl -sf -o /dev/null -H 'Content-Type: application/json' -d "{\"text\":\"$1\"}" "$(cat secrets/webhook_grafana)"; }
zaehle() { echo "Zeiterfassung: $(sudo docker run --rm -v saii-ze_zeiterfassung-data:/d alpine:3.22 sh -c 'cat /d/times.jsonl 2>/dev/null | wc -l') Einträge, Mattermost: $($MM post list brandstifter:alerts --number 200 2>/dev/null | wc -l) Posts"; }

echo "$(t) 1 Testdaten: EIN stempeln -> $(stempeln EIN), Post in Mattermost"
post "Übung: vor der Sicherung"
echo "$(t) Vorher:  $(zaehle)"
echo "$(t) 2 Sicherung"; ./backup.sh | tail -1
B=$(ls -d ~/saii-backup/20* | tail -1)
echo "$(t) 3 Daten nach der Sicherung: PAUSE -> $(stempeln PAUSE), Post"
post "Übung: NACH der Sicherung (muss nach dem Restore fehlen)"
echo "$(t) Nachher: $(zaehle)"
echo "$(t) 4 Totalverlust: Container und Volumes löschen"
sudo docker rm -f saii-zeiterfassung saii-mattermost saii-mm-postgres >/dev/null
sudo docker volume rm saii-ze_zeiterfassung-data saii-mm_postgres-data saii-mm_mattermost-data saii-mm_mattermost-config >/dev/null
curl -s -o /dev/null -w "$(t) Zeiterfassung nach dem Verlust: HTTP %{http_code}\n" "$U/ready" || echo "$(t) Zeiterfassung nach dem Verlust: nicht erreichbar"
echo "$(t) 5 Restore aus $(basename $B)"
s=$SECONDS; ./restore.sh "$B" --yes | tail -3; echo "$(t) Restore-Dauer: $((SECONDS - s)) s"
echo "$(t) 6 Prüfung: $(zaehle)"
curl -s -o /dev/null -w "$(t) /ready: HTTP %{http_code}\n" "$U/ready"
$MM post list brandstifter:alerts --number 5 2>/dev/null | grep "Übung" || true
echo "$(t) Stand nach Restore wieder EIN: PAUSE erneut möglich -> $(stempeln PAUSE) (302 = ja)"
