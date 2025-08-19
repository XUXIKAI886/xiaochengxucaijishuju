# -*- coding: utf-8 -*-
"""
美团外卖Excel报告生成模块
负责生成包含产品信息的Excel报告
"""

import os
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ExcelGenerator:
    """Excel报告生成器"""
    
    def __init__(self, output_directory: str):
        """
        初始化Excel生成器
        
        Args:
            output_directory: Excel文件输出目录
        """
        self.output_directory = Path(output_directory)
        self.output_directory.mkdir(parents=True, exist_ok=True)
        
        # Excel样式配置
        self.header_font = Font(name='微软雅黑', size=12, bold=True, color='FFFFFF')
        self.data_font = Font(name='微软雅黑', size=10)
        self.header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
        self.border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        self.center_alignment = Alignment(horizontal='center', vertical='center')
        
        # 列配置
        self.columns = [
            {'name': '分类名称', 'width': 15},
            {'name': '产品名称', 'width': 30},
            {'name': '产品价格', 'width': 12},
            {'name': '图片URL', 'width': 50},
            {'name': '本地图片路径', 'width': 40},
            {'name': '提取时间', 'width': 20}
        ]
    
    def _setup_worksheet_style(self, worksheet: Worksheet):
        """
        设置工作表样式
        
        Args:
            worksheet: openpyxl工作表对象
        """
        # 设置列标题
        for col_idx, column_config in enumerate(self.columns, 1):
            cell = worksheet.cell(row=1, column=col_idx)
            cell.value = column_config['name']
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = self.center_alignment
            cell.border = self.border
            
            # 设置列宽
            column_letter = get_column_letter(col_idx)
            worksheet.column_dimensions[column_letter].width = column_config['width']
        
        # 冻结首行
        worksheet.freeze_panes = 'A2'
    
    def _add_product_row(self, worksheet: Worksheet, row: int, product):
        """
        添加产品数据行
        
        Args:
            worksheet: openpyxl工作表对象
            row: 行号
            product: 产品信息对象
        """
        # 产品数据
        data = [
            getattr(product, 'category_name', ''),
            getattr(product, 'product_name', ''),
            getattr(product, 'product_price', 0),
            getattr(product, 'image_url', ''),
            getattr(product, 'image_path', ''),
            getattr(product, 'timestamp', '')
        ]
        
        # 填充数据
        for col_idx, value in enumerate(data, 1):
            cell = worksheet.cell(row=row, column=col_idx)
            cell.value = value
            cell.font = self.data_font
            cell.border = self.border
            
            # 特殊格式处理
            if col_idx == 3 and isinstance(value, (int, float)):  # 价格列
                cell.number_format = '0.00'
                cell.alignment = Alignment(horizontal='right', vertical='center')
            elif col_idx in [4, 5]:  # URL和路径列
                cell.alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
            else:
                cell.alignment = Alignment(horizontal='center', vertical='center')
    
    def _add_summary_sheet(self, workbook: Workbook, products: List, stats: Dict):
        """
        添加统计摘要工作表
        
        Args:
            workbook: openpyxl工作簿对象
            products: 产品列表
            stats: 统计信息
        """
        summary_sheet = workbook.create_sheet("数据统计", 0)
        
        # 标题
        summary_sheet['A1'] = '美团外卖数据统计摘要'
        summary_sheet['A1'].font = Font(name='微软雅黑', size=16, bold=True)
        summary_sheet['A1'].alignment = self.center_alignment
        summary_sheet.merge_cells('A1:D1')
        
        # 基础统计
        row = 3
        basic_stats = [
            ('生成时间', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
            ('产品总数', len(products)),
            ('分类总数', len(set(getattr(p, 'category_name', '') for p in products))),
            ('平均价格', f"{sum(getattr(p, 'product_price', 0) for p in products) / len(products):.2f}" if products else "0.00")
        ]
        
        for label, value in basic_stats:
            summary_sheet[f'A{row}'] = label
            summary_sheet[f'B{row}'] = value
            summary_sheet[f'A{row}'].font = Font(name='微软雅黑', size=11, bold=True)
            summary_sheet[f'B{row}'].font = Font(name='微软雅黑', size=11)
            row += 1
        
        # 分类统计
        row += 1
        summary_sheet[f'A{row}'] = '分类详情'
        summary_sheet[f'A{row}'].font = Font(name='微软雅黑', size=12, bold=True)
        row += 1
        
        # 分类分布
        category_count = {}
        category_total_price = {}
        
        for product in products:
            category = getattr(product, 'category_name', '未知分类')
            price = getattr(product, 'product_price', 0)
            
            category_count[category] = category_count.get(category, 0) + 1
            category_total_price[category] = category_total_price.get(category, 0) + price
        
        # 表头
        headers = ['分类名称', '产品数量', '总价值', '平均价格']
        for col_idx, header in enumerate(headers, 1):
            cell = summary_sheet.cell(row=row, column=col_idx)
            cell.value = header
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.alignment = self.center_alignment
            cell.border = self.border
        
        row += 1
        
        # 分类数据
        for category in sorted(category_count.keys()):
            count = category_count[category]
            total_price = category_total_price[category]
            avg_price = total_price / count if count > 0 else 0
            
            data = [category, count, f"{total_price:.2f}", f"{avg_price:.2f}"]
            
            for col_idx, value in enumerate(data, 1):
                cell = summary_sheet.cell(row=row, column=col_idx)
                cell.value = value
                cell.font = self.data_font
                cell.border = self.border
                cell.alignment = self.center_alignment
            
            row += 1
        
        # 调整列宽
        for col_idx, col in enumerate(summary_sheet.columns, 1):
            max_length = 0
            column_letter = get_column_letter(col_idx)
            
            for cell in col:
                try:
                    if hasattr(cell, 'value') and cell.value is not None:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                except:
                    pass
            
            adjusted_width = min(max_length + 2, 50)
            summary_sheet.column_dimensions[column_letter].width = adjusted_width
    
    def generate_excel_report(self, 
                            products: List,
                            filename: Optional[str] = None,
                            include_summary: bool = True) -> str:
        """
        生成Excel报告
        
        Args:
            products: 产品信息列表
            filename: 输出文件名（可选）
            include_summary: 是否包含统计摘要表
            
        Returns:
            生成的Excel文件路径
        """
        try:
            if not products:
                logger.warning("没有产品数据，将生成空报告")
            
            # 生成文件名
            if not filename:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"美团外卖数据报告_{timestamp}.xlsx"
            
            # 确保文件名以.xlsx结尾
            if not filename.endswith('.xlsx'):
                filename += '.xlsx'
            
            file_path = self.output_directory / filename
            
            logger.info(f"开始生成Excel报告: {file_path}")
            
            # 创建工作簿
            workbook = Workbook()
            
            # 主数据工作表
            main_sheet = workbook.active
            main_sheet.title = "产品数据"
            
            # 设置样式
            self._setup_worksheet_style(main_sheet)
            
            # 添加产品数据
            for row_idx, product in enumerate(products, 2):  # 从第2行开始
                self._add_product_row(main_sheet, row_idx, product)
            
            # 添加统计摘要表
            if include_summary:
                stats = {
                    'total_products': len(products),
                    'categories': len(set(getattr(p, 'category_name', '') for p in products))
                }
                self._add_summary_sheet(workbook, products, stats)
            
            # 保存文件
            workbook.save(file_path)
            
            logger.info(f"Excel报告生成成功: {file_path}")
            logger.info(f"包含 {len(products)} 个产品数据")
            
            return str(file_path)
            
        except Exception as e:
            logger.error(f"生成Excel报告时出错: {e}")
            raise
    
    def generate_category_report(self, products: List, filename: Optional[str] = None) -> str:
        """
        生成按分类分组的Excel报告
        
        Args:
            products: 产品信息列表
            filename: 输出文件名（可选）
            
        Returns:
            生成的Excel文件路径
        """
        try:
            # 按分类分组
            categories = {}
            for product in products:
                category = getattr(product, 'category_name', '未知分类')
                if category not in categories:
                    categories[category] = []
                categories[category].append(product)
            
            # 生成文件名
            if not filename:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"美团外卖分类报告_{timestamp}.xlsx"
            
            if not filename.endswith('.xlsx'):
                filename += '.xlsx'
            
            file_path = self.output_directory / filename
            
            logger.info(f"开始生成分类Excel报告: {file_path}")
            
            # 创建工作簿
            workbook = Workbook()
            workbook.remove(workbook.active)  # 删除默认工作表
            
            # 为每个分类创建工作表
            for category_name, category_products in categories.items():
                # 创建工作表（限制工作表名长度）
                sheet_name = category_name[:30] if len(category_name) > 30 else category_name
                worksheet = workbook.create_sheet(sheet_name)
                
                # 设置样式
                self._setup_worksheet_style(worksheet)
                
                # 添加产品数据
                for row_idx, product in enumerate(category_products, 2):
                    self._add_product_row(worksheet, row_idx, product)
            
            # 保存文件
            workbook.save(file_path)
            
            logger.info(f"分类Excel报告生成成功: {file_path}")
            logger.info(f"包含 {len(categories)} 个分类，{len(products)} 个产品")
            
            return str(file_path)
            
        except Exception as e:
            logger.error(f"生成分类Excel报告时出错: {e}")
            raise
    
    def append_products_to_existing_excel(self, 
                                        new_products: List,
                                        excel_file_path: str) -> str:
        """
        向现有Excel文件追加新产品数据
        
        Args:
            new_products: 新产品信息列表
            excel_file_path: 现有Excel文件路径
            
        Returns:
            更新后的Excel文件路径
        """
        try:
            if not new_products:
                logger.info("没有新产品数据需要追加")
                return excel_file_path
            
            excel_path = Path(excel_file_path)
            if not excel_path.exists():
                logger.warning(f"Excel文件不存在，将创建新文件: {excel_path}")
                return self.generate_excel_report(new_products, excel_path.name)
            
            logger.info(f"开始向Excel文件追加 {len(new_products)} 个新产品")
            
            # 加载现有工作簿
            workbook = load_workbook(excel_path)
            
            # 获取主数据工作表
            main_sheet = workbook['产品数据'] if '产品数据' in workbook.sheetnames else workbook.active
            
            # 读取现有数据，构建产品名称集合用于去重
            existing_products = set()
            if main_sheet.max_row > 1:  # 如果有数据行（除标题外）
                for row in range(2, main_sheet.max_row + 1):
                    product_name = main_sheet.cell(row=row, column=2).value  # 产品名称在第2列
                    if product_name:
                        existing_products.add(product_name)
            
            # 过滤出真正的新产品
            truly_new_products = []
            for product in new_products:
                product_name = getattr(product, 'product_name', '')
                if product_name and product_name not in existing_products:
                    truly_new_products.append(product)
            
            if not truly_new_products:
                logger.info("所有产品数据已存在，无需追加")
                return excel_file_path
            
            logger.info(f"过滤后需要追加 {len(truly_new_products)} 个新产品")
            
            # 从最后一行开始追加新数据
            start_row = main_sheet.max_row + 1
            
            for idx, product in enumerate(truly_new_products):
                row_num = start_row + idx
                self._add_product_row(main_sheet, row_num, product)
            
            # 更新统计摘要表（如果存在）
            if '数据统计' in workbook.sheetnames:
                # 重新计算所有产品的统计信息
                all_current_products = []
                for row in range(2, main_sheet.max_row + 1):
                    # 从工作表重构产品对象用于统计
                    class ExcelProduct:
                        def __init__(self, category_name, product_name, product_price):
                            self.category_name = category_name
                            self.product_name = product_name
                            self.product_price = product_price
                    
                    category = main_sheet.cell(row=row, column=1).value or ''
                    product_name = main_sheet.cell(row=row, column=2).value or ''
                    price = main_sheet.cell(row=row, column=3).value or 0
                    
                    if product_name:
                        all_current_products.append(ExcelProduct(category, product_name, price))
                
                # 删除旧的统计表
                workbook.remove(workbook['数据统计'])
                
                # 重新生成统计表
                stats = {
                    'total_products': len(all_current_products),
                    'categories': len(set(getattr(p, 'category_name', '') for p in all_current_products))
                }
                self._add_summary_sheet(workbook, all_current_products, stats)
            
            # 保存文件
            workbook.save(excel_path)
            
            logger.info(f"成功追加数据到Excel文件: {excel_path}")
            logger.info(f"新增 {len(truly_new_products)} 个产品数据")
            
            return str(excel_path)
            
        except Exception as e:
            logger.error(f"追加数据到Excel时出错: {e}")
            raise
    
    def get_output_directory(self) -> str:
        """获取输出目录路径"""
        return str(self.output_directory)

def generate_product_excel(products: List, 
                         output_dir: str,
                         filename: Optional[str] = None,
                         by_category: bool = False) -> str:
    """
    生成产品Excel报告的便捷函数
    
    Args:
        products: 产品信息列表
        output_dir: 输出目录
        filename: 文件名（可选）
        by_category: 是否按分类分组
        
    Returns:
        生成的Excel文件路径
    """
    generator = ExcelGenerator(output_dir)
    
    if by_category:
        return generator.generate_category_report(products, filename)
    else:
        return generator.generate_excel_report(products, filename)

def append_to_existing_excel(products: List,
                           excel_file_path: str) -> str:
    """
    向现有Excel文件追加产品数据的便捷函数
    
    Args:
        products: 新产品信息列表
        excel_file_path: 现有Excel文件路径
        
    Returns:
        更新后的Excel文件路径
    """
    excel_path = Path(excel_file_path)
    output_dir = excel_path.parent
    
    generator = ExcelGenerator(str(output_dir))
    return generator.append_products_to_existing_excel(products, excel_file_path)

if __name__ == "__main__":
    # 测试代码
    from dataclasses import dataclass
    from datetime import datetime
    
    @dataclass
    class TestProduct:
        category_name: str
        product_name: str
        product_price: float
        image_url: str
        image_path: str
        timestamp: str
    
    # 创建测试数据
    test_products = [
        TestProduct(
            category_name="热销套餐",
            product_name="经典汉堡套餐",
            product_price=25.90,
            image_url="https://example.com/burger.jpg",
            image_path="./images/经典汉堡套餐.jpg",
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ),
        TestProduct(
            category_name="饮品",
            product_name="可乐",
            product_price=5.00,
            image_url="https://example.com/cola.jpg",
            image_path="./images/可乐.jpg",
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        )
    ]
    
    # 测试Excel生成
    excel_path = generate_product_excel(test_products, "test_output")
    print(f"测试Excel文件已生成: {excel_path}")