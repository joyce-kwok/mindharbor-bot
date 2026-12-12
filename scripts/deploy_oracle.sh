#!/usr/bin/env bash
set -euo pipefail

SSH_HOST="${SSH_HOST:-oci-hermes}"
REMOTE_DIR="${REMOTE_DIR:-~/mindharbor-bot}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ "${1:-}" == "usage" ]]; then
  echo "📊 Checking MindHarbor usage on ${SSH_HOST}..."
  ssh "$SSH_HOST" 'docker exec mindharbor-bot python -c "
import sqlite3
c = sqlite3.connect(\"/app/data/mindharbor.db\")
rows = c.execute(\"SELECT u.id, COALESCE(pa.platform || \x27:\x27 || pa.platform_user_id, \x27-\x27), u.memory_mode, u.lang, ROUND(u.spent_usd, 4), ROUND(u.daily_spent_usd, 4), u.created_at FROM users u LEFT JOIN platform_accounts pa ON pa.user_id = u.id ORDER BY u.created_at DESC\").fetchall()
print(f\"Total users: {len(rows)}\")
for r in rows:
    print(r)
"'
  exit 0
fi

if [[ "${1:-}" == "logs" ]]; then
  exec ssh "$SSH_HOST" 'docker logs -f --tail 50 mindharbor-bot'
fi

echo "📦 Uploading mindharbor-bot (excluding local data/.venv/.git) to ${SSH_HOST}:${REMOTE_DIR}..."
cd "$PROJECT_DIR"
COPYFILE_DISABLE=1 tar \
  --exclude='.git' \
  --exclude='.venv' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='.DS_Store' \
  --exclude='data' \
  -czf - . \
| ssh "$SSH_HOST" "mkdir -p ${REMOTE_DIR}/data ${REMOTE_DIR}/secrets && tar -xzf - -C ${REMOTE_DIR}"

echo "🐳 Configuring and starting container on ${SSH_HOST}..."
ssh "$SSH_HOST" bash -s -- "$REMOTE_DIR" <<'REMOTE_EOF'
set -euo pipefail
REMOTE_DIR="$1"
eval cd "$REMOTE_DIR"

# Ensure container-internal paths are set in remote .env
if [[ -f .env ]]; then
  if grep -q '^DB_PATH=' .env; then
    sed -i 's|^DB_PATH=.*|DB_PATH=/app/data/mindharbor.db|' .env
  else
    echo 'DB_PATH=/app/data/mindharbor.db' >> .env
  fi
  if grep -q '^GOOGLE_APPLICATION_CREDENTIALS=' .env; then
    sed -i 's|^GOOGLE_APPLICATION_CREDENTIALS=.*|GOOGLE_APPLICATION_CREDENTIALS=/app/secrets/vertex-sa.json|' .env
  else
    echo 'GOOGLE_APPLICATION_CREDENTIALS=/app/secrets/vertex-sa.json' >> .env
  fi
fi

# Check if Docker is installed
if ! command -v docker >/dev/null 2>&1; then
  echo "❌ Docker is not installed on this Oracle VM yet."
  echo "Run these commands on oci-hermes (Oracle Linux) first, then re-run this script:"
  echo "  sudo dnf config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo"
  echo "  sudo dnf install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin"
  echo "  sudo systemctl enable --now docker && sudo usermod -aG docker \$USER"
  exit 1
fi

# Auto-avoid port 8000 conflict with hermes-agent if port 8000 is used by another process
HOST_PORT=8000
if ss -tulpn 2>/dev/null | grep -q ':8000 ' && ! docker ps --format '{{.Names}}' | grep -q '^mindharbor-bot$'; then
  echo "⚠️  Port 8000 is already in use on this VM. Switching mindharbor-bot host port to 127.0.0.1:8010."
  sed -i 's|127.0.0.1:8000:8000|127.0.0.1:8010:8000|' docker-compose.yml
  HOST_PORT=8010
fi

# Auto-backup existing SQLite database before redeployment
if [[ -f data/mindharbor.db ]]; then
  mkdir -p data/backups
  BACKUP_FILE="data/backups/mindharbor_$(date +%Y%m%d_%H%M%S).db"
  if command -v sqlite3 >/dev/null 2>&1; then
    sqlite3 data/mindharbor.db ".backup '${BACKUP_FILE}'"
  else
    cp data/mindharbor.db "${BACKUP_FILE}"
  fi
  ls -t data/backups/mindharbor_*.db 2>/dev/null | tail -n +11 | xargs -r rm -f --
  echo "🛡️  Database backed up to ${BACKUP_FILE}"
fi

docker compose up -d --build
sleep 2
echo "✅ mindharbor-bot deployed on 127.0.0.1:${HOST_PORT} (SQLite persisted at ${REMOTE_DIR}/data/mindharbor.db)"
docker logs --tail 20 mindharbor-bot
REMOTE_EOF
