# -*- coding: utf-8 -*-
"""
美团外卖数据监控API服务模块
提供HTTP API供Electron前端调用
"""

import os
import sys
import asyncio
import logging
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from flask import Flask, request, jsonify
from flask_cors import CORS
import threading
import json

# 添加项目根目录到Python路径
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.append(str(PROJECT_ROOT))

# 导入项目模块
from src.config.settings import *
from src.python.data_parser import DataParser, parse_data_files, parse_initial_data, parse_incremental_update
from src.python.data_monitor import DataMonitor, create_monitor
from src.python.image_downloader import ImageDownloader, download_product_images
from src.python.excel_generator import ExcelGenerator, generate_product_excel, append_to_existing_excel

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class APIServer:
    """API服务器类"""
    
    def __init__(self):
        # 初始化Flask应用
        self.app = Flask(__name__)
        CORS(self.app)  # 启用跨域支持
        
        # 应用状态
        self.monitor = None
        self.is_monitoring = False
        self.current_products = []
        self.data_parser = None  # 保持数据解析器实例
        self.file_hashes = {}  # 存储文件哈希值用于变化检测
        self.initial_data_loaded = False  # 标记是否已加载初始数据
        self.processing_status = {
            'is_processing': False,
            'current_step': '',
            'progress': 0,
            'total_products': 0,
            'processed_products': 0,
            'downloaded_images': 0,
            'last_update': None
        }
        
        # 初始化配置
        init_config()
        
        # 注册路由
        self._register_routes()
    
    def _register_routes(self):
        """注册API路由"""
        
        @self.app.route('/api/start_monitor', methods=['POST'])
        def start_monitor():
            """启动文件监控"""
            try:
                if self.is_monitoring:
                    return jsonify({'success': False, 'message': '监控已在运行中'})
                
                logger.info("启动文件监控服务...")
                
                # 获取实际使用的文件路径
                source_files = self._get_actual_file_paths()
                self.monitor = create_monitor(source_files, self._file_change_callback)
                
                # 启动监控
                if self.monitor.start_monitoring():
                    self.is_monitoring = True
                    logger.info("文件监控服务启动成功")
                    
                    # 重置初始数据标记和所有缓存数据，确保重新处理所有数据
                    self.initial_data_loaded = False
                    self.current_products = []
                    self.file_hashes = {}
                    
                    # 重置数据解析器
                    if self.data_parser:
                        self.data_parser = None
                        logger.info("重置数据解析器实例")
                    
                    # 启动监控后完整处理两个文档
                    logger.info("启动监控后开始完整处理两个文档...")
                    threading.Thread(
                        target=self._process_all_documents_on_startup,
                        args=(source_files,),
                        daemon=True
                    ).start()
                    
                    return jsonify({'success': True, 'message': '监控启动成功，开始完整处理两个文档'})
                else:
                    return jsonify({'success': False, 'message': '监控启动失败'})
                    
            except Exception as e:
                logger.error(f"启动监控时出错: {e}")
                return jsonify({'success': False, 'message': f'启动失败: {str(e)}'})
        
        @self.app.route('/api/stop_monitor', methods=['POST'])
        def stop_monitor():
            """停止文件监控"""
            try:
                if not self.is_monitoring:
                    return jsonify({'success': False, 'message': '监控未在运行'})
                
                logger.info("停止文件监控服务...")
                
                if self.monitor:
                    self.monitor.stop_monitoring()
                    self.monitor = None
                
                self.is_monitoring = False
                logger.info("文件监控服务已停止")
                
                return jsonify({'success': True, 'message': '监控已停止'})
                
            except Exception as e:
                logger.error(f"停止监控时出错: {e}")
                return jsonify({'success': False, 'message': f'停止失败: {str(e)}'})
        
        @self.app.route('/api/status', methods=['GET'])
        def get_status():
            """获取监控状态"""
            try:
                # 获取实际使用的文件路径
                actual_files = self._get_actual_file_paths()
                
                status = {
                    'is_monitoring': self.is_monitoring,
                    'total_products': len(self.current_products),
                    'processing_status': self.processing_status.copy(),
                    'monitor_files': [str(f) for f in actual_files],  # 转换为字符串
                    'server_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'files_exist': [f.exists() for f in actual_files]  # 添加文件是否存在的状态
                }
                
                # 添加文件状态
                if self.monitor:
                    try:
                        monitor_status = self.monitor.get_status()
                        status['file_status'] = monitor_status.get('file_status', {})
                    except Exception as e:
                        logger.warning(f"获取监控器状态失败: {e}")
                        status['file_status'] = self._get_file_status_directly(actual_files)
                else:
                    # 监控器未启动时，直接获取文件状态
                    status['file_status'] = self._get_file_status_directly(actual_files)
                
                return jsonify({'success': True, 'data': status})
                
            except Exception as e:
                logger.error(f"获取状态时出错: {e}")
                return jsonify({'success': False, 'message': f'获取状态失败: {str(e)}'})
        
        @self.app.route('/api/products', methods=['GET'])
        def get_products():
            """获取产品数据"""
            try:
                # 获取查询参数
                page = int(request.args.get('page', 1))
                limit = int(request.args.get('limit', 50))
                category = request.args.get('category', '')
                
                # 过滤产品
                filtered_products = self.current_products
                if category:
                    filtered_products = [p for p in self.current_products 
                                      if getattr(p, 'category_name', '') == category]
                
                # 分页
                start_idx = (page - 1) * limit
                end_idx = start_idx + limit
                page_products = filtered_products[start_idx:end_idx]
                
                # 转换为字典格式
                products_data = []
                for product in page_products:
                    products_data.append({
                        'category_name': getattr(product, 'category_name', ''),
                        'product_name': getattr(product, 'product_name', ''),
                        'product_price': getattr(product, 'product_price', 0),
                        'image_url': getattr(product, 'image_url', ''),
                        'image_path': getattr(product, 'image_path', ''),
                        'timestamp': getattr(product, 'timestamp', '')
                    })
                
                return jsonify({
                    'success': True,
                    'data': {
                        'products': products_data,
                        'total': len(filtered_products),
                        'page': page,
                        'limit': limit,
                        'total_pages': (len(filtered_products) + limit - 1) // limit
                    }
                })
                
            except Exception as e:
                logger.error(f"获取产品数据时出错: {e}")
                return jsonify({'success': False, 'message': f'获取产品失败: {str(e)}'})
        
        @self.app.route('/api/categories', methods=['GET'])
        def get_categories():
            """获取分类列表"""
            try:
                categories = set()
                for product in self.current_products:
                    category = getattr(product, 'category_name', '')
                    if category:
                        categories.add(category)
                
                category_stats = {}
                for category in categories:
                    count = sum(1 for p in self.current_products 
                              if getattr(p, 'category_name', '') == category)
                    category_stats[category] = count
                
                return jsonify({
                    'success': True,
                    'data': {
                        'categories': list(categories),
                        'category_stats': category_stats,
                        'total_categories': len(categories)
                    }
                })
                
            except Exception as e:
                logger.error(f"获取分类数据时出错: {e}")
                return jsonify({'success': False, 'message': f'获取分类失败: {str(e)}'})
        
        @self.app.route('/api/export_excel', methods=['POST'])
        def export_excel():
            """导出Excel报告"""
            try:
                data = request.get_json() or {}
                include_images = data.get('include_images', True)
                by_category = data.get('by_category', False)
                
                if not self.current_products:
                    return jsonify({'success': False, 'message': '没有可导出的产品数据'})
                
                logger.info("开始导出Excel报告...")
                
                # 生成Excel文件
                excel_path = generate_product_excel(
                    self.current_products,
                    str(EXCEL_OUTPUT_DIR),
                    by_category=by_category
                )
                
                return jsonify({
                    'success': True,
                    'message': 'Excel报告导出成功',
                    'data': {
                        'file_path': excel_path,
                        'product_count': len(self.current_products),
                        'export_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    }
                })
                
            except Exception as e:
                logger.error(f"导出Excel时出错: {e}")
                return jsonify({'success': False, 'message': f'导出失败: {str(e)}'})
        
        @self.app.route('/api/force_process', methods=['POST'])
        def force_process():
            """强制处理数据文件"""
            try:
                if self.processing_status['is_processing']:
                    return jsonify({'success': False, 'message': '正在处理中，请稍候'})
                
                logger.info("开始强制处理数据文件...")
                
                # 异步处理
                threading.Thread(
                    target=self._process_data_files,
                    args=(SOURCE_FILE_1, SOURCE_FILE_2),
                    daemon=True
                ).start()
                
                return jsonify({'success': True, 'message': '开始处理数据文件'})
                
            except Exception as e:
                logger.error(f"强制处理时出错: {e}")
                return jsonify({'success': False, 'message': f'处理失败: {str(e)}'})
        
        @self.app.route('/api/health', methods=['GET'])
        def health_check():
            """健康检查"""
            return jsonify({
                'success': True,
                'message': '服务正常',
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'version': '1.0.0'
            })
    
    def _load_initial_data(self, first_file: str):
        """加载第一个文件的初始数据"""
        try:
            # 更新处理状态
            self.processing_status.update({
                'is_processing': True,
                'current_step': '加载第一个文件的初始数据',
                'progress': 0,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            logger.info(f"开始加载初始数据文件: {first_file}")
            
            # 解析第一个文件的完整数据
            self.data_parser = parse_initial_data(first_file)
            if not self.data_parser:
                raise Exception("初始数据解析失败")
            
            products = self.data_parser.get_products()
            self.current_products = products
            self.initial_data_loaded = True
            
            self.processing_status.update({
                'current_step': f'初始数据加载完成，共 {len(products)} 个产品',
                'progress': 40,
                'total_products': len(products),
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            logger.info(f"初始数据加载完成，获得 {len(products)} 个产品")
            
            # 下载图片和生成Excel
            self._download_images_and_generate_excel(products)
            
        except Exception as e:
            logger.error(f"加载初始数据时出错: {e}")
            self.processing_status.update({
                'is_processing': False,
                'current_step': f'初始数据加载失败: {str(e)}',
                'progress': 0,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
    
    def _process_incremental_data(self, second_file: str):
        """处理第二个文件的增量数据"""
        try:
            # 更新处理状态
            self.processing_status.update({
                'is_processing': True,
                'current_step': '处理第二个文件的增量数据',
                'progress': 0,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            logger.info(f"开始处理增量数据文件: {second_file}")
            
            if not self.data_parser:
                raise Exception("数据解析器未初始化，请先加载初始数据")
            
            # 保存处理前的产品数量
            initial_count = len(self.current_products)
            
            # 增量解析第二个文件
            if not parse_incremental_update(self.data_parser, second_file):
                raise Exception("增量数据解析失败")
            
            products = self.data_parser.get_products()
            self.current_products = products
            new_count = len(products) - initial_count
            
            self.processing_status.update({
                'current_step': f'增量数据处理完成，新增 {new_count} 个产品',
                'progress': 40,
                'total_products': len(products),
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            logger.info(f"增量数据处理完成，新增 {new_count} 个产品，总计 {len(products)} 个产品")
            
            # 只为新产品下载图片和更新Excel
            if new_count > 0:
                new_products = products[-new_count:]  # 获取新增的产品
                self._download_images_and_update_excel(new_products)
            else:
                logger.info("没有新增产品，跳过图片下载和Excel更新")
                self.processing_status.update({
                    'is_processing': False,
                    'current_step': '处理完成，无新增数据',
                    'progress': 100,
                    'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })
            
        except Exception as e:
            logger.error(f"处理增量数据时出错: {e}")
            self.processing_status.update({
                'is_processing': False,
                'current_step': f'增量数据处理失败: {str(e)}',
                'progress': 0,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
    
    def _process_all_documents_on_startup(self, source_files):
        """启动时完整处理两个文档"""
        try:
            logger.info("开始启动时的完整数据处理流程...")
            
            # 更新处理状态
            self.processing_status.update({
                'is_processing': True,
                'current_step': '重新开始：完整处理两个文档',
                'progress': 0,
                'total_products': 0,
                'processed_products': 0,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            # 重新创建数据解析器，确保清空所有历史数据
            logger.info("重新创建数据解析器，清空历史数据...")
            self.data_parser = DataParser()
            
            # 第一步：完整处理第一个文档
            logger.info(f"步骤1：完整处理第一个文档 {source_files[0]}")
            self.processing_status.update({
                'current_step': '步骤1：完整解析第一个文档',
                'progress': 10
            })
            
            success1 = self.data_parser.parse_complete_data(str(source_files[0]))
            if not success1:
                raise Exception("第一个文档解析失败")
                
            first_file_products = len(self.data_parser.products)
            logger.info(f"第一个文档解析成功，获得 {first_file_products} 个产品")
            
            # 第二步：增量处理第二个文档
            logger.info(f"步骤2：增量处理第二个文档 {source_files[1]}")
            self.processing_status.update({
                'current_step': '步骤2：增量解析第二个文档',
                'progress': 30
            })
            
            success2 = self.data_parser.parse_incremental_data(str(source_files[1]))
            if success2:
                total_products = len(self.data_parser.products)
                new_products = total_products - first_file_products
                logger.info(f"第二个文档增量处理成功，新增 {new_products} 个产品，总计 {total_products} 个产品")
            else:
                logger.warning("第二个文档增量处理失败，继续使用第一个文档的数据")
                
            # 更新当前产品列表
            self.current_products = self.data_parser.products.copy()
            total_products = len(self.current_products)
            
            # 第三步：下载图片
            logger.info("步骤3：开始下载产品图片")
            self.processing_status.update({
                'current_step': f'步骤3：下载 {total_products} 个产品的图片',
                'progress': 50,
                'total_products': total_products
            })
            
            # 异步下载图片
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                image_paths = loop.run_until_complete(
                    download_product_images(self.current_products, str(IMAGE_OUTPUT_DIR))
                )
                
                # 更新产品的图片路径
                for product in self.current_products:
                    product_name = getattr(product, 'product_name', '')
                    if product_name in image_paths:
                        product.image_path = image_paths[product_name]
                
                downloaded_count = len([p for p in self.current_products if hasattr(p, 'image_path') and p.image_path])
                logger.info(f"图片下载完成，成功下载 {downloaded_count} 张图片")
                
            except Exception as e:
                logger.error(f"图片下载过程中出错: {e}")
                downloaded_count = 0
            finally:
                loop.close()
            
            # 第四步：生成Excel报告
            logger.info("步骤4：生成Excel报告")
            self.processing_status.update({
                'current_step': '步骤4：生成Excel报告',
                'progress': 80,
                'processed_products': total_products,
                'downloaded_images': downloaded_count
            })
            
            # 生成Excel
            excel_path = generate_product_excel(
                products=self.current_products,
                output_dir=str(EXCEL_OUTPUT_DIR),
                by_category=False  # 统一表格
            )
            
            logger.info(f"Excel报告生成成功: {excel_path}")
            
            # 标记初始数据加载完成
            self.initial_data_loaded = True
            
            # 更新文件哈希值
            for file_path in source_files:
                if file_path.exists():
                    self.file_hashes[str(file_path)] = self._calculate_file_hash(file_path)
            
            # 处理完成
            self.processing_status.update({
                'is_processing': False,
                'current_step': f'完整处理完成: {Path(excel_path).name} (共{total_products}个产品)',
                'progress': 100,
                'processed_products': total_products,
                'downloaded_images': downloaded_count,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            logger.info(f"启动时完整数据处理完成！共处理 {total_products} 个产品")
            
        except Exception as e:
            logger.error(f"启动时处理所有文档时出错: {e}")
            self.processing_status.update({
                'is_processing': False,
                'current_step': f'完整处理失败: {str(e)}',
                'progress': 0,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
    
    def _download_images_and_generate_excel(self, products):
        """下载图片并生成Excel（用于初始数据）"""
        try:
            # 下载图片
            if products:
                self.processing_status.update({
                    'current_step': '开始下载图片',
                    'progress': 50,
                    'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })
                
                # 异步下载图片
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                try:
                    image_paths = loop.run_until_complete(
                        download_product_images(products, str(IMAGE_OUTPUT_DIR))
                    )
                    
                    # 更新产品的图片路径
                    for product in products:
                        product_name = getattr(product, 'product_name', '')
                        if product_name in image_paths:
                            product.image_path = image_paths[product_name]
                    
                    self.processing_status.update({
                        'current_step': '图片下载完成',
                        'progress': 80,
                        'downloaded_images': len(image_paths),
                        'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    
                    logger.info(f"图片下载完成，成功下载 {len(image_paths)} 张图片")
                    
                finally:
                    loop.close()
            
            # 自动生成Excel报告
            self.processing_status.update({
                'current_step': '生成Excel报告',
                'progress': 90,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            excel_path = generate_product_excel(
                products,
                str(EXCEL_OUTPUT_DIR),
                by_category=False  # 统一表格
            )
            
            logger.info(f"Excel报告自动生成完成: {excel_path}")
            
            # 处理完成
            self.processing_status.update({
                'is_processing': False,
                'current_step': f'初始数据处理完成: {Path(excel_path).name}',
                'progress': 100,
                'processed_products': len(products),
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
        except Exception as e:
            logger.error(f"下载图片和生成Excel时出错: {e}")
            self.processing_status.update({
                'is_processing': False,
                'current_step': f'处理失败: {str(e)}',
                'progress': 0,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
    
    def _download_images_and_update_excel(self, new_products):
        """下载新产品图片并更新Excel（用于增量数据）"""
        try:
            # 下载新产品的图片
            if new_products:
                self.processing_status.update({
                    'current_step': f'为 {len(new_products)} 个新产品下载图片',
                    'progress': 50,
                    'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })
                
                # 异步下载图片
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                try:
                    image_paths = loop.run_until_complete(
                        download_product_images(new_products, str(IMAGE_OUTPUT_DIR))
                    )
                    
                    # 更新产品的图片路径
                    for product in new_products:
                        product_name = getattr(product, 'product_name', '')
                        if product_name in image_paths:
                            product.image_path = image_paths[product_name]
                    
                    self.processing_status.update({
                        'current_step': '新产品图片下载完成',
                        'progress': 80,
                        'downloaded_images': len(image_paths),
                        'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    
                    logger.info(f"新产品图片下载完成，成功下载 {len(image_paths)} 张图片")
                    
                finally:
                    loop.close()
            
            # 更新Excel报告（增量追加）
            self.processing_status.update({
                'current_step': '更新Excel报告',
                'progress': 90,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            # 查找现有的Excel文件并追加数据
            existing_files = list(EXCEL_OUTPUT_DIR.glob("美团外卖数据报告_*.xlsx"))
            if existing_files:
                existing_excel = max(existing_files, key=lambda f: f.stat().st_mtime)
                try:
                    generator = ExcelGenerator(str(EXCEL_OUTPUT_DIR))
                    excel_path = generator.append_products_to_existing_excel(
                        new_products, str(existing_excel)
                    )
                    logger.info(f"Excel增量更新完成: {excel_path}")
                except Exception as append_error:
                    logger.warning(f"增量更新失败，生成新文件: {append_error}")
                    excel_path = generate_product_excel(
                        self.current_products,  # 使用所有产品生成新文件
                        str(EXCEL_OUTPUT_DIR),
                        by_category=False
                    )
            else:
                # 没有现有文件，生成新的
                excel_path = generate_product_excel(
                    self.current_products,
                    str(EXCEL_OUTPUT_DIR),
                    by_category=False
                )
            
            # 处理完成
            self.processing_status.update({
                'is_processing': False,
                'current_step': f'增量更新完成: {Path(excel_path).name}',
                'progress': 100,
                'processed_products': len(new_products),
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
        except Exception as e:
            logger.error(f"下载图片和更新Excel时出错: {e}")
            self.processing_status.update({
                'is_processing': False,
                'current_step': f'增量更新失败: {str(e)}',
                'progress': 0,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
    
    def _get_actual_file_paths(self):
        """获取实际使用的文件路径"""
        files = []
        
        # 检查用户指定的路径
        if SOURCE_FILE_1.exists():
            files.append(SOURCE_FILE_1)
        else:
            files.append(BACKUP_SOURCE_FILE_1)
            
        if SOURCE_FILE_2.exists():
            files.append(SOURCE_FILE_2)
        else:
            files.append(BACKUP_SOURCE_FILE_2)
            
        return files
    
    def _get_file_status_directly(self, files):
        """直接获取文件状态信息"""
        import os
        file_status = {}
        
        for file_path in files:
            file_path_str = str(file_path)
            if file_path.exists():
                try:
                    stat = file_path.stat()
                    file_status[file_path_str] = {
                        'exists': True,
                        'size': stat.st_size,
                        'modified': datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
                    }
                except Exception as e:
                    logger.warning(f"获取文件状态失败 {file_path}: {e}")
                    file_status[file_path_str] = {
                        'exists': True,
                        'size': 0,
                        'modified': '未知'
                    }
            else:
                file_status[file_path_str] = {
                    'exists': False,
                    'size': 0,
                    'modified': '未知'
                }
        
        return file_status
    
    def _calculate_file_hash(self, file_path: Path) -> str:
        """计算文件的MD5哈希值"""
        if not file_path.exists():
            return ""
        
        try:
            with open(file_path, 'rb') as f:
                file_hash = hashlib.md5()
                for chunk in iter(lambda: f.read(4096), b""):
                    file_hash.update(chunk)
                return file_hash.hexdigest()
        except Exception as e:
            logger.error(f"计算文件哈希失败 {file_path}: {e}")
            return ""
    
    def _has_file_changed(self, file_path: Path) -> bool:
        """检查文件是否真的发生了变化"""
        current_hash = self._calculate_file_hash(file_path)
        file_path_str = str(file_path)
        
        if file_path_str not in self.file_hashes:
            # 第一次检查该文件
            self.file_hashes[file_path_str] = current_hash
            return True
        
        if self.file_hashes[file_path_str] != current_hash:
            # 文件内容发生变化
            self.file_hashes[file_path_str] = current_hash
            return True
        
        # 文件内容未变化
        return False
    
    def _file_change_callback(self, file_path: str):
        """文件变化回调函数"""
        logger.info(f"检测到文件变化信号: {file_path}")
        
        # 等待文件写入完成
        import time
        time.sleep(2)
        
        # 检查文件是否真的发生了内容变化
        if not self._has_file_changed(Path(file_path)):
            logger.info(f"文件内容未发生实际变化，跳过处理: {file_path}")
            return
        
        logger.info(f"确认文件内容发生变化，开始处理: {file_path}")
        
        # 获取实际使用的文件路径
        actual_files = self._get_actual_file_paths()
        
        # 判断是哪个文件发生了变化
        if str(actual_files[1]) == file_path:  # 第二个文件变化
            if not self.initial_data_loaded:
                logger.warning("初始数据尚未加载完成，跳过增量处理")
                return
            
            logger.info("第二个文件发生变化，进行增量处理...")
            threading.Thread(
                target=self._process_incremental_data,
                args=(actual_files[1],),
                daemon=True
            ).start()
        elif str(actual_files[0]) == file_path:  # 第一个文件变化
            logger.info("第一个文件发生变化，重新加载初始数据...")
            threading.Thread(
                target=self._load_initial_data,
                args=(actual_files[0],),
                daemon=True
            ).start()
        else:
            logger.warning(f"未知文件变化: {file_path}")
    
    def _process_data_files(self, category_file: str, product_file: str):
        """处理数据文件"""
        try:
            # 更新处理状态
            self.processing_status.update({
                'is_processing': True,
                'current_step': '开始解析数据',
                'progress': 0,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            logger.info("开始解析数据文件...")
            
            # 解析数据
            parser = parse_data_files(category_file, product_file)
            if not parser:
                raise Exception("数据解析失败")
            
            products = parser.get_products()
            self.current_products = products
            
            self.processing_status.update({
                'current_step': '数据解析完成',
                'progress': 30,
                'total_products': len(products),
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            logger.info(f"解析完成，获得 {len(products)} 个产品")
            
            # 下载图片
            if products:
                self.processing_status.update({
                    'current_step': '开始下载图片',
                    'progress': 40,
                    'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })
                
                # 异步下载图片
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                try:
                    image_paths = loop.run_until_complete(
                        download_product_images(products, str(IMAGE_OUTPUT_DIR))
                    )
                    
                    # 更新产品的图片路径
                    for product in products:
                        product_name = getattr(product, 'product_name', '')
                        if product_name in image_paths:
                            product.image_path = image_paths[product_name]
                    
                    self.processing_status.update({
                        'current_step': '图片下载完成',
                        'progress': 80,
                        'downloaded_images': len(image_paths),
                        'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                    
                    logger.info(f"图片下载完成，成功下载 {len(image_paths)} 张图片")
                    
                finally:
                    loop.close()
            
            # 智能Excel更新机制
            try:
                self.processing_status.update({
                    'current_step': '更新Excel报告',
                    'progress': 90,
                    'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })
                
                # 查找现有的Excel文件
                existing_excel = None
                excel_pattern = EXCEL_OUTPUT_DIR / "美团外卖数据报告_*.xlsx"
                existing_files = list(EXCEL_OUTPUT_DIR.glob("美团外卖数据报告_*.xlsx"))
                
                if existing_files:
                    # 使用最新的Excel文件
                    existing_excel = max(existing_files, key=lambda f: f.stat().st_mtime)
                    logger.info(f"找到现有Excel文件，将进行增量更新: {existing_excel.name}")
                    
                    # 检查是否有新产品需要追加
                    if len(products) > 0:
                        try:
                            generator = ExcelGenerator(str(EXCEL_OUTPUT_DIR))
                            excel_path = generator.append_products_to_existing_excel(
                                products, str(existing_excel)
                            )
                            
                            self.processing_status.update({
                                'current_step': f'Excel增量更新完成: {Path(excel_path).name}',
                                'progress': 95,
                                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            })
                            
                        except Exception as append_error:
                            logger.warning(f"增量更新失败，将生成新文件: {append_error}")
                            # 回退到生成新文件
                            excel_path = generate_product_excel(
                                products,
                                str(EXCEL_OUTPUT_DIR),
                                by_category=False  # 修改为统一表格
                            )
                            
                            self.processing_status.update({
                                'current_step': f'Excel新文件已生成: {Path(excel_path).name}',
                                'progress': 95,
                                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            })
                    else:
                        logger.info("没有新产品数据，跳过Excel更新")
                        self.processing_status.update({
                            'current_step': '无新数据，Excel保持不变',
                            'progress': 95,
                            'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        })
                else:
                    # 没有现有文件，生成新的
                    logger.info("未找到现有Excel文件，生成新文件")
                    excel_path = generate_product_excel(
                        products,
                        str(EXCEL_OUTPUT_DIR),
                        by_category=False  # 修改为统一表格
                    )
                    
                    logger.info(f"Excel报告自动生成完成: {excel_path}")
                    
                    self.processing_status.update({
                        'current_step': f'Excel报告已生成: {Path(excel_path).name}',
                        'progress': 95,
                        'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    })
                
            except Exception as excel_error:
                logger.error(f"Excel处理失败: {excel_error}")
                self.processing_status.update({
                    'current_step': f'Excel处理失败: {str(excel_error)}',
                    'progress': 90,
                    'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                })
            
            # 处理完成
            self.processing_status.update({
                'is_processing': False,
                'current_step': '处理完成',
                'progress': 100,
                'processed_products': len(products),
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
            
            logger.info("数据处理完成")
            
        except Exception as e:
            logger.error(f"处理数据文件时出错: {e}")
            self.processing_status.update({
                'is_processing': False,
                'current_step': f'处理失败: {str(e)}',
                'progress': 0,
                'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            })
    
    def run(self, host: str = API_SERVER_HOST, port: int = API_SERVER_PORT, debug: bool = False):
        """运行API服务器"""
        try:
            logger.info(f"启动API服务器: http://{host}:{port}")
            self.app.run(host=host, port=port, debug=debug, threaded=True)
        except Exception as e:
            logger.error(f"API服务器启动失败: {e}")
            raise

def create_api_server() -> APIServer:
    """创建API服务器实例"""
    return APIServer()

if __name__ == "__main__":
    # 启动API服务器
    server = create_api_server()
    server.run(debug=False)