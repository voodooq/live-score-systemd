import os

# 基础配置
SECRET_KEY = 'your-secret-key-here'
DEBUG = True

# 文件上传配置
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
UPLOAD_EXTENSIONS = ['.jpg', '.png', '.gif', '.ttf', '.otf']

# 直播流配置
DEFAULT_INPUT_URL = "rtmp://your-input-server/live/stream"
DEFAULT_OUTPUT_URL = "rtmp://your-output-server/live/stream-with-overlay"

# 模板配置
DEFAULT_TEMPLATE = {
    "name": "默认模板",
    "width": 1920,
    "height": 1080,
    "layers": [
        {
            "type": "text",
            "id": "score_text",
            "content": "{team_a} {score_a} - {score_b} {team_b}",
            "style": "score_style",
            "position": {"x": "center", "y": 50, "offset_x": 0, "offset_y": 0}
        }
    ],
    "background": None
}