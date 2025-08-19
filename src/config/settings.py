# -*- coding: utf-8 -*-
"""
美团外卖数据监控应用配置管理模块
负责管理所有应用配置参数
"""

import os
from pathlib import Path

# 获取项目根目录
PROJECT_ROOT = Path(__file__).parent.parent.parent

# 文件路径配置 - 使用用户指定的路径
SOURCE_FILE_1 = Path(r"D:\ailun\xiaochengxumeituan.txt")  # 店铺信息和分类数据
SOURCE_FILE_2 = Path(r"D:\ailun\xiaochengxumeituan01.txt")  # 产品详情数据

# 备用路径（如果用户指定的路径不存在，使用项目根目录下的文件）
BACKUP_SOURCE_FILE_1 = PROJECT_ROOT / "xiaochengxumeituan.txt"
BACKUP_SOURCE_FILE_2 = PROJECT_ROOT / "xiaochengxumeituan01.txt"

# 输出路径配置
IMAGE_OUTPUT_DIR = PROJECT_ROOT / "data" / "images"
EXCEL_OUTPUT_DIR = PROJECT_ROOT / "data" / "reports"

# 监控配置
FILE_CHECK_INTERVAL = 2  # 文件检查间隔(秒)
API_SERVER_PORT = 9000  # API服务端口
API_SERVER_HOST = "127.0.0.1"  # API服务主机

# 下载配置
MAX_IMAGE_SIZE_MB = 10  # 最大图片大小限制(MB)
DOWNLOAD_RETRY_COUNT = 3  # 下载重试次数
DOWNLOAD_TIMEOUT = 30  # 下载超时时间(秒)
MAX_CONCURRENT_DOWNLOADS = 5  # 最大并发下载数

# 数据库配置（预留）
DATABASE_PATH = PROJECT_ROOT / "data" / "monitor.db"

# 日志配置
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_FILE = PROJECT_ROOT / "data" / "monitor.log"

# Excel配置
EXCEL_COLUMNS = [
    "分类名称",
    "产品名称", 
    "产品价格",
    "图片URL",
    "本地图片路径",
    "提取时间"
]

# 创建必要的目录
def ensure_directories():
    """确保所有必要的目录存在"""
    directories = [
        IMAGE_OUTPUT_DIR,
        EXCEL_OUTPUT_DIR,
        PROJECT_ROOT / "data"
    ]
    
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)

# 验证配置
def validate_config():
    """验证配置的有效性"""
    errors = []
    warnings = []
    
    # 检查源文件是否存在
    file1_exists = Path(SOURCE_FILE_1).exists()
    file2_exists = Path(SOURCE_FILE_2).exists()
    backup1_exists = Path(BACKUP_SOURCE_FILE_1).exists()
    backup2_exists = Path(BACKUP_SOURCE_FILE_2).exists()
    
    if not file1_exists and not backup1_exists:
        errors.append(f"源文件1及备用文件都不存在: {SOURCE_FILE_1} / {BACKUP_SOURCE_FILE_1}")
    elif not file1_exists:
        warnings.append(f"使用备用文件1: {BACKUP_SOURCE_FILE_1}")
    
    if not file2_exists and not backup2_exists:
        errors.append(f"源文件2及备用文件都不存在: {SOURCE_FILE_2} / {BACKUP_SOURCE_FILE_2}")
    elif not file2_exists:
        warnings.append(f"使用备用文件2: {BACKUP_SOURCE_FILE_2}")
    
    # 检查端口是否可用
    if not (1024 <= API_SERVER_PORT <= 65535):
        errors.append(f"API端口无效: {API_SERVER_PORT}")
    
    return errors, warnings

# 初始化配置
def init_config():
    """初始化配置环境"""
    ensure_directories()
    errors, warnings = validate_config()
    
    if errors:
        print("配置验证失败:")
        for error in errors:
            print(f"  - {error}")
        return False
    
    if warnings:
        print("配置警告:")
        for warning in warnings:
            print(f"  - {warning}")
    
    print("配置验证通过")
    return True

if __name__ == "__main__":
    init_config()