# image_processor.py
import logging
from PIL import Image, ImageDraw, ImageFont
import os

class ImageProcessor:
    """图像处理器"""
    
    def __init__(self):
        self.font_cache = {}
    
    def generate_text_image(self, text, style_config, width, height):
        """生成文字图片"""
        try:
            # 创建透明背景
            image = Image.new('RGBA', (width, height), (0, 0, 0, 0))
            draw = ImageDraw.Draw(image)
            
            # 获取字体
            font_size = style_config.get('fontSize', 36)
            font_path = self._get_font_path(style_config.get('fontFamily', 'Arial'))
            font = self._get_font(font_path, font_size)
            
            # 获取位置
            position = style_config.get('position', {})
            x = position.get('x', width // 2)
            y = position.get('y', height // 2)
            
            # 获取颜色
            color = style_config.get('color', '#ffffff')
            
            # 绘制文字
            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            
            # 如果有背景色，绘制背景
            bg_color = style_config.get('backgroundColor')
            if bg_color:
                padding = style_config.get('padding', 10)
                borderRadius = style_config.get('borderRadius', 5)
                
                bg_x1 = x - text_width // 2 - padding
                bg_y1 = y - text_height // 2 - padding
                bg_x2 = x + text_width // 2 + padding
                bg_y2 = y + text_height // 2 + padding
                
                draw.rounded_rectangle(
                    [bg_x1, bg_y1, bg_x2, bg_y2],
                    radius=borderRadius,
                    fill=bg_color
                )
            
            # 绘制文字
            draw.text(
                (x - text_width // 2, y - text_height // 2),
                text,
                font=font,
                fill=color
            )
            
            return image
            
        except Exception as e:
            logging.error(f"生成文字图片失败: {e}")
            return None
    
    def _get_font_path(self, font_family):
        """获取字体路径"""
        # 简单的字体映射
        font_map = {
            'Arial': 'arial.ttf',
            'Times New Roman': 'times.ttf',
            'Courier New': 'cour.ttf',
            'Verdana': 'verdana.ttf'
        }
        
        font_file = font_map.get(font_family, 'arial.ttf')
        
        # 在系统中查找字体
        font_paths = [
            f"/usr/share/fonts/truetype/{font_file}",
            f"/usr/share/fonts/TTF/{font_file}",
            f"C:/Windows/Fonts/{font_file}",
        ]
        
        for path in font_paths:
            if os.path.exists(path):
                return path
        
        # 如果找不到系统字体，使用PIL的默认字体
        return None
    
    def _get_font(self, font_path, size):
        """获取字体对象"""
        cache_key = f"{font_path}_{size}"
        
        if cache_key in self.font_cache:
            return self.font_cache[cache_key]
        
        try:
            if font_path and os.path.exists(font_path):
                font = ImageFont.truetype(font_path, size)
            else:
                font = ImageFont.load_default()
            
            self.font_cache[cache_key] = font
            return font
            
        except Exception as e:
            logging.error(f"加载字体失败: {e}")
            return ImageFont.load_default()