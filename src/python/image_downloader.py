# -*- coding: utf-8 -*-
"""
美团外卖图片下载模块
负责异步下载产品图片并以产品名命名
"""

import os
import re
import asyncio
import aiohttp
import aiofiles
import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from urllib.parse import urlparse
from dataclasses import dataclass
from PIL import Image
import io

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class DownloadTask:
    """下载任务数据模型"""
    product_name: str
    image_url: str
    save_path: str
    category_name: str = ""
    
@dataclass 
class DownloadResult:
    """下载结果数据模型"""
    success: bool
    file_path: str = ""
    error_message: str = ""
    file_size: int = 0

class ImageDownloader:
    """异步图片下载器"""
    
    def __init__(self, 
                 save_directory: str,
                 max_concurrent: int = 5,
                 timeout: int = 30,
                 max_size_mb: int = 10,
                 retry_count: int = 3):
        """
        初始化下载器
        
        Args:
            save_directory: 图片保存目录
            max_concurrent: 最大并发下载数
            timeout: 下载超时时间(秒)
            max_size_mb: 最大文件大小(MB)
            retry_count: 重试次数
        """
        self.save_directory = Path(save_directory)
        self.max_concurrent = max_concurrent
        self.timeout = timeout
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.retry_count = retry_count
        
        # 创建保存目录
        self.save_directory.mkdir(parents=True, exist_ok=True)
        
        # 下载统计
        self.download_stats = {
            'total': 0,
            'success': 0,
            'failed': 0,
            'skipped': 0
        }
    
    def _sanitize_filename(self, filename: str) -> str:
        """
        清理文件名，移除非法字符
        
        Args:
            filename: 原始文件名
            
        Returns:
            清理后的文件名
        """
        # 移除非法字符
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        
        # 限制长度
        if len(filename) > 100:
            filename = filename[:100]
        
        # 确保不为空
        if not filename.strip():
            filename = f"image_{int(asyncio.get_event_loop().time())}"
        
        return filename.strip()
    
    def _get_file_extension(self, url: str, content_type: str = "") -> str:
        """
        获取文件扩展名
        
        Args:
            url: 图片URL
            content_type: HTTP Content-Type
            
        Returns:
            文件扩展名
        """
        # 从URL获取扩展名
        parsed_url = urlparse(url)
        path = parsed_url.path.lower()
        
        if path.endswith(('.jpg', '.jpeg')):
            return '.jpg'
        elif path.endswith('.png'):
            return '.png'
        elif path.endswith('.gif'):
            return '.gif'
        elif path.endswith('.webp'):
            return '.webp'
        
        # 从Content-Type获取扩展名
        if content_type:
            if 'jpeg' in content_type or 'jpg' in content_type:
                return '.jpg'
            elif 'png' in content_type:
                return '.png'
            elif 'gif' in content_type:
                return '.gif'
            elif 'webp' in content_type:
                return '.webp'
        
        # 默认使用jpg
        return '.jpg'
    
    async def _convert_to_jpg(self, image_data: bytearray, output_path: Path) -> Path:
        """
        将图片转换为JPG格式
        
        Args:
            image_data: 原始图片数据
            output_path: 输出文件路径
            
        Returns:
            转换后的文件路径
        """
        def sync_convert():
            # 使用PIL在同步函数中处理图片
            try:
                # 从字节数据创建图片
                image = Image.open(io.BytesIO(image_data))
                
                # 如果图片有透明通道，转换为RGB模式
                if image.mode in ('RGBA', 'LA', 'P'):
                    # 创建白色背景
                    background = Image.new('RGB', image.size, (255, 255, 255))
                    if image.mode == 'P':
                        image = image.convert('RGBA')
                    background.paste(image, mask=image.split()[-1] if image.mode == 'RGBA' else None)
                    image = background
                elif image.mode != 'RGB':
                    image = image.convert('RGB')
                
                # 保存为JPG格式，设置质量为85%
                image.save(output_path, 'JPEG', quality=85, optimize=True)
                
                return output_path
                
            except Exception as e:
                logger.error(f"图片转换失败: {e}")
                raise
        
        # 在线程池中执行同步操作，避免阻塞事件循环
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, sync_convert)
    
    async def _download_single_image(self, 
                                   session: aiohttp.ClientSession,
                                   task: DownloadTask) -> DownloadResult:
        """
        下载单个图片
        
        Args:
            session: aiohttp会话
            task: 下载任务
            
        Returns:
            下载结果
        """
        try:
            # 检查URL有效性
            if not task.image_url or not task.image_url.startswith(('http://', 'https://')):
                return DownloadResult(
                    success=False,
                    error_message="无效的图片URL"
                )
            
            # 清理文件名
            safe_filename = self._sanitize_filename(task.product_name)
            
            # 检查文件是否已存在
            existing_files = list(self.save_directory.glob(f"{safe_filename}.*"))
            if existing_files:
                logger.debug(f"文件已存在，跳过下载: {safe_filename}")
                self.download_stats['skipped'] += 1
                return DownloadResult(
                    success=True,
                    file_path=str(existing_files[0]),
                    file_size=existing_files[0].stat().st_size
                )
            
            # 开始下载
            async with session.get(task.image_url, timeout=self.timeout) as response:
                if response.status != 200:
                    return DownloadResult(
                        success=False,
                        error_message=f"HTTP {response.status}: {response.reason}"
                    )
                
                # 检查文件大小
                content_length = response.headers.get('content-length')
                if content_length and int(content_length) > self.max_size_bytes:
                    return DownloadResult(
                        success=False,
                        error_message=f"文件过大: {int(content_length) / 1024 / 1024:.1f}MB"
                    )
                
                # 获取文件扩展名
                content_type = response.headers.get('content-type', '')
                original_extension = self._get_file_extension(task.image_url, content_type)
                
                # 临时下载路径（保持原始格式）
                temp_file_path = self.save_directory / f"{safe_filename}_temp{original_extension}"
                # 最终JPG文件路径
                final_file_path = self.save_directory / f"{safe_filename}.jpg"
                
                # 下载文件到临时位置
                file_size = 0
                image_data = bytearray()
                async for chunk in response.content.iter_chunked(8192):
                    file_size += len(chunk)
                    
                    # 检查文件大小限制
                    if file_size > self.max_size_bytes:
                        return DownloadResult(
                            success=False,
                            error_message=f"文件过大: {file_size / 1024 / 1024:.1f}MB"
                        )
                    
                    image_data.extend(chunk)
                
                # 转换图片格式为JPG
                try:
                    converted_path = await self._convert_to_jpg(image_data, final_file_path)
                    final_size = converted_path.stat().st_size
                    
                    logger.info(f"下载并转换成功: {safe_filename}.jpg ({final_size / 1024:.1f}KB)")
                    self.download_stats['success'] += 1
                    
                    return DownloadResult(
                        success=True,
                        file_path=str(converted_path),
                        file_size=final_size
                    )
                except Exception as convert_error:
                    # 如果转换失败，保存原始文件
                    logger.warning(f"图片转换失败，保存原始格式: {convert_error}")
                    async with aiofiles.open(temp_file_path, 'wb') as f:
                        await f.write(image_data)
                    
                    # 重命名为最终路径
                    fallback_path = self.save_directory / f"{safe_filename}{original_extension}"
                    temp_file_path.rename(fallback_path)
                    
                    logger.info(f"下载成功（原始格式）: {safe_filename}{original_extension} ({file_size / 1024:.1f}KB)")
                    self.download_stats['success'] += 1
                    
                    return DownloadResult(
                        success=True,
                        file_path=str(fallback_path),
                        file_size=file_size
                    )
                
        except asyncio.TimeoutError:
            return DownloadResult(
                success=False,
                error_message="下载超时"
            )
        except Exception as e:
            return DownloadResult(
                success=False,
                error_message=f"下载异常: {str(e)}"
            )
    
    async def _download_with_retry(self,
                                 session: aiohttp.ClientSession,
                                 task: DownloadTask) -> DownloadResult:
        """
        带重试的下载
        
        Args:
            session: aiohttp会话
            task: 下载任务
            
        Returns:
            下载结果
        """
        last_error = ""
        
        for attempt in range(self.retry_count + 1):
            try:
                result = await self._download_single_image(session, task)
                
                if result.success:
                    return result
                
                last_error = result.error_message
                
                if attempt < self.retry_count:
                    wait_time = 2 ** attempt  # 指数退避
                    logger.warning(f"下载失败，{wait_time}秒后重试 ({attempt + 1}/{self.retry_count}): {task.product_name}")
                    await asyncio.sleep(wait_time)
                
            except Exception as e:
                last_error = str(e)
                if attempt < self.retry_count:
                    await asyncio.sleep(2 ** attempt)
        
        # 所有重试都失败
        self.download_stats['failed'] += 1
        logger.error(f"下载彻底失败: {task.product_name} - {last_error}")
        
        return DownloadResult(
            success=False,
            error_message=last_error
        )
    
    async def download_images(self, tasks: List[DownloadTask]) -> Dict[str, DownloadResult]:
        """
        批量下载图片
        
        Args:
            tasks: 下载任务列表
            
        Returns:
            下载结果字典 {product_name: DownloadResult}
        """
        if not tasks:
            logger.warning("没有下载任务")
            return {}
        
        logger.info(f"开始批量下载 {len(tasks)} 个图片...")
        
        # 重置统计
        self.download_stats = {
            'total': len(tasks),
            'success': 0,
            'failed': 0,
            'skipped': 0
        }
        
        results = {}
        
        # 创建HTTP会话
        connector = aiohttp.TCPConnector(limit=self.max_concurrent)
        timeout = aiohttp.ClientTimeout(total=self.timeout)
        
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            # 创建信号量控制并发数
            semaphore = asyncio.Semaphore(self.max_concurrent)
            
            async def download_with_semaphore(task: DownloadTask):
                async with semaphore:
                    return await self._download_with_retry(session, task)
            
            # 并发执行下载任务
            download_tasks = [download_with_semaphore(task) for task in tasks]
            download_results = await asyncio.gather(*download_tasks, return_exceptions=True)
            
            # 整理结果
            for task, result in zip(tasks, download_results):
                if isinstance(result, Exception):
                    results[task.product_name] = DownloadResult(
                        success=False,
                        error_message=str(result)
                    )
                    self.download_stats['failed'] += 1
                else:
                    results[task.product_name] = result
        
        # 输出统计信息
        logger.info(f"下载完成: 总数={self.download_stats['total']}, "
                   f"成功={self.download_stats['success']}, "
                   f"失败={self.download_stats['failed']}, "
                   f"跳过={self.download_stats['skipped']}")
        
        return results
    
    def get_stats(self) -> Dict:
        """获取下载统计信息"""
        return self.download_stats.copy()

def create_download_tasks(products: List, image_dir: str) -> List[DownloadTask]:
    """
    从产品列表创建下载任务
    
    Args:
        products: 产品信息列表
        image_dir: 图片保存目录
        
    Returns:
        下载任务列表
    """
    tasks = []
    
    for product in products:
        if hasattr(product, 'image_url') and product.image_url:
            task = DownloadTask(
                product_name=product.product_name,
                image_url=product.image_url,
                save_path=image_dir,
                category_name=getattr(product, 'category_name', '')
            )
            tasks.append(task)
    
    return tasks

async def download_product_images(products: List, 
                                save_dir: str,
                                max_concurrent: int = 5) -> Dict[str, str]:
    """
    下载产品图片的便捷函数
    
    Args:
        products: 产品信息列表
        save_dir: 保存目录
        max_concurrent: 最大并发数
        
    Returns:
        下载结果字典 {product_name: local_file_path}
    """
    downloader = ImageDownloader(save_dir, max_concurrent=max_concurrent)
    tasks = create_download_tasks(products, save_dir)
    
    results = await downloader.download_images(tasks)
    
    # 返回成功下载的文件路径
    file_paths = {}
    for product_name, result in results.items():
        if result.success and result.file_path:
            file_paths[product_name] = result.file_path
    
    return file_paths

if __name__ == "__main__":
    # 测试代码
    async def test_download():
        # 模拟产品数据
        class MockProduct:
            def __init__(self, name, url):
                self.product_name = name
                self.image_url = url
                self.category_name = "测试分类"
        
        products = [
            MockProduct("测试产品1", "https://example.com/image1.jpg"),
            MockProduct("测试产品2", "https://example.com/image2.jpg"),
        ]
        
        # 测试下载
        result = await download_product_images(products, "test_images")
        print(f"下载结果: {result}")
    
    # 运行测试
    # asyncio.run(test_download())