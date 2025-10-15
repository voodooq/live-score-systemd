import os
import json
import logging
import uuid
import time
import threading
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file, Response, redirect, url_for
from werkzeug.utils import secure_filename
import redis
import subprocess
import signal
import sys
from image_processor import ImageProcessor

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

# 创建必要的目录
Path("data").mkdir(exist_ok=True)
Path("assets/images").mkdir(exist_ok=True, parents=True)
Path("uploads").mkdir(exist_ok=True, parents=True)
Path("tmp").mkdir(exist_ok=True, parents=True)

# Redis 连接
redis_client = redis.Redis(
    host=os.environ.get('REDIS_HOST', 'redis'),
    port=int(os.environ.get('REDIS_PORT', 6379)),
    db=0,
    decode_responses=True
)

class StreamManager:
    """流管理器"""
    def __init__(self):
        self.active_streams = {}
        self.stream_lock = threading.Lock()
    
    def start_stream_processing(self, stream_config):
        """启动流处理"""
        stream_id = stream_config['id']
        
        with self.stream_lock:
            if stream_id in self.active_streams:
                self.stop_stream_processing(stream_id)
            
            # 创建流处理器
            processor = StreamProcessor(stream_config)
            processor.start()
            
            self.active_streams[stream_id] = {
                'processor': processor,
                'config': stream_config,
                'start_time': datetime.now().isoformat(),
                'status': 'running'
            }
            
            logging.info(f"启动流处理: {stream_id}")
            return True
    
    def stop_stream_processing(self, stream_id):
        """停止流处理"""
        with self.stream_lock:
            if stream_id in self.active_streams:
                self.active_streams[stream_id]['processor'].stop()
                del self.active_streams[stream_id]
                logging.info(f"停止流处理: {stream_id}")
                return True
        return False
    
    def get_stream_status(self, stream_id):
        """获取流状态"""
        with self.stream_lock:
            if stream_id in self.active_streams:
                stream = self.active_streams[stream_id]
                return {
                    'id': stream_id,
                    'status': stream['status'],
                    'start_time': stream['start_time'],
                    'config': stream['config']
                }
        return None
    
    def get_all_streams(self):
        """获取所有流状态"""
        with self.stream_lock:
            return {
                stream_id: self.get_stream_status(stream_id)
                for stream_id in self.active_streams.keys()
            }

class StreamProcessor:
    """流处理器"""
    def __init__(self, stream_config):
        self.stream_config = stream_config
        self.process = None
        self.running = False
        self.thread = None
    
    def start(self):
        """启动处理线程"""
        self.running = True
        self.thread = threading.Thread(target=self._process_stream)
        self.thread.daemon = True
        self.thread.start()
    
    def stop(self):
        """停止处理"""
        self.running = False
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
            self.process = None
    
    def _process_stream(self):
        """处理视频流"""
        input_url = self.stream_config['input_url']
        output_url = self.stream_config['output_url']
        template_id = self.stream_config.get('template_id', 'default')
        
        # 字幕文件路径
        subtitle_file = f"/tmp/subtitle_{self.stream_config['id']}.png"
        
        # 启动字幕更新线程
        subtitle_thread = threading.Thread(
            target=self._update_subtitle,
            args=(subtitle_file, template_id),
            daemon=True
        )
        subtitle_thread.start()
        
        # FFmpeg 命令 - 叠加字幕到视频流
        ffmpeg_cmd = [
            'ffmpeg',
            '-i', input_url,  # 输入流
            '-i', subtitle_file,  # 字幕图片
            '-filter_complex', '[0:v][1:v]overlay=0:0:shortest=1',  # 叠加滤镜
            '-c:v', 'libx264',
            '-preset', os.environ.get('FFMPEG_PRESET', 'veryfast'),
            '-tune', 'zerolatency',
            '-c:a', 'aac',
            '-b:v', '2500k',
            '-b:a', '128k',
            '-f', 'flv',
            output_url  # 输出流
        ]
        
        logging.info(f"启动FFmpeg: {' '.join(ffmpeg_cmd)}")
        
        while self.running:
            try:
                self.process = subprocess.Popen(
                    ffmpeg_cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    universal_newlines=True
                )
                
                # 监控FFmpeg输出
                for line in self.process.stdout:
                    if not self.running:
                        break
                    logging.debug(f"FFmpeg[{self.stream_config['id']}]: {line.strip()}")
                
                # 等待进程结束
                exit_code = self.process.wait()
                logging.info(f"FFmpeg进程退出，代码: {exit_code}")
                
                # 如果进程异常退出，等待一段时间后重启
                if self.running and exit_code != 0:
                    time.sleep(5)
                else:
                    break
                    
            except Exception as e:
                logging.error(f"FFmpeg处理错误: {e}")
                if self.running:
                    time.sleep(5)
    
    def _update_subtitle(self, subtitle_file, template_id):
        """更新字幕图片"""
        from template_manager import TemplateManager
        from image_processor import ImageProcessor
        
        template_manager = TemplateManager()
        image_processor = ImageProcessor()
        
        while self.running:
            try:
                # 获取当前比分
                score_data = redis_client.hgetall("current_score")
                if not score_data:
                    score_data = {
                        'team_a': '主队',
                        'team_b': '客队', 
                        'score_a': '0',
                        'score_b': '0',
                        'period': '第一节',
                        'time': '12:00'
                    }
                
                # 获取模板
                template = template_manager.get_template(template_id)
                if not template:
                    template = template_manager.get_template('default')
                
                # 生成字幕图片
                subtitle_image = self._generate_subtitle_image(template, score_data, image_processor)
                if subtitle_image:
                    subtitle_image.save(subtitle_file)
                
                time.sleep(1)  # 每秒更新一次
                
            except Exception as e:
                logging.error(f"更新字幕失败: {e}")
                time.sleep(5)
    
    def _generate_subtitle_image(self, template, score_data, image_processor):
        """生成字幕图片"""
        width = template.get('width', 1920)
        height = template.get('height', 1080)
        
        # 创建透明背景
        from PIL import Image
        frame = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        
        # 处理所有图层
        for layer in template.get('layers', []):
            if not layer.get('visible', True):
                continue
            
            if layer['type'] == 'text':
                layer_frame = self._process_text_layer(layer, score_data, width, height, image_processor)
                if layer_frame:
                    # 合并图层
                    frame = Image.alpha_composite(frame, layer_frame)
        
        return frame
    
    def _process_text_layer(self, layer, score_data, width, height, image_processor):
        """处理文字图层"""
        # 替换模板变量
        content = layer['content']
        for key, value in score_data.items():
            content = content.replace(f"{{{key}}}", str(value))
        
        # 获取样式
        from template_manager import TemplateManager
        template_manager = TemplateManager()
        style_id = layer.get('style')
        style_config = template_manager.get_style(style_id) or {}
        
        # 合并位置信息
        position = layer.get('position', {})
        if 'position' in style_config:
            position.update(style_config['position'])
        
        style_config['position'] = position
        
        # 生成文字图片
        return image_processor.generate_text_image(content, style_config, width, height)

class TemplateManager:
    """模板管理器"""
    def __init__(self):
        self.templates_key = "templates"
        self.active_template_key = "active_template"
    
    def load_templates(self):
        """加载所有模板"""
        try:
            templates_data = redis_client.get(self.templates_key)
            if templates_data:
                templates = json.loads(templates_data)
                # 确保返回的是字典，不是字符串
                if isinstance(templates, str):
                    templates = json.loads(templates)
                return templates
            
            # 如果没有模板，创建默认模板
            default_templates = self._create_default_templates()
            self.save_templates(default_templates)
            return default_templates
        except Exception as e:
            logging.error(f"加载模板失败: {e}")
            return {}
    
    def save_templates(self, templates):
        """保存所有模板"""
        try:
            redis_client.set(self.templates_key, json.dumps(templates, ensure_ascii=False, indent=2))
            return True
        except Exception as e:
            logging.error(f"保存模板失败: {e}")
            return False
    
    def get_template(self, template_id):
        """获取单个模板"""
        templates = self.load_templates()
        return templates.get(template_id)
    
    def create_template(self, template_data):
        """创建新模板"""
        try:
            templates = self.load_templates()
            
            # 生成模板ID
            template_id = str(uuid.uuid4())[:8]
            
            # 创建模板
            template = {
                "id": template_id,
                "name": template_data.get('name', '新模板'),
                "description": template_data.get('description', ''),
                "width": template_data.get('width', 1920),
                "height": template_data.get('height', 1080),
                "layers": template_data.get('layers', []),
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            }
            
            templates[template_id] = template
            self.save_templates(templates)
            
            return template_id
        except Exception as e:
            logging.error(f"创建模板失败: {e}")
            return None
    
    def update_template(self, template_id, template_data):
        """更新模板"""
        try:
            templates = self.load_templates()
            
            if template_id not in templates:
                return False
            
            # 更新模板数据
            templates[template_id].update(template_data)
            templates[template_id]['updated_at'] = datetime.now().isoformat()
            
            self.save_templates(templates)
            return True
        except Exception as e:
            logging.error(f"更新模板失败: {e}")
            return False
    
    def delete_template(self, template_id):
        """删除模板"""
        try:
            templates = self.load_templates()
            
            if template_id not in templates:
                return False
            
            # 防止删除默认模板
            if template_id.startswith('default_'):
                return False
            
            del templates[template_id]
            self.save_templates(templates)
            return True
        except Exception as e:
            logging.error(f"删除模板失败: {e}")
            return False
    
    def duplicate_template(self, template_id, new_name):
        """复制模板"""
        try:
            templates = self.load_templates()
            
            if template_id not in templates:
                return None
            
            # 生成新模板ID
            new_template_id = str(uuid.uuid4())[:8]
            
            # 复制模板数据
            original = templates[template_id]
            new_template = original.copy()
            new_template['name'] = new_name
            new_template['created_at'] = datetime.now().isoformat()
            new_template['updated_at'] = datetime.now().isoformat()
            
            templates[new_template_id] = new_template
            self.save_templates(templates)
            
            return new_template_id
        except Exception as e:
            logging.error(f"复制模板失败: {e}")
            return None
    
    def set_active_template(self, template_id):
        """设置活动模板"""
        try:
            templates = self.load_templates()
            
            if template_id not in templates:
                return False
            
            redis_client.set(self.active_template_key, template_id)
            return True
        except Exception as e:
            logging.error(f"设置活动模板失败: {e}")
            return False
    
    def get_active_template(self):
        """获取活动模板"""
        try:
            template_id = redis_client.get(self.active_template_key)
            if template_id:
                return self.get_template(template_id)
            return None
        except Exception as e:
            logging.error(f"获取活动模板失败: {e}")
            return None
    
    def _create_default_templates(self):
        """创建默认模板"""
        return {
            "default_template": {
                "id": "default_template",
                "name": "默认模板",
                "description": "系统默认模板",
                "width": 1920,
                "height": 1080,
                "layers": [
                    {
                        "id": "score_display",
                        "type": "text",
                        "content": "{team_a} {score_a} - {score_b} {team_b}",
                        "position": {"x": 960, "y": 100},
                        "style": {
                            "fontSize": 72,
                            "color": "#ffffff",
                            "fontFamily": "Arial, sans-serif",
                            "backgroundColor": "#00000080",
                            "padding": 20,
                            "borderRadius": 10
                        },
                        "visible": True
                    },
                    {
                        "id": "period_display",
                        "type": "text", 
                        "content": "{period} {time}",
                        "position": {"x": 960, "y": 200},
                        "style": {
                            "fontSize": 36,
                            "color": "#ffffff", 
                            "fontFamily": "Arial, sans-serif",
                            "backgroundColor": "#00000080",
                            "padding": 10,
                            "borderRadius": 5
                        },
                        "visible": True
                    }
                ],
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat()
            }
        }

# 初始化模板管理器
template_manager = TemplateManager()

# 初始化管理器
stream_manager = StreamManager()

# 路由定义
@app.route('/')
def index():
    return render_template('index.html',
    redis_status="connected")

@app.route('/dashboard')
@app.route('/dashboard')
def dashboard():
    """控制面板"""
    active_streams = stream_manager.get_all_streams()
    current_score = redis_client.hgetall("current_score") or {
        'team_a': '主队', 'team_b': '客队', 'score_a': '0', 'score_b': '0'
    }
    
    # 获取模板数量
    templates_data = template_manager.load_templates()
    template_count = len(templates_data) if templates_data else 0
    
    return render_template('dashboard.html',
                         active_streams=active_streams,
                         current_score=current_score,
                         template_count=template_count)

@app.route('/templates')
def templates():
    """模板管理页面"""
    try:
        templates_data = template_manager.load_templates()
        active_template = template_manager.get_active_template()
        
        # 确保 templates_data 不是 None
        if templates_data is None:
            templates_data = {}
            
        return render_template('templates.html', 
                             templates=templates_data,
                             active_template=active_template["id"] if active_template else None,
                             redis_status="connected")
    except Exception as e:
        logging.error(f"模板页面加载失败: {e}")
        return render_template('templates.html', 
                             templates={},
                             active_template=None,
                             redis_status="connected")
@app.route('/api/templates', methods=['GET'])
def get_templates_api():
    """获取所有模板"""
    try:
        templates = template_manager.load_templates()
        active_template = template_manager.get_active_template()
        
        # 确保 templates 不是 None
        if templates is None:
            templates = {}
            
        return jsonify({
            "templates": templates,
            "active_template": active_template["id"] if active_template else None
        })
    except Exception as e:
        logging.error(f"获取模板API失败: {e}")
        return jsonify({"error": "获取模板失败"}), 500

@app.route('/api/templates', methods=['POST'])
def create_template_api():
    """创建新模板"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "请求数据为空"}), 400
        
        # 基本验证
        if not data.get('name'):
            return jsonify({"error": "模板名称不能为空"}), 400
        
        # 如果选择了基础模板，先获取基础模板数据
        base_template_id = data.get('base_template')
        if base_template_id:
            base_template = template_manager.get_template(base_template_id)
            if base_template:
                # 合并数据，但保留新名称和描述
                base_template = base_template.copy()
                base_template['name'] = data.get('name')
                base_template['description'] = data.get('description', '')
                base_template['width'] = data.get('width', base_template.get('width', 1920))
                base_template['height'] = data.get('height', base_template.get('height', 1080))
                data = base_template
        
        template_id = template_manager.create_template(data)
        
        if template_id:
            return jsonify({
                "status": "success", 
                "template_id": template_id,
                "message": "模板创建成功"
            })
        else:
            return jsonify({"error": "创建模板失败"}), 500
            
    except Exception as e:
        logging.error(f"创建模板API失败: {e}")
        return jsonify({"error": "创建模板失败"}), 500

@app.route('/api/templates/<template_id>', methods=['GET'])
def get_template_api(template_id):
    """获取单个模板"""
    try:
        template = template_manager.get_template(template_id)
        if template:
            return jsonify(template)
        else:
            return jsonify({"error": "模板不存在"}), 404
    except Exception as e:
        logging.error(f"获取模板API失败: {e}")
        return jsonify({"error": "获取模板失败"}), 500

@app.route('/api/templates/<template_id>', methods=['PUT'])
def update_template_api(template_id):
    """更新模板"""
    try:
        data = request.get_json()
        
        if template_manager.update_template(template_id, data):
            return jsonify({"status": "success", "message": "模板更新成功"})
        else:
            return jsonify({"error": "模板更新失败"}), 500
    except Exception as e:
        logging.error(f"更新模板API失败: {e}")
        return jsonify({"error": "更新模板失败"}), 500

@app.route('/api/templates/<template_id>', methods=['DELETE'])
def delete_template_api(template_id):
    """删除模板"""
    try:
        if template_manager.delete_template(template_id):
            return jsonify({"status": "success", "message": "模板删除成功"})
        else:
            return jsonify({"error": "模板删除失败"}), 500
    except Exception as e:
        logging.error(f"删除模板API失败: {e}")
        return jsonify({"error": "删除模板失败"}), 500

@app.route('/api/templates/<template_id>/apply', methods=['POST'])
def apply_template_api(template_id):
    """应用模板"""
    try:
        if template_manager.set_active_template(template_id):
            return jsonify({"status": "success", "message": "模板应用成功"})
        else:
            return jsonify({"error": "模板应用失败"}), 500
    except Exception as e:
        logging.error(f"应用模板API失败: {e}")
        return jsonify({"error": "应用模板失败"}), 500

@app.route('/api/templates/<template_id>/duplicate', methods=['POST'])
def duplicate_template_api(template_id):
    """复制模板"""
    try:
        data = request.get_json()
        new_name = data.get('name', f"副本_{template_id}")
        
        new_template_id = template_manager.duplicate_template(template_id, new_name)
        
        if new_template_id:
            return jsonify({
                "status": "success", 
                "template_id": new_template_id,
                "message": "模板复制成功"
            })
        else:
            return jsonify({"error": "模板复制失败"}), 500
    except Exception as e:
        logging.error(f"复制模板API失败: {e}")
        return jsonify({"error": "复制模板失败"}), 500
@app.route('/api/debug/templates')
def debug_templates():
    """调试模板数据"""
    try:
        # 检查Redis连接
        redis_status = "connected" if redis_client.ping() else "disconnected"
        
        # 检查模板数据
        templates_data = redis_client.get("templates")
        templates_count = 0
        if templates_data:
            templates = json.loads(templates_data)
            if isinstance(templates, dict):
                templates_count = len(templates)
        
        return jsonify({
            "redis_status": redis_status,
            "templates_data_exists": templates_data is not None,
            "templates_count": templates_count,
            "raw_templates_data": templates_data[:200] + "..." if templates_data else "None",
            "active_template": redis_client.get("active_template")
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/editor')
def editor():
    """模板编辑器页面"""
    template_id = request.args.get('template')
    
    try:
        template = template_manager.get_template(template_id)
        if not template:
            return render_template('error.html', 
                                 message="模板不存在",
                                 redis_status="connected"), 404
        
        # 获取可用的字体列表
        fonts = [
            "Arial", "Helvetica", "Times New Roman", "Courier New", 
            "Verdana", "Georgia", "Palatino", "Garamond", "Bookman",
            "Comic Sans MS", "Impact", "Lucida Sans Unicode"
        ]
        
        # 获取可用的样式预设
        styles = {
            "default": {
                "fontSize": 36,
                "color": "#ffffff",
                "fontFamily": "Arial",
                "backgroundColor": "#00000080",
                "padding": 10,
                "borderRadius": 5
            },
            "large": {
                "fontSize": 72,
                "color": "#ffffff",
                "fontFamily": "Arial",
                "backgroundColor": "#00000080",
                "padding": 20,
                "borderRadius": 10
            },
            "small": {
                "fontSize": 24,
                "color": "#ffffff", 
                "fontFamily": "Arial",
                "backgroundColor": "#00000080",
                "padding": 5,
                "borderRadius": 3
            }
        }
        
        return render_template('editor.html',
                            template=template,
                            template_id=template_id,
                            fonts=fonts,
                            styles=styles,
                            redis_status="connected")
        
    except Exception as e:
        logging.error(f"加载编辑器失败: {e}")
        return render_template('error.html',
                             message="加载编辑器失败",
                             redis_status="connected"), 500

@app.route('/api/templates/<template_id>/save', methods=['POST'])
def save_template_api(template_id):
    """保存模板"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "请求数据为空"}), 400
        
        # 更新模板数据
        update_data = {
            "name": data.get('name'),
            "description": data.get('description'),
            "width": data.get('width'),
            "height": data.get('height'),
            "layers": data.get('layers', []),
            "updated_at": datetime.now().isoformat()
        }
        
        if template_manager.update_template(template_id, update_data):
            return jsonify({"status": "success", "message": "模板保存成功"})
        else:
            return jsonify({"error": "保存模板失败"}), 500
            
    except Exception as e:
        logging.error(f"保存模板API失败: {e}")
        return jsonify({"error": "保存模板失败"}), 500

@app.route('/api/templates/<template_id>/preview', methods=['POST'])
def generate_template_preview_api(template_id):
    """生成模板预览图"""
    try:
        data = request.get_json()
        template_data = data.get('template')
        
        if not template_data:
            return jsonify({"error": "模板数据为空"}), 400
        
        # 使用图像处理器生成预览
        from image_processor import ImageProcessor
        image_processor = ImageProcessor()
        
        # 生成预览图片
        preview_image = generate_template_preview(template_data, image_processor)
        if not preview_image:
            return jsonify({"error": "生成预览失败"}), 500
        
        # 保存预览图片
        preview_path = f"tmp/preview_{template_id}.png"
        preview_image.save(preview_path, "PNG")
        
        return send_file(preview_path, mimetype='image/png')
        
    except Exception as e:
        logging.error(f"生成模板预览失败: {e}")
        return jsonify({"error": "生成预览失败"}), 500

def generate_template_preview(template_data, image_processor):
    """生成模板预览"""
    try:
        width = template_data.get('width', 1920)
        height = template_data.get('height', 1080)
        
        # 创建透明背景
        from PIL import Image
        frame = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        
        # 处理所有图层
        for layer in template_data.get('layers', []):
            if not layer.get('visible', True):
                continue
            
            if layer['type'] == 'text':
                layer_frame = process_layer_for_preview(layer, width, height, image_processor)
                if layer_frame:
                    # 合并图层
                    frame = Image.alpha_composite(frame, layer_frame)
        
        return frame
        
    except Exception as e:
        logging.error(f"生成模板预览失败: {e}")
        return None

def process_layer_for_preview(layer, width, height, image_processor):
    """处理图层生成预览"""
    try:
        if layer['type'] == 'text':
            # 使用示例数据替换模板变量
            content = layer['content']
            sample_data = {
                'team_a': '主队',
                'team_b': '客队',
                'score_a': '0',
                'score_b': '0',
                'period': '第一节',
                'time': '12:00'
            }
            
            for key, value in sample_data.items():
                content = content.replace(f"{{{key}}}", str(value))
            
            # 生成文字图片
            return image_processor.generate_text_image(content, layer.get('style', {}), width, height)
        
        # 可以添加其他图层类型的处理（如图片图层）
        return None
        
    except Exception as e:
        logging.error(f"处理图层预览失败: {e}")
        return None

@app.route('/api/preview/generate', methods=['POST'])
def generate_preview_api():
    """生成模板预览"""
    try:
        data = request.get_json()
        template_id = data.get('template_id')
        
        # 这里应该生成实际的预览图片
        # 暂时返回成功状态，前端会显示占位符
        
        return jsonify({
            "status": "success", 
            "message": "预览生成功能开发中"
        })
    except Exception as e:
        logging.error(f"生成预览API失败: {e}")
        return jsonify({"error": "生成预览失败"}), 500

@app.route('/streams')
def streams():
    """流管理页面"""
    return render_template('streams.html',redis_status="connected")

# API 路由 - 流管理
@app.route('/api/streams', methods=['GET'])
def get_streams_api():
    """获取所有流配置"""
    streams = redis_client.hgetall("stream_configs") or {}
    stream_configs = {}
    for stream_id, config_json in streams.items():
        stream_configs[stream_id] = json.loads(config_json)
    
    return jsonify(stream_configs)

@app.route('/api/streams', methods=['POST'])
def create_stream_api():
    """创建流配置"""
    data = request.json
    
    required_fields = ['name', 'input_url', 'output_url']
    if not all(field in data for field in required_fields):
        return jsonify({"error": "缺少必要字段"}), 400
    
    stream_id = str(uuid.uuid4())
    data['id'] = stream_id
    data['created_at'] = datetime.now().isoformat()
    data['status'] = 'stopped'
    
    # 保存到Redis
    redis_client.hset("stream_configs", stream_id, json.dumps(data))
    
    return jsonify({"status": "success", "stream_id": stream_id})

@app.route('/api/streams/<stream_id>', methods=['PUT'])
def update_stream_api(stream_id):
    """更新流配置"""
    data = request.json
    
    existing_config = redis_client.hget("stream_configs", stream_id)
    if not existing_config:
        return jsonify({"error": "流配置不存在"}), 404
    
    existing_data = json.loads(existing_config)
    existing_data.update(data)
    existing_data['updated_at'] = datetime.now().isoformat()
    
    redis_client.hset("stream_configs", stream_id, json.dumps(existing_data))
    
    return jsonify({"status": "success"})

@app.route('/api/streams/<stream_id>', methods=['DELETE'])
def delete_stream_api(stream_id):
    """删除流配置"""
    # 先停止流处理
    stream_manager.stop_stream_processing(stream_id)
    
    # 删除配置
    redis_client.hdel("stream_configs", stream_id)
    
    return jsonify({"status": "success"})

@app.route('/api/streams/<stream_id>/start', methods=['POST'])
def start_stream_api(stream_id):
    """启动流处理"""
    stream_config = redis_client.hget("stream_configs", stream_id)
    if not stream_config:
        return jsonify({"error": "流配置不存在"}), 404
    
    config_data = json.loads(stream_config)
    
    # 更新状态
    config_data['status'] = 'starting'
    redis_client.hset("stream_configs", stream_id, json.dumps(config_data))
    
    # 启动流处理
    if stream_manager.start_stream_processing(config_data):
        config_data['status'] = 'running'
        redis_client.hset("stream_configs", stream_id, json.dumps(config_data))
        return jsonify({"status": "success"})
    else:
        return jsonify({"error": "启动流处理失败"}), 500

@app.route('/api/streams/<stream_id>/stop', methods=['POST'])
def stop_stream_api(stream_id):
    """停止流处理"""
    if stream_manager.stop_stream_processing(stream_id):
        # 更新状态
        stream_config = redis_client.hget("stream_configs", stream_id)
        if stream_config:
            config_data = json.loads(stream_config)
            config_data['status'] = 'stopped'
            redis_client.hset("stream_configs", stream_id, json.dumps(config_data))
        
        return jsonify({"status": "success"})
    else:
        return jsonify({"error": "停止流处理失败"}), 500

@app.route('/api/streams/<stream_id>/status', methods=['GET'])
def get_stream_status_api(stream_id):
    """获取流状态"""
    status = stream_manager.get_stream_status(stream_id)
    if status:
        return jsonify(status)
    else:
        return jsonify({"error": "流不存在"}), 404

# API 路由 - 比分管理
@app.route('/api/score', methods=['GET'])
def get_score_api():
    """获取当前比分"""
    score_data = redis_client.hgetall("current_score") or {
        'team_a': '主队', 'team_b': '客队', 'score_a': '0', 'score_b': '0'
    }
    return jsonify(score_data)

@app.route('/api/score', methods=['POST'])
def update_score_api():
    """更新比分"""
    data = request.json
    redis_client.hset("current_score", mapping=data)
    return jsonify({"status": "success"})

# API 路由 - 阿里云直播
@app.route('/api/aliyun/streams', methods=['GET'])
def get_aliyun_streams_api():
    """获取阿里云直播流列表"""
    # 这里需要集成阿里云直播SDK
    # 暂时返回模拟数据
    return jsonify({
        "streams": [
            {
                "id": "stream1",
                "name": "主直播流",
                "push_url": "rtmp://push-domain.com/app/stream1",
                "pull_url": "rtmp://pull-domain.com/app/stream1",
                "status": "online"
            }
        ]
    })

@app.route('/api/aliyun/streams/generate', methods=['POST'])
def generate_aliyun_stream_api():
    """生成阿里云直播流地址"""
    data = request.json
    stream_name = data.get('stream_name', f"stream_{int(time.time())}")
    
    # 生成推流和拉流地址（这里需要集成阿里云SDK）
    push_domain = os.environ.get('ALIYUN_LIVE_PUSH_DOMAIN', 'push-domain.com')
    pull_domain = os.environ.get('ALIYUN_LIVE_PULL_DOMAIN', 'pull-domain.com')
    app_name = os.environ.get('ALIYUN_LIVE_APP_NAME', 'live')
    
    push_url = f"rtmp://{push_domain}/{app_name}/{stream_name}"
    pull_rtmp_url = f"rtmp://{pull_domain}/{app_name}/{stream_name}"
    pull_hls_url = f"http://{pull_domain}/{app_name}/{stream_name}.m3u8"
    pull_flv_url = f"http://{pull_domain}/{app_name}/{stream_name}.flv"
    
    return jsonify({
        "push_url": push_url,
        "pull_urls": {
            "rtmp": pull_rtmp_url,
            "hls": pull_hls_url,
            "flv": pull_flv_url
        },
        "stream_name": stream_name
    })

# 健康检查
@app.route('/health')
def health_check():
    """健康检查"""
    try:
        # 检查Redis连接
        redis_client.ping()
        
        # 检查流处理状态
        active_streams = stream_manager.get_all_streams()
        
        return jsonify({
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "redis": "connected",
            "active_streams": len(active_streams),
            "version": "1.0.0"
        })
    except Exception as e:
        return jsonify({
            "status": "unhealthy",
            "error": str(e)
        }), 503

# 优雅关闭
def signal_handler(signum, frame):
    """信号处理"""
    logging.info("接收到关闭信号，正在停止所有流处理...")
    active_streams = stream_manager.get_all_streams()
    for stream_id in active_streams.keys():
        stream_manager.stop_stream_processing(stream_id)
    sys.exit(0)

# 注册信号处理
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

if __name__ == '__main__':
    # 设置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s %(name)s %(message)s'
    )
    
    # 启动应用
    app.run(
        host=os.environ.get('HOST', '0.0.0.0'),
        port=int(os.environ.get('PORT', 5000)),
        debug=os.environ.get('DEBUG', 'False').lower() == 'true'
    )