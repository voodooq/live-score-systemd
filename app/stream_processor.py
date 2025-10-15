import subprocess
import threading
import time
import logging
import os
from PIL import Image, ImageDraw, ImageFont

class StreamProcessor:
    """高级流处理器"""
    
    def __init__(self, stream_config):
        self.stream_config = stream_config
        self.process = None
        self.running = False
        self.thread = None
        self.subtitle_thread = None
        
    def start(self):
        """启动流处理"""
        self.running = True
        self.thread = threading.Thread(target=self._process_stream)
        self.thread.daemon = True
        self.thread.start()
        
    def stop(self):
        """停止流处理"""
        self.running = False
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process = None
            
    def _process_stream(self):
        """处理视频流主循环"""
        while self.running:
            try:
                self._run_ffmpeg()
                if self.running:
                    logging.info("FFmpeg进程退出，5秒后重启...")
                    time.sleep(5)
            except Exception as e:
                logging.error(f"流处理错误: {e}")
                if self.running:
                    time.sleep(5)
                    
    def _run_ffmpeg(self):
        """运行FFmpeg命令"""
        input_url = self.stream_config['input_url']
        output_url = self.stream_config['output_url']
        
        # 字幕文件
        subtitle_file = f"/tmp/subtitle_{self.stream_config['id']}.png"
        
        # 启动字幕更新
        self._start_subtitle_updater(subtitle_file)
        
        # 构建FFmpeg命令
        ffmpeg_cmd = self._build_ffmpeg_command(input_url, output_url, subtitle_file)
        
        logging.info(f"执行FFmpeg命令: {' '.join(ffmpeg_cmd)}")
        
        self.process = subprocess.Popen(
            ffmpeg_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1
        )
        
        # 读取输出
        for line in self.process.stdout:
            if not self.running:
                break
            if line.strip():
                logging.debug(f"FFmpeg[{self.stream_config['id']}]: {line.strip()}")
                
        # 等待进程结束
        return_code = self.process.wait()
        logging.info(f"FFmpeg进程退出，返回码: {return_code}")
        
    def _build_ffmpeg_command(self, input_url, output_url, subtitle_file):
        """构建FFmpeg命令"""
        cmd = [
            'ffmpeg',
            '-i', input_url,
            '-i', subtitle_file,
            '-filter_complex', '[0:v][1:v]overlay=0:0:shortest=1',
            '-c:v', 'libx264',
            '-preset', os.environ.get('FFMPEG_PRESET', 'veryfast'),
            '-tune', 'zerolatency',
            '-c:a', 'aac',
            '-b:v', '2500k',
            '-b:a', '128k',
            '-f', 'flv',
            output_url
        ]
        
        # 添加性能优化参数
        cmd.extend([
            '-threads', os.environ.get('FFMPEG_THREADS', '2'),
            '-bufsize', os.environ.get('FFMPEG_BUFFER_SIZE', '4096k'),
            '-maxrate', '3000k',
            '-r', '30',  # 帧率
        ])
        
        return cmd
        
    def _start_subtitle_updater(self, subtitle_file):
        """启动字幕更新器"""
        self.subtitle_thread = threading.Thread(
            target=self._update_subtitle_loop,
            args=(subtitle_file,),
            daemon=True
        )
        self.subtitle_thread.start()
        
    def _update_subtitle_loop(self, subtitle_file):
        """字幕更新循环"""
        import redis
        from template_manager import TemplateManager
        from image_processor import ImageProcessor
        
        redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)
        template_manager = TemplateManager()
        image_processor = ImageProcessor()
        
        while self.running:
            try:
                # 获取当前配置
                score_data = redis_client.hgetall("current_score") or {}
                template_id = self.stream_config.get('template_id', 'default')
                template = template_manager.get_template(template_id)
                
                if template:
                    # 生成字幕图片
                    subtitle_image = self._generate_subtitle_image(template, score_data, image_processor)
                    if subtitle_image:
                        subtitle_image.save(subtitle_file)
                        
                time.sleep(1)  # 1秒更新一次
                
            except Exception as e:
                logging.error(f"字幕更新错误: {e}")
                time.sleep(5)
                
    def _generate_subtitle_image(self, template, score_data, image_processor):
        """生成字幕图片"""
        width = template.get('width', 1920)
        height = template.get('height', 1080)
        
        # 创建透明背景
        image = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        
        # 处理图层
        for layer in template.get('layers', []):
            if not layer.get('visible', True):
                continue
                
            if layer['type'] == 'text':
                self._draw_text_layer(draw, layer, score_data, width, height)
                
        return image
        
    def _draw_text_layer(self, draw, layer, score_data, width, height):
        """绘制文字图层"""
        # 替换模板变量
        content = layer['content']
        for key, value in score_data.items():
            content = content.replace(f"{{{key}}}", str(value))
            
        # 获取样式
        from template_manager import TemplateManager
        template_manager = TemplateManager()
        style_id = layer.get('style')
        style_config = template_manager.get_style(style_id) or {}
        
        # 设置字体
        font_size = style_config.get('font_size', 24)
        font_path = style_config.get('font_path')
        
        try:
            if font_path and os.path.exists(font_path):
                font = ImageFont.truetype(font_path, font_size)
            else:
                font = ImageFont.load_default()
        except:
            font = ImageFont.load_default()
            
        # 计算位置
        position = layer.get('position', {})
        x = self._calculate_position(position.get('x', 'center'), width, 0)
        y = self._calculate_position(position.get('y', 0), height, 0)
        x += position.get('offset_x', 0)
        y += position.get('offset_y', 0)
        
        # 绘制文字
        color = style_config.get('font_color', '#FFFFFF')
        draw.text((x, y), content, fill=color, font=font)
        
    def _calculate_position(self, position, container_size, element_size):
        """计算位置"""
        if isinstance(position, str):
            if position == 'left':
                return 0
            elif position == 'center':
                return (container_size - element_size) // 2
            elif position == 'right':
                return container_size - element_size
            else:
                return 0
        else:
            return int(position)