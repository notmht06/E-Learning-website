#!/usr/bin/env bash
# ============================================================================
# Hayat Automated Nightly Database & Docker Volume Backup Script
# Usage (Cron at 03:00 AM): 0 3 * * * /bin/bash /opt/hayat/scripts/backup_production.sh >> /var/log/hayat_backup.log 2>&1
# ============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "${SCRIPT_DIR}")"
cd "${PROJECT_ROOT}"

if [ -f "${PROJECT_ROOT}/.env" ]; then
    set -a
    # shellcheck disable=SC1091
    source "${PROJECT_ROOT}/.env" 2>/dev/null || true
    set +a
fi

BACKUP_ROOT="${BACKUP_ROOT:-${PROJECT_ROOT}/backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
RETENTION_DAYS="${RETENTION_DAYS:-14}"
COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-$(basename "${PROJECT_ROOT}" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9_-]//g')}"

mkdir -p "${BACKUP_ROOT}"
echo "[$(date)] Starting Hayat production backup..."

# 1. PostgreSQL Logical Dump
if command -v docker >/dev/null 2>&1 && docker ps --format '{{.Names}}' | grep -q "^hayat-postgres$"; then
    DB_DUMP_FILE="${BACKUP_ROOT}/db_backup_${TIMESTAMP}.sql.gz"
    docker exec -e PGPASSWORD="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set}" hayat-postgres \
        pg_dump -U "${POSTGRES_USER:-hikmat_user}" --no-owner --no-acl "${POSTGRES_DB:-hayat_db}" \
        | gzip > "${DB_DUMP_FILE}"
    echo "[$(date)] PostgreSQL dump saved: ${DB_DUMP_FILE} ($(du -h "${DB_DUMP_FILE}" | cut -f1))"
else
    echo "[$(date)] ERROR: hayat-postgres container is not running!" >&2
    exit 1
fi

# 2. Backup Docker Named Volumes (minio_data & uploads_data)
for VOL_SUFFIX in minio_data uploads_data; do
    VOL_NAME=$(docker volume ls --format '{{.Name}}' | grep -E "(^|_)${VOL_SUFFIX}$" | head -n 1 || true)
    if [ -n "${VOL_NAME}" ]; then
        ARCHIVE_FILE="${BACKUP_ROOT}/${VOL_SUFFIX}_${TIMESTAMP}.tar.gz"
        docker run --rm \
            -v "${VOL_NAME}:/source:ro" \
            -v "${BACKUP_ROOT}:/backup" \
            alpine:3.20 tar -czf "/backup/$(basename "${ARCHIVE_FILE}")" -C /source .
        echo "[$(date)] Volume '${VOL_NAME}' backed up: ${ARCHIVE_FILE} ($(du -h "${ARCHIVE_FILE}" | cut -f1))"
    fi
done

# 3. Optional Off-Site Sync (e.g., ParsPack 50GB FTP/S3 Backup via rclone)
if [ -n "${RCLONE_REMOTE:-}" ] && command -v rclone >/dev/null 2>&1; then
    echo "[$(date)] Syncing backups off-site to ${RCLONE_REMOTE}..."
    rclone copy "${BACKUP_ROOT}" "${RCLONE_REMOTE}" --max-age 24h
fi

# 4. Prune local backups older than RETENTION_DAYS
find "${BACKUP_ROOT}" -type f -name "*.gz" -mtime +"${RETENTION_DAYS}" -delete
echo "[$(date)] Backup completed successfully (retention: ${RETENTION_DAYS} days)."
