# -*- coding: utf-8 -*-
"""
美团外卖数据文件监控模块
负责监控指定文件变化并触发数据处理流程
"""

import os
import time
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, Optional
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FileChangeHandler(FileSystemEventHandler):
    """文件变化处理器"""
    
    def __init__(self, callback: Callable[[str], None], target_files: list):
        super().__init__()
        self.callback = callback
        self.target_files = [os.path.abspath(f) for f in target_files]
        self.last_modified = {}
        
        # 初始化文件修改时间
        for file_path in self.target_files:
            if os.path.exists(file_path):
                self.last_modified[file_path] = os.path.getmtime(file_path)
    
    def on_modified(self, event):
        """文件修改事件处理"""
        if event.is_directory:
            return
            
        file_path = os.path.abspath(event.src_path)
        
        # 检查是否为目标文件
        if file_path in self.target_files:
            current_time = time.time()
            last_time = self.last_modified.get(file_path, 0)
            
            # 防止重复触发，设置最小间隔1秒
            if current_time - last_time > 1:
                self.last_modified[file_path] = current_time
                logger.info(f"检测到文件变化: {file_path}")
                
                # 异步调用回调函数
                threading.Thread(
                    target=self._safe_callback,
                    args=(file_path,),
                    daemon=True
                ).start()
    
    def _safe_callback(self, file_path: str):
        """安全的回调函数执行"""
        try:
            self.callback(file_path)
        except Exception as e:
            logger.error(f"回调函数执行出错: {e}")

class DataMonitor:
    """数据文件监控器"""
    
    def __init__(self, source_files: list, callback: Callable[[str], None]):
        """
        初始化监控器
        
        Args:
            source_files: 要监控的文件列表
            callback: 文件变化时的回调函数
        """
        self.source_files = source_files
        self.callback = callback
        self.observer = None
        self.is_running = False
        self.handler = None
        
        # 验证文件路径
        self._validate_files()
    
    def _validate_files(self):
        """验证文件路径有效性"""
        missing_files = []
        
        for file_path in self.source_files:
            if not os.path.exists(file_path):
                missing_files.append(file_path)
                logger.warning(f"监控文件不存在: {file_path}")
        
        if missing_files:
            logger.warning(f"有 {len(missing_files)} 个文件不存在，监控器将等待文件创建")
    
    def start_monitoring(self) -> bool:
        """开始文件监控"""
        try:
            if self.is_running:
                logger.warning("监控器已在运行中")
                return True
            
            logger.info("启动文件监控服务...")
            
            # 创建观察者和处理器
            self.observer = Observer()
            self.handler = FileChangeHandler(self.callback, self.source_files)
            
            # 为每个文件的目录添加监控
            monitored_dirs = set()
            for file_path in self.source_files:
                dir_path = os.path.dirname(os.path.abspath(file_path))
                if dir_path not in monitored_dirs:
                    self.observer.schedule(self.handler, dir_path, recursive=False)
                    monitored_dirs.add(dir_path)
                    logger.info(f"监控目录: {dir_path}")
            
            # 启动观察者
            self.observer.start()
            self.is_running = True
            
            logger.info("文件监控服务启动成功")
            return True
            
        except Exception as e:
            logger.error(f"启动监控服务失败: {e}")
            return False
    
    def stop_monitoring(self):
        """停止文件监控"""
        try:
            if not self.is_running:
                logger.warning("监控器未在运行")
                return
            
            logger.info("停止文件监控服务...")
            
            if self.observer:
                self.observer.stop()
                self.observer.join(timeout=5)
                self.observer = None
            
            self.handler = None
            self.is_running = False
            
            logger.info("文件监控服务已停止")
            
        except Exception as e:
            logger.error(f"停止监控服务时出错: {e}")
    
    def get_status(self) -> Dict:
        """获取监控器状态"""
        file_status = {}
        
        for file_path in self.source_files:
            file_path_str = str(file_path)  # 确保键是字符串
            if os.path.exists(file_path):
                stat = os.stat(file_path)
                file_status[file_path_str] = {
                    'exists': True,
                    'size': stat.st_size,
                    'modified': datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
                }
            else:
                file_status[file_path_str] = {
                    'exists': False,
                    'size': 0,
                    'modified': '未知'
                }
        
        return {
            'is_running': self.is_running,
            'monitored_files': len(self.source_files),
            'file_status': file_status
        }
    
    def force_check(self):
        """强制检查所有文件"""
        logger.info("执行强制文件检查...")
        
        for file_path in self.source_files:
            if os.path.exists(file_path):
                logger.info(f"强制处理文件: {file_path}")
                threading.Thread(
                    target=self._safe_callback,
                    args=(file_path,),
                    daemon=True
                ).start()
            else:
                logger.warning(f"文件不存在，跳过: {file_path}")
    
    def _safe_callback(self, file_path: str):
        """安全的回调函数执行"""
        try:
            self.callback(file_path)
        except Exception as e:
            logger.error(f"回调函数执行出错: {e}")
    
    def __enter__(self):
        """上下文管理器入口"""
        self.start_monitoring()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.stop_monitoring()

def create_monitor(source_files: list, callback: Callable[[str], None]) -> DataMonitor:
    """
    创建数据监控器的便捷函数
    
    Args:
        source_files: 要监控的文件列表
        callback: 文件变化回调函数
    
    Returns:
        DataMonitor实例
    """
    return DataMonitor(source_files, callback)

if __name__ == "__main__":
    # 测试代码
    def test_callback(file_path: str):
        print(f"文件已更新: {file_path}")
        print(f"更新时间: {datetime.now()}")
    
    # 测试文件
    test_files = [
        r"D:\ailun\xiaochengxumeituan.txt",
        r"D:\ailun\xiaochengxumeituan01.txt"
    ]
    
    # 创建并启动监控器
    monitor = create_monitor(test_files, test_callback)
    
    try:
        monitor.start_monitoring()
        print("监控器已启动，按 Ctrl+C 退出...")
        
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("收到退出信号")
    finally:
        monitor.stop_monitoring()
        print("监控器已停止")