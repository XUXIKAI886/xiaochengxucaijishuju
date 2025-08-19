# -*- coding: utf-8 -*-
"""
美团外卖数据监控应用主程序入口
负责协调各个模块的运行
"""

import os
import sys
import logging
import argparse
from pathlib import Path
from datetime import datetime

# 添加项目根目录到Python路径
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.append(str(PROJECT_ROOT))

# 导入项目模块
from src.config.settings import *
from src.python.api_server import create_api_server
from src.python.data_parser import parse_data_files
from src.python.data_monitor import create_monitor
from src.python.excel_generator import generate_product_excel

# 配置日志
def setup_logging():
    """配置日志系统"""
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # 创建日志目录
    log_dir = PROJECT_ROOT / "data"
    log_dir.mkdir(exist_ok=True)
    
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        handlers=[
            logging.FileHandler(log_dir / "app.log", encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )

class MeituanDataMonitorApp:
    """美团数据监控应用主类"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.api_server = None
        
        # 初始化配置
        if not init_config():
            self.logger.error("配置初始化失败")
            sys.exit(1)
        
        self.logger.info("美团数据监控应用初始化完成")
    
    def run_server_mode(self):
        """运行服务器模式"""
        try:
            self.logger.info("启动服务器模式...")
            
            # 创建并启动API服务器
            self.api_server = create_api_server()
            
            self.logger.info(f"API服务器将在 http://{API_SERVER_HOST}:{API_SERVER_PORT} 启动")
            self.api_server.run(host=API_SERVER_HOST, port=API_SERVER_PORT)
            
        except KeyboardInterrupt:
            self.logger.info("收到退出信号")
        except Exception as e:
            self.logger.error(f"服务器模式运行失败: {e}")
            raise
        finally:
            self.logger.info("服务器模式已停止")
    
    def run_cli_mode(self, export_excel: bool = False, force_process: bool = False):
        """运行命令行模式"""
        try:
            self.logger.info("启动命令行模式...")
            
            if force_process:
                self.logger.info("强制处理数据文件...")
                self._process_files(export_excel)
            else:
                self.logger.info("启动文件监控...")
                self._start_file_monitoring(export_excel)
                
        except KeyboardInterrupt:
            self.logger.info("收到退出信号")
        except Exception as e:
            self.logger.error(f"命令行模式运行失败: {e}")
            raise
        finally:
            self.logger.info("命令行模式已停止")
    
    def _process_files(self, export_excel: bool = False):
        """处理数据文件"""
        try:
            self.logger.info("开始处理数据文件...")
            
            # 解析数据
            parser = parse_data_files(SOURCE_FILE_1, SOURCE_FILE_2)
            if not parser:
                self.logger.error("数据解析失败")
                return
            
            products = parser.get_products()
            self.logger.info(f"解析完成，获得 {len(products)} 个产品")
            
            # 导出Excel
            if export_excel and products:
                self.logger.info("开始导出Excel报告...")
                excel_path = generate_product_excel(products, str(EXCEL_OUTPUT_DIR))
                self.logger.info(f"Excel报告已生成: {excel_path}")
            
            # 输出统计信息
            stats = parser.get_statistics()
            self.logger.info(f"处理统计: {stats}")
            
        except Exception as e:
            self.logger.error(f"处理文件时出错: {e}")
            raise
    
    def _start_file_monitoring(self, export_excel: bool = False):
        """启动文件监控"""
        try:
            # 文件变化回调函数
            def file_change_callback(file_path: str):
                self.logger.info(f"检测到文件变化: {file_path}")
                self._process_files(export_excel)
            
            # 创建监控器
            source_files = [SOURCE_FILE_1, SOURCE_FILE_2]
            monitor = create_monitor(source_files, file_change_callback)
            
            # 启动监控
            if monitor.start_monitoring():
                self.logger.info("文件监控启动成功，按 Ctrl+C 退出...")
                
                # 保持运行
                import time
                while True:
                    time.sleep(1)
            else:
                self.logger.error("文件监控启动失败")
                
        except Exception as e:
            self.logger.error(f"文件监控失败: {e}")
            raise
    
    def check_environment(self):
        """检查运行环境"""
        self.logger.info("检查运行环境...")
        
        # 检查Python版本
        python_version = sys.version_info
        self.logger.info(f"Python版本: {python_version.major}.{python_version.minor}.{python_version.micro}")
        
        # 检查数据源文件
        for file_path in [SOURCE_FILE_1, SOURCE_FILE_2]:
            if os.path.exists(file_path):
                stat = os.stat(file_path)
                self.logger.info(f"数据源文件: {file_path} (大小: {stat.st_size} 字节)")
            else:
                self.logger.warning(f"数据源文件不存在: {file_path}")
        
        # 检查输出目录
        for directory in [IMAGE_OUTPUT_DIR, EXCEL_OUTPUT_DIR]:
            if directory.exists():
                self.logger.info(f"输出目录: {directory}")
            else:
                self.logger.warning(f"输出目录不存在，将自动创建: {directory}")
                directory.mkdir(parents=True, exist_ok=True)
        
        self.logger.info("环境检查完成")

def main():
    """主函数"""
    # 设置日志
    setup_logging()
    
    # 命令行参数解析
    parser = argparse.ArgumentParser(description='美团外卖数据监控应用')
    parser.add_argument('--mode', choices=['server', 'cli'], default='server',
                       help='运行模式: server(服务器模式) 或 cli(命令行模式)')
    parser.add_argument('--export-excel', action='store_true',
                       help='CLI模式下自动导出Excel报告')
    parser.add_argument('--force-process', action='store_true',
                       help='CLI模式下强制处理数据文件（不监控）')
    parser.add_argument('--check-env', action='store_true',
                       help='检查运行环境')
    
    args = parser.parse_args()
    
    # 创建应用实例
    app = MeituanDataMonitorApp()
    
    # 检查环境
    if args.check_env:
        app.check_environment()
        return
    
    # 根据模式运行
    if args.mode == 'server':
        app.run_server_mode()
    elif args.mode == 'cli':
        app.run_cli_mode(
            export_excel=args.export_excel,
            force_process=args.force_process
        )

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n程序被用户中断")
        sys.exit(0)
    except Exception as e:
        print(f"\n程序运行出错: {e}")
        sys.exit(1)