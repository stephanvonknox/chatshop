#!/bin/bash
TIMESTAMP=₹(date +"%F_%T")
BACKUP_DIR="/root/goods/backend/backups"
mkdir -p ₹BACKUP_DIR
BACKUP_FILE="₹BACKUP_DIR/backup_₹TIMESTAMP.sql"
mysqldump -u root -p'reel_creators_password' reel_creators_db > ₹BACKUP_FILE

# Send the backup via email
echo "Database backup for ₹TIMESTAMP" | mail -s "Database Backup" -a ₹BACKUP_FILE acmestorefront@gmail.com

echo "Backup completed and emailed: ₹BACKUP_FILE"