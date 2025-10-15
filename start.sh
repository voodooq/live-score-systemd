#!/bin/bash
# start.sh

set -e

echo "启动直播字幕服务..."

# 等待 Redis 服务就绪
echo "等待 Redis 服务..."
while ! redis-cli -h redis -p 6379 ping > /dev/null 2>&1; do
    sleep 1
done

echo "Redis 服务已就绪"

# 初始化数据目录
python -c "
import os
import json
from pathlib import Path

# 创建默认模板
templates_file = Path('data/templates.json')
if not templates_file.exists():
    templates_file.parent.mkdir(exist_ok=True, parents=True)
    default_templates = {
        'default': {
            'id': 'default',
            'name': '默认模板',
            'description': '基础的比分显示模板',
            'width': 1920,
            'height': 1080,
            'background': None,
            'layers': [
                {
                    'id': 'score_layer',
                    'type': 'text',
                    'content': '{team_a} {score_a} - {score_b} {team_b}',
                    'style': 'score_style',
                    'position': {'x': 'center', 'y': 50, 'offset_x': 0, 'offset_y': 0},
                    'visible': True,
                    'z_index': 1
                }
            ],
            'created_at': '2024-01-01T00:00:00',
            'updated_at': '2024-01-01T00:00:00'
        }
    }
    with open(templates_file, 'w', encoding='utf-8') as f:
        json.dump(default_templates, f, ensure_ascii=False, indent=2)
    print('默认模板已创建')
"

# 更新字体缓存
fc-cache -f -v

# 启动应用
echo "启动 Flask 应用..."
exec gunicorn \
    --bind 0.0.0.0:5000 \
    --workers 4 \
    --threads 2 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile - \
    app:app