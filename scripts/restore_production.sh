#!/usr/bin/env bash
# ============================================================================
# Hayat Production Backup Restore & Verification Script
# Restores a PostgreSQL .sql.gz dump (from backup_production.sh) and optional
# Docker volume tarballs (minio_data / uploads_data) safely.
#
# Usage:
#   bash scripts/restore_production.sh backups/db_backup_YYYYMMDD_HHMMSS.sql.gz \
#     [--minio backups/minio_data_*.tar.gz] \
#     [--uploads backups/uploads_data_*.tar.gz] \
#     [--container hayat-postgres] [--db hayat_db] [--yes]
# ============================================================================
set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 <db_backup.sql.gz> [--minio <tar.gz>] [--uploads <tar.gz>] [--container NAME] [--db DBNAME] [--yes]" >&2
    exit 1
fi

DB_DUMP_FILE="$1"
shift

MINIO_ARCHIVE=""
UPLOADS_ARCHIVE=""
PG_CONTAINER="${PG_CONTAINER:-hayat-postgres}"
TARGET_DB=""
AUTO_YES="false"

while [ $# -gt 0 ]; do
    case "$1" in
        --minio)
            MINIO_ARCHIVE="$2"
            shift 2
            ;;
        --uploads)
            UPLOADS_ARCHIVE="$2"
            shift 2
            ;;
        --container)
            PG_CONTAINER="$2"
            shift 2
            ;;
        --db)
            TARGET_DB="$2"
            shift 2
            ;;
        --yes)
            AUTO_YES="true"
            shift
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "${SCRIPT_DIR}")"
if [ -f "${PROJECT_ROOT}/.env" ]; then
    set -a
    # shellcheck disable=SC1091
    source "${PROJECT_ROOT}/.env" 2>/dev/null || true
    set +a
fi

TARGET_DB="${TARGET_DB:-${POSTGRES_DB:-hayat_db}}"
PG_USER="${POSTGRES_USER:-hikmat_user}"
PG_PASS="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD must be set}"

if [ ! -f "${DB_DUMP_FILE}" ]; then
    echo "ERROR: DB dump file not found: ${DB_DUMP_FILE}" >&2
    exit 1
fi
gzip -t "${DB_DUMP_FILE}"

if [ -n "${MINIO_ARCHIVE}" ] && [ ! -f "${MINIO_ARCHIVE}" ]; then
    echo "ERROR: MinIO archive not found: ${MINIO_ARCHIVE}" >&2
    exit 1
fi
if [ -n "${UPLOADS_ARCHIVE}" ] && [ ! -f "${UPLOADS_ARCHIVE}" ]; then
    echo "ERROR: Uploads archive not found: ${UPLOADS_ARCHIVE}" >&2
    exit 1
fi

if [ "${AUTO_YES}" != "true" ]; then
    echo "WARNING: This will replace all data in schema 'public' of DB '${TARGET_DB}' on container '${PG_CONTAINER}'."
    read -r -p "Type RESTORE to continue: " CONFIRM
    if [ "${CONFIRM}" != "RESTORE" ]; then
        echo "Aborted."
        exit 1
    fi
fi

if ! docker ps --format '{{.Names}}' | grep -qx "${PG_CONTAINER}"; then
    echo "ERROR: Container '${PG_CONTAINER}' is not running." >&2
    exit 1
fi

echo "[$(date)] Resetting schema 'public' in ${TARGET_DB}..."
docker exec -e PGPASSWORD="${PG_PASS}" "${PG_CONTAINER}" \
    psql -v ON_ERROR_STOP=1 -U "${PG_USER}" -d "${TARGET_DB}" \
    -c "DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;"

echo "[$(date)] Restoring PostgreSQL dump from ${DB_DUMP_FILE}..."
gunzip -c "${DB_DUMP_FILE}" | docker exec -i -e PGPASSWORD="${PG_PASS}" "${PG_CONTAINER}" \
    psql -v ON_ERROR_STOP=1 -U "${PG_USER}" -d "${TARGET_DB}" >/dev/null

TABLE_COUNT=$(docker exec -e PGPASSWORD="${PG_PASS}" "${PG_CONTAINER}" \
    psql -tAc "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public';" -U "${PG_USER}" -d "${TARGET_DB}")
echo "[$(date)] PostgreSQL restore verified: ${TABLE_COUNT} tables present."

restore_volume() {
    local archive_path="$1"
    local vol_suffix="$2"
    local vol_name
    vol_name=$(docker volume ls --format '{{.Name}}' | grep -E "(^|_)${vol_suffix}$" | head -n 1 || true)
    if [ -z "${vol_name}" ]; then
        echo "ERROR: Docker volume matching '${vol_suffix}' not found." >&2
        exit 1
    fi
    local abs_dir
    local base_file
    abs_dir="$(cd "$(dirname "${archive_path}")" && pwd)"
    base_file="$(basename "${archive_path}")"
    echo "[$(date)] Restoring volume '${vol_name}' from ${archive_path}..."
    docker run --rm \
        -v "${vol_name}:/target" \
        -v "${abs_dir}:/backup:ro" \
        alpine:3.20 sh -c "rm -rf /target/* /target/.[!.]* /target/..?* 2>/dev/null || true; tar -xzf '/backup/${base_file}' -C /target"
    echo "[$(date)] Volume '${vol_name}' restored."
}

if [ -n "${MINIO_ARCHIVE}" ]; then
    restore_volume "${MINIO_ARCHIVE}" "minio_data"
fi
if [ -n "${UPLOADS_ARCHIVE}" ]; then
    restore_volume "${UPLOADS_ARCHIVE}" "uploads_data"
fi

echo "[$(date)] Restore completed successfully."
