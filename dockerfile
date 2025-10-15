# Dockerfile.alpine
FROM python:3.11-alpine

WORKDIR /app

# 设置环境变量
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# 安装系统依赖和编译工具
RUN apk update && apk add --no-cache \
    ffmpeg \
    fontconfig \
    ttf-dejavu \
    ttf-freefont \
    ttf-liberation \
    curl \
    # 添加编译工具
    build-base \
    gcc \
    g++ \
    musl-dev \
    linux-headers \
    python3-dev \
    # 图像处理依赖
    jpeg-dev \
    zlib-dev \
    freetype-dev \
    lcms2-dev \
    openjpeg-dev \
    tiff-dev \
    tk-dev \
    tcl-dev \
    harfbuzz-dev \
    fribidi-dev \
    && fc-cache -f -v

# 复制 requirements.txt 先安装依赖
COPY app/requirements.txt .

# 升级 pip 并设置国内镜像
RUN python -m pip install --upgrade pip
RUN pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple

# 先单独安装 numpy（使用预编译的 wheel）
RUN pip install --no-cache-dir numpy==1.24.3

# 然后安装其他依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY app/ .

# 创建必要的目录
RUN mkdir -p /app/data /app/assets/images /app/uploads /app/static/fonts

# 暴露端口
EXPOSE 5000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:5000/health || exit 1

# 启动命令
CMD ["python", "app.py"]