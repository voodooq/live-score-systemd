# 1. 克隆项目
git clone <repository>
cd live-score-system

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 文件，设置阿里云配置等

# 3. 构建和启动
docker-compose up -d --build

# 4. 查看日志
docker-compose logs -f live-score-app

# 5. 访问应用
# 打开浏览器访问 http://localhost

# 6. 停止服务
docker-compose down

# 7. 更新服务
docker-compose pull
docker-compose up -d

## -----------------------------

# 1. 进入容器
docker exec -it live-score-app bash

# 2. 查看服务状态
docker-compose ps

# 3. 查看日志
docker-compose logs live-score-app
docker-compose logs redis
docker-compose logs nginx

# 4. 备份数据
docker-compose exec redis redis-cli BGSAVE

# 5. 重启服务
docker-compose restart live-score-app

# 6. 扩容服务
docker-compose up -d --scale live-score-app=3

## -----------------------------

# 1. 环境准备
Python 3.9+

Redis

FFmpeg

# 2. 安装依赖
cd app
pip install -r requirements.txt

# 3. 安装Redis
## 使用Docker启动Redis
docker run -d --name redis -p 6379:6379 redis:7-alpine

## 或者使用系统包管理工具安装并启动

# 4. 设置环境变量
创建 .env 文件，内容参考 .env.example，并根据本地情况调整。

# 5. 启动服务
python app.py

# 6. 测试
访问 http://127.0.0.1:5000


Docker打包
# 1. 构建镜像
在项目根目录（包含Dockerfile和docker-compose.yml的目录）执行：
docker-compose build

# 2. 运行容器
docker-compose up -d

# 3. 查看日志
docker-compose logs -f live-score-app

# 4. 停止容器
docker-compose down


访问 http://localhost:5000/health 可以查看系统健康状态。

可以使用以下命令测试FFmpeg处理：

ffmpeg -i [输入流地址] -i [字幕图片] -filter_complex overlay=0:0 -c:v libx264 -preset veryfast -c:a aac -f flv [输出流地址]