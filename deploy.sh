#!/bin/bash
# deploy.sh

set -e

echo "开始部署直播字幕系统..."

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查依赖
check_dependency() {
    if ! command -v $1 &> /dev/null; then
        log_error "未找到 $1，请先安装"
        exit 1
    fi
}

check_dependency docker
check_dependency docker-compose

# 检查环境文件
if [ ! -f ".env" ]; then
    log_error "未找到 .env 文件，请创建并配置环境变量"
    log_info "可以复制 .env.example 并修改配置"
    exit 1
fi

# 备份现有数据
if [ -d "data" ]; then
    log_info "备份现有数据..."
    tar -czf "backup_$(date +%Y%m%d_%H%M%S).tar.gz" data/
fi

# 停止现有服务
log_info "停止现有服务..."
docker-compose down

# 构建新镜像
log_info "构建 Docker 镜像..."
docker-compose build --no-cache

# 启动服务
log_info "启动服务..."
docker-compose up -d

# 等待服务启动
log_info "等待服务启动..."
sleep 30

# 检查服务状态
log_info "检查服务状态..."
if docker-compose ps | grep -q "Up"; then
    log_info "服务启动成功!"
else
    log_error "服务启动失败，请检查日志"
    docker-compose logs
    exit 1
fi

# 健康检查
log_info "执行健康检查..."
response=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:5000/health)
if [ "$response" = "200" ]; then
    log_info "健康检查通过"
else
    log_error "健康检查失败，HTTP状态码: $response"
    exit 1
fi

log_info "部署完成!"
log_info "访问地址: http://localhost"
log_info "管理界面: http://localhost/templates"