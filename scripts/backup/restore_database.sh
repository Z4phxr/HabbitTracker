#!/bin/bash
#
# Database Restore Script for Rivio
# Usage: ./restore_database.sh <backup-file.sql.gz>
#
# CAUTION: This will DROP all existing tables and restore from backup!
#

set -e

if [ -z "$1" ]; then
    echo "ERROR: Backup file not specified"
    echo "Usage: $0 <backup-file.sql.gz>"
    echo ""
    echo "Available backups:"
    ls -lh ./backups/*.sql.gz 2>/dev/null || echo "  No backups found in ./backups/"
    exit 1
fi

BACKUP_FILE="$1"

if [ ! -f "${BACKUP_FILE}" ]; then
    echo "ERROR: Backup file not found: ${BACKUP_FILE}"
    exit 1
fi

if [ -z "${DATABASE_URL}" ]; then
    echo "ERROR: DATABASE_URL environment variable is not set"
    exit 1
fi

echo "=========================================="
echo "Database Restore Script"
echo "=========================================="
echo "Backup file: ${BACKUP_FILE}"
echo "Target database: ${DATABASE_URL}"
echo ""
echo "⚠️  WARNING: This will DROP all existing data!"
echo ""
read -p "Are you sure you want to continue? (type 'yes' to confirm): " CONFIRM

if [ "${CONFIRM}" != "yes" ]; then
    echo "Restore cancelled"
    exit 0
fi

echo ""
echo "[1/3] Decompressing backup..."
gunzip -c "${BACKUP_FILE}" > /tmp/restore_temp.sql

if [ $? -eq 0 ]; then
    echo "✓ Backup decompressed"
else
    echo "✗ Decompression failed"
    exit 1
fi

echo ""
echo "[2/3] Restoring database..."
psql "${DATABASE_URL}" < /tmp/restore_temp.sql

if [ $? -eq 0 ]; then
    echo "✓ Database restored successfully"
else
    echo "✗ Restore failed"
    rm /tmp/restore_temp.sql
    exit 1
fi

echo ""
echo "[3/3] Cleaning up..."
rm /tmp/restore_temp.sql
echo "✓ Cleanup complete"

echo ""
echo "=========================================="
echo "✓ Restore completed successfully!"
echo "=========================================="
echo "Restored from: ${BACKUP_FILE}"
echo "Timestamp: $(date)"
echo ""

exit 0
