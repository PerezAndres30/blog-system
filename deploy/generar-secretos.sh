#!/usr/bin/env bash
# Imprime secretos aleatorios listos para pegar en deploy/.env
set -euo pipefail
gen() { openssl rand -hex 24; }
echo "JWT_SECRET=$(gen)"
echo "SERVICE_API_KEY=$(gen)"
echo "WEBHOOK_SECRET=$(gen)"
echo "BUILDER_API_KEY=$(gen)"
echo "METRICS_API_KEY=$(gen)"
