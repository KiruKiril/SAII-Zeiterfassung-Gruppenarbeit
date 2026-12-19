#!/usr/bin/env bash
# Nachbau-Test: zwei leere Ubuntu-Container als «frische LM1/LM2» (Docker in Docker) starten,
# damit deploy.sh von Null an getestet werden kann, ohne die echte Umgebung anzufassen.
# Läuft auf einer Linux-Maschine mit Docker und genug RAM (ELK braucht rund 4 GB), z. B. auf LM1.
#
#   deploy/test/frische-vms.sh            Test-VMs t-lm1 (10.99.0.3) und t-lm2 (10.99.0.2) anlegen
#   ./deploy/deploy.sh t-lm1 t-lm2        .env anlegen, darin LM1_IP/LM2_IP auf die Test-Adressen setzen
#   ./deploy/deploy.sh t-lm1 t-lm2 --yes  alles einrichten
#   deploy/test/frische-vms.sh --weg      Test-VMs mit allen Daten wieder entfernen
set -euo pipefail
W=~/saii-test
D=(docker); docker info >/dev/null 2>&1 || D=(sudo docker)

if [[ ${1:-} == --weg ]]; then
  "${D[@]}" rm -f -v t-lm1 t-lm2 >/dev/null 2>&1 || true
  "${D[@]}" network rm saii-test >/dev/null 2>&1 || true
  sed -i '\|Include ~/saii-test/ssh_config|d' ~/.ssh/config 2>/dev/null || true
  echo "Test-VMs entfernt"; exit 0
fi

mkdir -p "$W" && cd "$W"
"${D[@]}" network inspect saii-test >/dev/null 2>&1 || "${D[@]}" network create --subnet 10.99.0.0/24 saii-test >/dev/null
[[ -f key ]] || ssh-keygen -q -t ed25519 -N "" -f key
cat > Dockerfile <<'EOF'
FROM ubuntu:26.04
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openssh-server sudo iproute2 >/dev/null \
 && useradd -m -s /bin/bash vmadmin && echo 'vmadmin ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/vmadmin && mkdir -p /run/sshd
# Ersatz für systemd: «systemctl enable --now docker» startet dockerd im Hintergrund
RUN printf '#!/bin/sh\ncase "$*" in *docker*) pgrep dockerd >/dev/null || (nohup dockerd >/var/log/dockerd.log 2>&1 &); sleep 5;; esac\n' \
    > /usr/local/bin/systemctl && chmod +x /usr/local/bin/systemctl
CMD ["/usr/sbin/sshd","-D"]
EOF
"${D[@]}" build -q -t saii-frische-vm . >/dev/null
for n in lm1:10.99.0.3 lm2:10.99.0.2; do
  name=t-${n%%:*} ip=${n#*:}
  "${D[@]}" rm -f -v "$name" >/dev/null 2>&1 || true
  "${D[@]}" run -d --name "$name" --hostname "$name" --privileged --network saii-test --ip "$ip" \
    -v /var/lib/docker saii-frische-vm >/dev/null
  "${D[@]}" exec "$name" mount --make-rshared /     # wie auf einer echten VM, für den Node Exporter
  "${D[@]}" exec -i "$name" sh -c 'mkdir -p /home/vmadmin/.ssh && cat > /home/vmadmin/.ssh/authorized_keys \
    && chown -R vmadmin /home/vmadmin/.ssh && chmod 600 /home/vmadmin/.ssh/authorized_keys' < key.pub
done
cat > ssh_config <<EOF
Host t-lm1
  HostName 10.99.0.3
Host t-lm2
  HostName 10.99.0.2
Host t-lm1 t-lm2
  User vmadmin
  IdentityFile $W/key
  StrictHostKeyChecking no
  UserKnownHostsFile /dev/null
  LogLevel ERROR
EOF
mkdir -p ~/.ssh; touch ~/.ssh/config; chmod 600 ~/.ssh/config
if ! grep -q 'saii-test/ssh_config' ~/.ssh/config; then
  { echo 'Include ~/saii-test/ssh_config'; cat ~/.ssh/config; } > ~/.ssh/config.neu && mv ~/.ssh/config.neu ~/.ssh/config
fi
ssh t-lm1 true && ssh t-lm2 true && echo "Test-VMs bereit: ssh t-lm1, ssh t-lm2"
