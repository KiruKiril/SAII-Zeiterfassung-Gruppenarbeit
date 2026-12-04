#!/usr/bin/env bash
# Kibana → Mattermost (Tag 12): Connector und zwei Rules anlegen.
# Wird von deploy/lm2/setup.sh aufgerufen. Von Hand:  KIBANA=http://<adresse>:5601 bash elk/kibana-alerting.sh
#
# Lizenz: Mit «Basic» (gratis) erlaubt Kibana keinen Webhook-Connector. Deshalb:
#   Kibana Rule → Index-Connector → Index saii-alerts → saii-mm-forwarder → Mattermost-Webhook
# Die Webhook-URL kennt nur der Weiterleiter (secrets/mattermost_webhook), nicht Kibana und nicht das Repo.
#
# Voraussetzung: Kibana läuft mit XPACK_ENCRYPTEDSAVEDOBJECTS_ENCRYPTIONKEY (compose.yaml, Schlüssel in .env).
# Wiederholbar: Rules mit Tag «tag12» und der Connector «Mattermost alerts» werden vorher gelöscht.
set -euo pipefail

KIBANA="${KIBANA:-http://127.0.0.1:5601}"
RUNBOOK="https://github.com/KiruKiril/SAII-Zeiterfassung-Gruppenarbeit/blob/main/docs/Tag12/runbooks.md"
H=(-s -H 'kbn-xsrf: tag12' -H 'Content-Type: application/json')

# --- alte Objekte entfernen ---
for id in $(curl "${H[@]}" "$KIBANA/api/alerting/rules/_find?per_page=100&search_fields=tags&search=tag12" \
            | python3 -c 'import sys,json;[print(r["id"]) for r in json.load(sys.stdin)["data"]]'); do
  curl "${H[@]}" -X DELETE "$KIBANA/api/alerting/rule/$id" >/dev/null
done
for id in $(curl "${H[@]}" "$KIBANA/api/actions/connectors" \
            | python3 -c 'import sys,json;[print(c["id"]) for c in json.load(sys.stdin) if c["name"]=="Mattermost alerts"]'); do
  curl "${H[@]}" -X DELETE "$KIBANA/api/actions/connector/$id" >/dev/null
done

# --- Index-Connector: schreibt Alarm-Dokumente in saii-alerts ---
CONNECTOR_ID=$(curl "${H[@]}" -X POST "$KIBANA/api/actions/connector" -d '{
  "name": "Mattermost alerts", "connector_type_id": ".index",
  "config": {"index": "saii-alerts", "refresh": true, "executionTimeField": "@timestamp"}}' \
  | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d.get("id") or sys.exit("Connector-Fehler: "+json.dumps(d)))')
echo "Connector: $CONNECTOR_ID"

# --- Connector-Test (Folie 24): Testnachricht, der Weiterleiter bringt sie nach Mattermost ---
curl "${H[@]}" -X POST "$KIBANA/api/actions/connector/$CONNECTOR_ID/_execute" -d '{"params":{"documents":[
  {"status":"test","rule":"Connector-Test","text":"🧪 Connector-Test Kibana → Mattermost (Tag 12). Kein echter Alarm."}]}}' \
  | python3 -c 'import sys,json;d=json.load(sys.stdin);print("Connector-Test:",d.get("status"),d.get("message",""))'

# --- Rules ---
RULES=$(mktemp); trap 'rm -f "$RULES"' EXIT
python3 - "$CONNECTOR_ID" "$RUNBOOK" <<'P' > "$RULES"
import json,sys
cid,rb=sys.argv[1],sys.argv[2]

def doc(status,rule,text):
    return {"documents":[{"status":status,"rule":rule,"group":"{{alert.id}}","text":text}]}

def rule(name,tag,index,query,threshold,window,term,firing,resolved):
    return {
      "name":name,"rule_type_id":".es-query","consumer":"stackAlerts",
      "tags":["tag12",tag],"schedule":{"interval":"1m"},
      "params":{"searchType":"esQuery","index":[index],"timeField":"@timestamp",
        "esQuery":json.dumps({"query":{"bool":{"filter":query}}}),
        "size":10,"threshold":[threshold],"thresholdComparator":">=",
        "timeWindowSize":window,"timeWindowUnit":"m",
        "groupBy":"top","termField":term,"termSize":10,
        "excludeHitsFromPreviousRun":False,"aggType":"count"},
      "actions":[
        {"group":"query matched","id":cid,"params":doc("firing",name,firing),
         "frequency":{"summary":False,"notify_when":"onActionGroupChange","throttle":None}},
        {"group":"recovered","id":cid,"params":doc("resolved",name,resolved),
         "frequency":{"summary":False,"notify_when":"onActionGroupChange","throttle":None}}]}

ssh = rule(
  "SSH: mind. 3 fehlgeschlagene Logins in 5 Min","ssh","logs-*",
  [{"match_phrase":{"event.action":"ssh-login"}},{"match_phrase":{"event.outcome":"failure"}}],
  3,5,"source.ip.keyword",
  "🔥 **FIRING · SSH-Login-Fehlversuche** · Quell-IP **{{alert.id}}** (environment=dmz)\n"
  "{{context.value}} fehlgeschlagene SSH-Logins in 5 Min (Schwelle ≥ 3) · Priorität: warning · erkannt {{context.date}}\n\n"
  "| Zeit (UTC) | Host | Benutzer | Quell-IP |\n|---|---|---|---|\n"
  "{{#context.hits}}| {{_source.@timestamp}} | {{_source.host.name}} | {{_source.user.name}} | {{_source.source.ip}} |\n{{/context.hits}}"
  "\nNächster Schritt: Quelle prüfen, bei Angriff IP sperren. [Kibana Discover]({{{context.link}}}) · [Runbook]("+rb+"#ssh-fehlgeschlagene-logins)",
  "✅ **RESOLVED · SSH-Login-Fehlversuche** · Quell-IP **{{alert.id}}**\n"
  "In den letzten 5 Min weniger als 3 Fehlversuche. [Runbook]("+rb+"#ssh-fehlgeschlagene-logins)")

uc4 = rule(
  "UC4: mind. 5 abgelehnte Zugriffe derselben IP in 10 Min","uc4","logs-zeiterfassung-*",
  [{"terms":{"http.response.status_code":[401,403,409]}}],
  5,10,"source.ip.keyword",
  "🔥 **FIRING · UC4 Auffällig viele abgelehnte Zugriffe** · Quell-IP **{{alert.id}}** (environment=dmz)\n"
  "{{context.value}} abgelehnte Anfragen (401/403/409) in 10 Min (Schwelle ≥ 5) · Priorität: warning · erkannt {{context.date}}\n\n"
  "| Zeit (UTC) | Status | Methode | Pfad | Quell-IP |\n|---|---|---|---|---|\n"
  "{{#context.hits}}| {{_source.@timestamp}} | {{_source.http.response.status_code}} | {{_source.http.request.method}} | {{_source.url.path}} | {{_source.source.ip}} |\n{{/context.hits}}"
  "\nNächster Schritt: Quelle und Benutzer prüfen. [Kibana Discover]({{{context.link}}}) · [Runbook]("+rb+"#uc4-auffällig-viele-abgelehnte-zugriffe)",
  "✅ **RESOLVED · UC4 Abgelehnte Zugriffe** · Quell-IP **{{alert.id}}**\n"
  "In den letzten 10 Min weniger als 5 abgelehnte Anfragen. [Runbook]("+rb+"#uc4-auffällig-viele-abgelehnte-zugriffe)")

for r in (ssh,uc4): print(json.dumps(r,ensure_ascii=False))
P

while read -r r; do
  echo "$r" | curl "${H[@]}" -X POST "$KIBANA/api/alerting/rule" -d @- \
    | python3 -c 'import sys,json;d=json.load(sys.stdin);print("Rule:",d.get("name") or d)'
done < "$RULES"
