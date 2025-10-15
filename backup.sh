#!/bin/bash
# backup.sh

set -e

BACKUP_DIR="backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/backup_${TIMESTAMP}.tar.gz"

echo "开始备份..."

# 创建备份目录
mkdir -p $BACKUP_DIR

# 停止服务以确保数据一致性
docker-compose stop

# 备份数据
tar -czf $BACKUP_FILE \
    data/ \
    assets/ \
    uploads/ \
    .env

# 重新启动服务
docker-compose start

echo "备份完成: $BACKUP_FILE"

# 清理旧备份（保留最近7天）
find $BACKUP_DIR -name "backup_*.tar.gz" -mtime +7 -delete