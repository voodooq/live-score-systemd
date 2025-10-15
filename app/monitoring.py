# app/monitoring.py
import psutil
import time
from datetime import datetime
import redis
import logging

class SystemMonitor:
    def __init__(self, redis_client):
        self.redis = redis_client
        self.logger = logging.getLogger('monitor')
    
    def collect_metrics(self):
        """收集系统指标"""
        metrics = {
            'timestamp': datetime.now().isoformat(),
            'cpu_percent': psutil.cpu_percent(interval=1),
            'memory_percent': psutil.virtual_memory().percent,
            'disk_usage': psutil.disk_usage('/').percent,
            'network_io': psutil.net_io_counters()._asdict(),
            'active_streams': len(self.redis.smembers('active_streams'))
        }
        
        # 存储到 Redis
        self.redis.setex('system_metrics', 300, str(metrics))
        self.redis.lpush('metrics_history', str(metrics))
        self.redis.ltrim('metrics_history', 0, 1000)  # 保留最近1000条记录
        
        return metrics
    
    def start_monitoring(self):
        """启动监控循环"""
        while True:
            try:
                metrics = self.collect_metrics()
                self.logger.debug(f"收集到指标: {metrics}")
                time.sleep(60)  # 每分钟收集一次
            except Exception as e:
                self.logger.error(f"监控收集错误: {e}")
                time.sleep(10)