#!/bin/bash
#
# Database Backup Script for Rivio
# Usage: ./backup_database.sh [optional-backup-name]
#
# This script creates a PostgreSQL backup and optionally uploads it to cloud storage.
# Designed for Railway deployment but works with any PostgreSQL instance.
#

set -e  # Exit on error

# Configuration
BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_NAME="${1:-backup_${TIMESTAMP}}"
BACKUP_FILE="${BACKUP_DIR}/${BACKUP_NAME}.sql"
COMPRESSED_FILE="${BACKUP_FILE}.gz"

# Retention settings (days)
RETENTION_DAYS="${RETENTION_DAYS:-30}"

# Create backup directory if it doesn't exist
mkdir -p "${BACKUP_DIR}"

echo "=========================================="
echo "Database Backup Script"
echo "=========================================="
echo "Timestamp: $(date)"
echo "Backup file: ${BACKUP_FILE}"
echo ""

# Check if DATABASE_URL is set
if [ -z "${DATABASE_URL}" ]; then
    echo "ERROR: DATABASE_URL environment variable is not set"
    echo "Please set DATABASE_URL to your PostgreSQL connection string"
    echo "Example: postgresql://user:password@host:port/database"
    exit 1
fi

echo "[1/5] Creating database backup..."
# Use pg_dump with DATABASE_URL
pg_dump "${DATABASE_URL}" > "${BACKUP_FILE}"

if [ $? -eq 0 ]; then
    echo "✓ Backup created successfully"
else
    echo "✗ Backup failed"
    exit 1
fi

# Get backup file size
BACKUP_SIZE=$(du -h "${BACKUP_FILE}" | cut -f1)
echo "Backup size: ${BACKUP_SIZE}"

echo ""
echo "[2/5] Compressing backup..."
gzip "${BACKUP_FILE}"

if [ $? -eq 0 ]; then
    echo "✓ Backup compressed successfully"
    COMPRESSED_SIZE=$(du -h "${COMPRESSED_FILE}" | cut -f1)
    echo "Compressed size: ${COMPRESSED_SIZE}"
else
    echo "✗ Compression failed"
    exit 1
fi

echo ""
echo "[3/5] Verifying backup integrity..."
# Test if compressed file is valid
gunzip -t "${COMPRESSED_FILE}"

if [ $? -eq 0 ]; then
    echo "✓ Backup integrity verified"
else
    echo "✗ Backup integrity check failed"
    exit 1
fi

echo ""
echo "[4/5] Cleaning up old backups (older than ${RETENTION_DAYS} days)..."
# Find and delete backups older than retention period
DELETED_COUNT=$(find "${BACKUP_DIR}" -name "*.sql.gz" -type f -mtime +${RETENTION_DAYS} -delete -print | wc -l)
echo "✓ Deleted ${DELETED_COUNT} old backup(s)"

echo ""
echo "[5/5] Optional: Upload to cloud storage..."

# Upload to AWS S3 (optional)
if [ ! -z "${AWS_S3_BUCKET}" ] && [ ! -z "${AWS_ACCESS_KEY_ID}" ]; then
    echo "Uploading to S3 bucket: ${AWS_S3_BUCKET}"
    aws s3 cp "${COMPRESSED_FILE}" "s3://${AWS_S3_BUCKET}/backups/${BACKUP_NAME}.sql.gz"
    if [ $? -eq 0 ]; then
        echo "✓ Uploaded to S3 successfully"
    else
        echo "✗ S3 upload failed (continuing anyway)"
    fi
elif [ ! -z "${CLOUDFLARE_R2_BUCKET}" ] && [ ! -z "${CLOUDFLARE_R2_ACCESS_KEY_ID}" ]; then
    # Cloudflare R2 (S3-compatible)
    echo "Uploading to Cloudflare R2 bucket: ${CLOUDFLARE_R2_BUCKET}"
    aws s3 cp "${COMPRESSED_FILE}" "s3://${CLOUDFLARE_R2_BUCKET}/backups/${BACKUP_NAME}.sql.gz" \
        --endpoint-url="${CLOUDFLARE_R2_ENDPOINT}" \
        --access-key-id="${CLOUDFLARE_R2_ACCESS_KEY_ID}" \
        --secret-access-key="${CLOUDFLARE_R2_SECRET_ACCESS_KEY}"
    if [ $? -eq 0 ]; then
        echo "✓ Uploaded to R2 successfully"
    else
        echo "✗ R2 upload failed (continuing anyway)"
    fi
else
    echo "Skipping cloud upload (no credentials configured)"
    echo "To enable S3: Set AWS_S3_BUCKET, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY"
    echo "To enable R2: Set CLOUDFLARE_R2_BUCKET, CLOUDFLARE_R2_ACCESS_KEY_ID, etc."
fi

echo ""
echo "=========================================="
echo "✓ Backup completed successfully!"
echo "=========================================="
echo "Local backup: ${COMPRESSED_FILE}"
echo "Timestamp: $(date)"
echo ""
echo "To restore this backup:"
echo "  gunzip -c ${COMPRESSED_FILE} | psql \${DATABASE_URL}"
echo ""

exit 0
