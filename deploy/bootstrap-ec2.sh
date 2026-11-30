#!/usr/bin/env bash
# Prepara una instancia EC2 con Amazon Linux 2023: Docker, Docker Compose, git y 2 GB de swap
# (el build de Astro consume memoria). Úsalo como "User data" al lanzar la instancia, o ejecútalo con sudo.
set -euxo pipefail

dnf install -y docker git
systemctl enable --now docker
usermod -aG docker ec2-user

# Docker Compose (plugin)
mkdir -p /usr/local/lib/docker/cli-plugins
curl -SL "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-$(uname -m)" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
chmod +x /usr/local/lib/docker/cli-plugins/docker-compose

# 2 GB de swap por si la instancia es pequeña
if ! swapon --show | grep -q swapfile; then
  dd if=/dev/zero of=/swapfile bs=1M count=2048
  chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
echo "Listo. Cierra sesión y vuelve a entrar para que el grupo 'docker' surta efecto."
