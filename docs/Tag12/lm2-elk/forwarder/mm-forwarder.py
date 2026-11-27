"""Weiterleiter Kibana → Mattermost (Tag 12)

Warum: Mit der Gratis-Lizenz «Basic» erlaubt Kibana nur den Index-Connector, keinen Webhook-Connector.
Die Kibana Rules schreiben ihre Alarme deshalb in den Index saii-alerts. Dieses Skript liest neue
Dokumente (forwarded != true), schickt das Feld «text» an den Mattermost-Webhook und markiert sie
danach als weitergeleitet. Schlägt Mattermost fehl, bleibt das Dokument offen und wird erneut versucht.

Nur Python-Standardbibliothek, damit das Image python:*-alpine reicht.
"""
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

ES = os.environ.get("ES_URL", "http://elasticsearch:9200")
INDEX = os.environ.get("ALERT_INDEX", "saii-alerts")
WEBHOOK_FILE = os.environ.get("WEBHOOK_FILE", "/run/secrets/mattermost_webhook")
INTERVAL = int(os.environ.get("POLL_SECONDS", "15"))


def call(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read()
        return json.loads(raw) if raw and raw[:1] in b"{[" else raw.decode()


def ensure_index():
    try:
        call("HEAD", f"{ES}/{INDEX}")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        call("PUT", f"{ES}/{INDEX}", {"mappings": {"properties": {
            "@timestamp": {"type": "date"}, "forwarded": {"type": "boolean"},
            "forwarded_at": {"type": "date"}, "status": {"type": "keyword"},
            "rule": {"type": "keyword"}, "group": {"type": "keyword"}, "text": {"type": "text"}}}})
        print(f"Index {INDEX} angelegt", flush=True)


def main():
    webhook = open(WEBHOOK_FILE).read().strip()   # die URL wird nie ausgegeben
    while True:
        try:
            ensure_index()
            break
        except Exception as e:  # Elasticsearch startet noch
            print(f"warte auf Elasticsearch: {e}", flush=True)
            time.sleep(10)
    print(f"Weiterleiter läuft: {INDEX} → Mattermost, alle {INTERVAL}s", flush=True)

    while True:
        try:
            res = call("POST", f"{ES}/{INDEX}/_search", {
                "size": 20, "sort": [{"@timestamp": {"order": "asc", "unmapped_type": "date"}}],
                "query": {"bool": {"must_not": {"term": {"forwarded": True}}}}})
            for hit in res["hits"]["hits"]:
                src = hit["_source"]
                text = src.get("text") or json.dumps(src, ensure_ascii=False)
                call("POST", webhook, {"username": "Kibana", "text": text})
                call("POST", f"{ES}/{INDEX}/_update/{hit['_id']}?refresh=true", {"doc": {
                    "forwarded": True, "forwarded_at": datetime.now(timezone.utc).isoformat()}})
                print(f"weitergeleitet: {src.get('status', '?')} {src.get('rule', '?')} {src.get('group', '')}", flush=True)
        except Exception as e:
            print(f"Fehler, nächster Versuch in {INTERVAL}s: {e}", flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
