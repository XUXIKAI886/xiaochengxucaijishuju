# 美团外卖数据监控应用

一个基于 Electron + Python 的美团外卖店铺数据采集与监控应用，支持自动解析文档数据、下载产品图片、生成 Excel 报告等功能。

## ✨ 主要功能

### 📊 数据监控面板
- 实时显示产品数量、分类统计、图片下载进度
- 可视化处理状态和文件监控
- 自动刷新和日志记录功能

### 📄 数据解析
- 支持两个文档的完整解析和增量更新
- 智能识别产品名称、价格、分类、图片URL
- 自动去重和数据清理

### 🖼️ 图片下载
- 异步批量下载产品图片
- 支持多种格式（JPG、PNG、WEBP、GIF）
- 自动格式转换和文件命名优化
- 智能重试机制和错误处理

### 📈 报告生成
- 自动生成 Excel 数据报告
- 支持按分类分组导出
- 包含完整产品信息和图片路径

### 🚀 自动化流程
- 应用启动时自动处理数据
- 完整的监控和状态跟踪
- 文件夹快速访问功能

## 🛠️ 技术栈

### 前端
- **Electron**: 跨平台桌面应用框架
- **HTML/CSS/JavaScript**: 用户界面开发
- **Bootstrap**: UI组件库

### 后端
- **Python 3.8+**: 核心开发语言
- **FastAPI**: 高性能异步 Web 框架
- **asyncio**: 异步编程支持
- **aiohttp**: 异步 HTTP 客户端

### 数据处理
- **正则表达式**: 文本数据解析
- **pandas**: 数据分析处理
- **openpyxl**: Excel 文件生成
- **Pillow (PIL)**: 图片处理和转换

## 📋 系统要求

- **操作系统**: Windows 10/11、macOS、Linux
- **Node.js**: 16.0+ 
- **Python**: 3.8+
- **内存**: 至少 4GB RAM
- **硬盘**: 至少 1GB 可用空间

## 🚀 快速开始

### 1. 克隆项目
```bash
git clone https://github.com/XUXIKAI886/xiaochengxucaijishuju.git
cd xiaochengxucaijishuju
```

### 2. 安装 Node.js 依赖
```bash
npm install
```

### 3. 安装 Python 依赖
```bash
pip install -r requirements.txt
```

### 4. 准备数据文件
将要解析的数据文件放置在以下位置：
- `D:\ailun\xiaochengxumeituan.txt` (第一个文档)
- `D:\ailun\xiaochengxumeituan01.txt` (第二个文档)

或者修改 `src/config/settings.py` 中的文件路径。

### 5. 启动应用
```bash
npm start
```

## 📁 项目结构

```
xiaochengxucaijishuju/
├── src/                          # 源代码目录
│   ├── electron/                 # Electron 前端
│   │   ├── main.js              # 主进程
│   │   ├── renderer.js          # 渲染进程
│   │   └── index.html           # 界面文件
│   ├── python/                   # Python 后端
│   │   ├── main.py              # 应用入口
│   │   ├── api_server.py        # API 服务器
│   │   ├── data_parser.py       # 数据解析模块
│   │   ├── image_downloader.py  # 图片下载模块
│   │   ├── excel_generator.py   # Excel 生成模块
│   │   └── data_monitor.py      # 数据监控模块
│   └── config/                   # 配置文件
│       └── settings.py          # 应用配置
├── data/                         # 数据目录
│   ├── images/                  # 下载的图片
│   └── reports/                 # 生成的报告
├── package.json                 # Node.js 依赖配置
├── requirements.txt             # Python 依赖配置
└── README.md                    # 项目说明
```

## ⚙️ 配置说明

### 修改数据文件路径
编辑 `src/config/settings.py`：

```python
# 数据源文件路径
SOURCE_FILE_1 = Path("D:/ailun/xiaochengxumeituan.txt")
SOURCE_FILE_2 = Path("D:/ailun/xiaochengxumeituan01.txt")

# 输出目录
IMAGE_OUTPUT_DIR = "data/images"
EXCEL_OUTPUT_DIR = "data/reports"
```

### 调整下载设置
修改图片下载参数：

```python
# 图片下载配置
MAX_CONCURRENT_DOWNLOADS = 5  # 最大并发下载数
DOWNLOAD_TIMEOUT = 30         # 下载超时时间（秒）
MAX_IMAGE_SIZE_MB = 10        # 最大图片大小（MB）
```

## 📖 使用说明

### 1. 启动应用
- 双击 `启动应用.bat` 或运行 `npm start`
- 应用会自动启动 Python 后端服务
- 前端界面将在几秒后打开

### 2. 监控面板
- **产品统计**: 显示解析的产品总数和分类数量
- **处理进度**: 实时显示当前处理状态和进度
- **文件状态**: 监控数据文件的存在性和修改时间

### 3. 数据处理
- 应用启动时会自动处理两个数据文档
- 第一个文档进行完整解析
- 第二个文档进行增量更新
- 自动下载产品图片并生成 Excel 报告

### 4. 查看结果
- 点击 "打开Excel文件夹" 查看生成的报告
- 点击 "打开图片文件夹" 查看下载的图片
- 在界面中查看详细的处理日志

## 🔧 故障排除

### 常见问题

**Q: 应用启动后没有数据显示**
A: 检查数据文件路径是否正确，确保文件存在且可读

**Q: 图片下载失败**
A: 检查网络连接，某些图片URL可能需要特殊处理

**Q: Excel文件生成失败**
A: 确保输出目录存在且有写入权限

**Q: Python依赖安装失败**
A: 使用管理员权限运行命令行，或尝试使用虚拟环境

### 调试模式
启用详细日志输出：
```bash
# 设置环境变量
set DEBUG=1
npm start
```

## 📊 数据格式

### 输入数据格式
应用支持解析包含以下信息的文本文件：
- 产品名称
- 产品价格  
- 产品分类
- 图片URL链接

### 输出格式
- **Excel报告**: 包含产品名称、价格、分类、图片URL、本地图片路径等
- **图片文件**: JPG格式，以产品名称命名

## 🤝 贡献指南

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情

## 🎯 更新日志

### v1.0.0 (2025-01-19)
- ✨ 初始版本发布
- ✨ 完整的数据解析和监控功能
- ✨ 异步图片下载系统
- ✨ Excel报告自动生成
- ✨ 应用启动时自动处理流程
- 🐛 修复重启后自动处理不执行的问题
- 🐛 优化图片下载重复问题处理

## 💡 技术特点

### 性能优化
- 异步并发处理，提高下载效率
- 智能去重，避免重复下载
- 分批处理大量数据

### 错误处理
- 完善的异常捕获和日志记录
- 自动重试机制
- 用户友好的错误提示

### 用户体验
- 直观的图形界面
- 实时进度反馈
- 一键启动和文件访问

## 📞 支持与反馈

如果您在使用过程中遇到任何问题或有改进建议，欢迎：

- 创建 [Issue](https://github.com/XUXIKAI886/xiaochengxucaijishuju/issues)
- 提交 [Pull Request](https://github.com/XUXIKAI886/xiaochengxucaijishuju/pulls)
- 发送邮件联系开发团队

---

**⚠️ 重要声明**: 本应用仅供学习和研究使用，请遵守相关网站的使用条款和法律法规。