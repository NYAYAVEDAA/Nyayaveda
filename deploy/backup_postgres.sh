#!/usr/bin/env bash
set -euo pipefail

# Encrypted PostgreSQL backup script for NYAYAVEDA
# Usage: BACKUP_PASSPHRASE="..." POSTGRES_DB=nyaya_veda ./deploy/backup_postgres.sh

TIMESTAMP="$(date -u +%Y%m%d_%H%M%S)"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
mkdir -p "${BACKUP_DIR}"
OUT_FILE="${BACKUP_DIR}/${POSTGRES_DB:-nyaya_veda}_${TIMESTAMP}.sql.gz.enc"

pg_dump -h "${POSTGRES_HOST:-127.0.0.1}" -U "${POSTGRES_USER:-nyaya}" "${POSTGRES_DB:-nyaya_veda}" \
  | gzip -9 \
  | openssl enc -aes-256-cbc -pbkdf2 -salt -pass env:BACKUP_PASSPHRASE -out "${OUT_FILE}"

echo "Encrypted backup created: ${OUT_FILE}"
