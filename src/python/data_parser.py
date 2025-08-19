# -*- coding: utf-8 -*-
"""
美团外卖数据解析模块
负责解析JSON数据并提取产品信息
"""

import json
import logging
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ProductInfo:
    """产品信息数据模型"""
    category_name: str = ""     # 分类名称
    product_name: str = ""      # 产品名称
    product_price: float = 0.0  # 产品价格
    image_url: str = ""         # 图片URL
    image_path: str = ""        # 本地图片路径
    timestamp: str = ""         # 数据提取时间
    tag: str = ""               # 标签
    
    def to_dict(self) -> Dict:
        """转换为字典格式"""
        return asdict(self)

class DataParser:
    """数据解析器类"""
    
    def __init__(self):
        self.products: List[ProductInfo] = []
        self.categories: Dict[str, str] = {}  # tag -> category_name
    
    def parse_category_data(self, file_path: str) -> bool:
        """
        解析第一个文件的分类信息
        提取 data.food_spu_tags[].name 和 tag
        """
        try:
            logger.info(f"开始解析分类数据文件: {file_path}")
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                
            # 尝试解析JSON
            data = json.loads(content)
            
            # 提取分类信息
            if 'data' in data and 'food_spu_tags' in data['data']:
                food_spu_tags = data['data']['food_spu_tags']
                
                for category in food_spu_tags:
                    if 'name' in category and 'tag' in category:
                        category_name = category['name']
                        tag = category['tag']
                        self.categories[tag] = category_name
                        
                        logger.debug(f"提取分类: {category_name} (tag: {tag})")
                
                logger.info(f"成功解析 {len(self.categories)} 个分类")
                return True
            else:
                logger.error("数据格式不正确: 缺少 data.food_spu_tags")
                return False
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析错误: {e}")
            return False
        except FileNotFoundError:
            logger.error(f"文件不存在: {file_path}")
            return False
        except Exception as e:
            logger.error(f"解析分类数据时出错: {e}")
            return False
    
    def parse_complete_data(self, file_path: str) -> bool:
        """
        完整解析文件数据（分类信息+产品信息）
        用于处理第一个文件的完整数据
        """
        try:
            logger.info(f"开始完整解析数据文件: {file_path}")
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                
            # 尝试解析JSON
            data = json.loads(content)
            
            # 先提取分类信息
            if 'data' in data and 'food_spu_tags' in data['data']:
                food_spu_tags = data['data']['food_spu_tags']
                
                # 第一轮：提取分类映射
                for category in food_spu_tags:
                    if 'name' in category and 'tag' in category:
                        category_name = category['name']
                        tag = category['tag']
                        self.categories[tag] = category_name
                        logger.debug(f"提取分类: {category_name} (tag: {tag})")
                
                logger.info(f"成功解析 {len(self.categories)} 个分类")
                
                # 第二轮：提取产品信息
                for category_group in food_spu_tags:
                    tag = category_group.get('tag', '')
                    category_name = self.categories.get(tag, '未知分类')
                    
                    # 解析动态产品列表
                    if 'dynamic_spus' in category_group:
                        dynamic_spus = category_group['dynamic_spus']
                        
                        for product in dynamic_spus:
                            product_info = ProductInfo(
                                category_name=category_name,
                                product_name=product.get('name', ''),
                                product_price=float(product.get('min_price', 0)),
                                image_url=product.get('picture', ''),
                                tag=tag,
                                timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            )
                            
                            self.products.append(product_info)
                            logger.debug(f"提取产品: {product_info.product_name}")
                
                logger.info(f"成功解析 {len(self.products)} 个产品")
                return True
            else:
                logger.error("数据格式不正确: 缺少 data.food_spu_tags")
                return False
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析错误: {e}")
            return False
        except FileNotFoundError:
            logger.error(f"文件不存在: {file_path}")
            return False
        except Exception as e:
            logger.error(f"完整解析数据时出错: {e}")
            return False
    
    def parse_product_data(self, file_path: str) -> bool:
        """
        解析第二个文件的产品信息
        提取 data.food_spu_tags[].dynamic_spus[]
        字段: name, picture, min_price, tag
        """
        try:
            logger.info(f"开始解析产品数据文件: {file_path}")
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                
            # 尝试解析JSON
            data = json.loads(content)
            
            # 提取产品信息
            if 'data' in data and 'food_spu_tags' in data['data']:
                food_spu_tags = data['data']['food_spu_tags']
                
                for category_group in food_spu_tags:
                    tag = category_group.get('tag', '')
                    category_name = self.categories.get(tag, '未知分类')
                    
                    # 解析动态产品列表
                    if 'dynamic_spus' in category_group:
                        dynamic_spus = category_group['dynamic_spus']
                        
                        for product in dynamic_spus:
                            product_info = ProductInfo(
                                category_name=category_name,
                                product_name=product.get('name', ''),
                                product_price=float(product.get('min_price', 0)),
                                image_url=product.get('picture', ''),
                                tag=tag,
                                timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                            )
                            
                            self.products.append(product_info)
                            logger.debug(f"提取产品: {product_info.product_name}")
                
                logger.info(f"成功解析 {len(self.products)} 个产品")
                return True
            else:
                logger.error("数据格式不正确: 缺少 data.food_spu_tags")
                return False
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析错误: {e}")
            return False
        except FileNotFoundError:
            logger.error(f"文件不存在: {file_path}")
            return False
        except Exception as e:
            logger.error(f"解析产品数据时出错: {e}")
            return False
    
    def get_products(self) -> List[ProductInfo]:
        """获取解析的产品列表"""
        return self.products
    
    def get_categories(self) -> Dict[str, str]:
        """获取分类映射"""
        return self.categories
    
    def clear_data(self):
        """清空已解析的数据"""
        self.products.clear()
        self.categories.clear()
        logger.info("已清空解析数据")
    
    def parse_incremental_data(self, file_path: str) -> bool:
        """
        增量解析产品数据（仅追加新产品）
        用于处理第二个文件的更新数据
        """
        try:
            logger.info(f"开始增量解析数据文件: {file_path}")
            
            # 保存当前产品列表用于对比
            existing_products = {p.product_name for p in self.products}
            initial_count = len(self.products)
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                
            # 尝试解析JSON
            data = json.loads(content)
            
            # 提取产品信息
            if 'data' in data and 'food_spu_tags' in data['data']:
                food_spu_tags = data['data']['food_spu_tags']
                
                for category_group in food_spu_tags:
                    tag = category_group.get('tag', '')
                    category_name = self.categories.get(tag, '未知分类')
                    
                    # 解析动态产品列表
                    if 'dynamic_spus' in category_group:
                        dynamic_spus = category_group['dynamic_spus']
                        
                        for product in dynamic_spus:
                            product_name = product.get('name', '')
                            
                            # 只添加新产品（避免重复）
                            if product_name and product_name not in existing_products:
                                product_info = ProductInfo(
                                    category_name=category_name,
                                    product_name=product_name,
                                    product_price=float(product.get('min_price', 0)),
                                    image_url=product.get('picture', ''),
                                    tag=tag,
                                    timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                )
                                
                                self.products.append(product_info)
                                existing_products.add(product_name)  # 更新已存在列表
                                logger.debug(f"新增产品: {product_info.product_name}")
                
                new_count = len(self.products) - initial_count
                logger.info(f"增量解析完成，新增 {new_count} 个产品，总计 {len(self.products)} 个产品")
                return True
            else:
                logger.error("数据格式不正确: 缺少 data.food_spu_tags")
                return False
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析错误: {e}")
            return False
        except FileNotFoundError:
            logger.error(f"文件不存在: {file_path}")
            return False
        except Exception as e:
            logger.error(f"增量解析数据时出错: {e}")
            return False
    
    def get_statistics(self) -> Dict[str, int]:
        """获取数据统计信息"""
        category_count = {}
        for product in self.products:
            category = product.category_name
            category_count[category] = category_count.get(category, 0) + 1
        
        return {
            'total_products': len(self.products),
            'total_categories': len(self.categories),
            'category_distribution': category_count
        }

def parse_data_files(category_file: str, product_file: str) -> Optional[DataParser]:
    """
    解析数据文件的便捷函数
    
    Args:
        category_file: 分类数据文件路径（第一个文件，完整解析）
        product_file: 产品数据文件路径（第二个文件，增量解析）
    
    Returns:
        DataParser实例，解析失败返回None
    """
    parser = DataParser()
    
    # 完整解析第一个文件（分类信息+产品数据）
    if not parser.parse_complete_data(category_file):
        logger.error("第一个文件完整解析失败")
        return None
    
    # 增量解析第二个文件（仅新增产品）
    if not parser.parse_incremental_data(product_file):
        logger.error("第二个文件增量解析失败")
        return None
    
    logger.info("数据解析完成")
    return parser

def parse_initial_data(first_file: str) -> Optional[DataParser]:
    """
    仅解析第一个文件的完整数据
    用于初始化数据加载
    
    Args:
        first_file: 第一个数据文件路径
    
    Returns:
        DataParser实例，解析失败返回None
    """
    parser = DataParser()
    
    if not parser.parse_complete_data(first_file):
        logger.error("初始数据解析失败")
        return None
    
    logger.info("初始数据解析完成")
    return parser

def parse_incremental_update(parser: DataParser, second_file: str) -> bool:
    """
    增量解析第二个文件的更新数据
    
    Args:
        parser: 现有的DataParser实例
        second_file: 第二个数据文件路径
    
    Returns:
        解析成功返回True，失败返回False
    """
    if not parser.parse_incremental_data(second_file):
        logger.error("增量数据解析失败")
        return False
    
    logger.info("增量数据解析完成")
    return True

if __name__ == "__main__":
    # 测试代码
    from pathlib import Path
    
    # 测试文件路径
    test_category_file = r"D:\ailun\xiaochengxumeituan.txt"
    test_product_file = r"D:\ailun\xiaochengxumeituan01.txt"
    
    parser = parse_data_files(test_category_file, test_product_file)
    
    if parser:
        stats = parser.get_statistics()
        print(f"解析统计: {stats}")
    else:
        print("数据解析失败")