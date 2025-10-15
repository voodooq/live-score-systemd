#!/bin/bash
# restore.sh

set -e

if [ -z "$1" ]; then
    echo "用法: $0 <备份文件>"
    exit 1
fi

BACKUP_FILE=$1

if [ ! -f "$BACKUP_FILE" ]; then
    echo "备份文件不存在: $BACKUP_FILE"
    exit 1
fi

echo "开始恢复备份: $BACKUP_FILE"

# 停止服务
docker-compose down

# 解压备份
tar -xzf $BACKUP_FILE

# 启动服务
docker-compose up -d

echo "恢复完成"