# Agents auf den Kali-Hosts (KL1, KL2)

Auf beiden Kali-Hosts laufen zwei Agents:

| Agent | Aufgabe | Ziel |
|---|---|---|
| Node Exporter (Port 9100) | CPU, RAM, Festplatte | Prometheus auf LM1 holt die Werte ab (Jobs `kl1-node`, `kl2-node`) |
| Filebeat | `auth.log` mit den SSH-Anmeldungen | Logstash auf LM2, Port 5044, Index `logs-kali-auth-*` |

`rsyslog` schreibt auf Kali die Datei `/var/log/auth.log` (Kali nutzt sonst nur journald).
Filebeat liest sie und schickt jede Zeile mit `log_source: kali-auth` an Logstash, wo dieselbe
SSH-Auswertung wie bei LM2 greift (`logstash/pipeline/20-ssh-auth.conf`).

Firewall: KL1 (lan0) → LM2 Port 5044 und LM1 → KL1/KL2 Port 9100 sind von lan0 nach dmz0 erlaubt
(KL2 liegt im selben Netz wie LM2). Der Beats-Eingang ist unverschlüsselt und nur im Labornetz erreichbar.
