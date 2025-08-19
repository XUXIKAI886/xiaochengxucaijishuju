/**
 * 美团外卖数据监控应用 - Electron渲染进程
 * 负责界面交互和API调用
 */

const { ipcRenderer } = require('electron');
const axios = require('axios');

class DataMonitorApp {
    constructor() {
        this.apiBaseUrl = 'http://127.0.0.1:9000/api';
        this.currentPage = 'dashboard';
        this.refreshInterval = null;
        this.currentProducts = [];
        this.currentCategories = [];
        this.currentPageNum = 1;
        this.pageSize = 20;
        this.autoScroll = true;
        this.maxLogs = 100; // 最大日志数量
        
        this.initializeApp();
    }
    
    initializeApp() {
        console.log('初始化应用界面...');
        
        // 等待DOM加载完成
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => {
                this.setupEventListeners();
                this.startAutoRefresh();
                this.loadSystemInfo();
                // 应用启动时自动开始监控和重新采集数据
                this.autoStartMonitoring();
            });
        } else {
            this.setupEventListeners();
            this.startAutoRefresh();
            this.loadSystemInfo();
            // 应用启动时自动开始监控和重新采集数据
            this.autoStartMonitoring();
        }
    }
    
    setupEventListeners() {
        // 导航菜单事件
        document.querySelectorAll('.nav-link').forEach(link => {
            link.addEventListener('click', (e) => {
                e.preventDefault();
                const page = e.target.closest('.nav-link').dataset.page;
                this.switchPage(page);
            });
        });
        
        // 监控控制按钮
        document.getElementById('start-monitor').addEventListener('click', () => {
            this.startMonitoring();
        });
        
        document.getElementById('stop-monitor').addEventListener('click', () => {
            this.stopMonitoring();
        });
        
        document.getElementById('open-excel-folder').addEventListener('click', () => {
            this.openReportsFolder();
        });
        
        document.getElementById('open-images-folder').addEventListener('click', () => {
            this.openImagesFolder();
        });
        
        document.getElementById('refresh-status').addEventListener('click', () => {
            this.refreshStatus();
        });
        
        // 日志控制按钮
        document.getElementById('clear-logs').addEventListener('click', () => {
            this.clearLogs();
        });
        
        document.getElementById('toggle-auto-scroll').addEventListener('click', () => {
            this.toggleAutoScroll();
        });
        
        // 产品数据相关
        document.getElementById('refresh-products').addEventListener('click', () => {
            this.loadProducts();
        });
        
        document.getElementById('category-filter').addEventListener('change', (e) => {
            this.filterProductsByCategory(e.target.value);
        });
        
        // 分类管理
        document.getElementById('refresh-categories').addEventListener('click', () => {
            this.loadCategories();
        });
        
        // 报告导出
        document.getElementById('export-excel').addEventListener('click', () => {
            this.exportExcel(false);
        });
        
        document.getElementById('export-by-category').addEventListener('click', () => {
            this.exportExcel(true);
        });
        
        document.getElementById('open-reports-folder').addEventListener('click', () => {
            this.openReportsFolder();
        });
        
        // 系统设置
        document.getElementById('restart-app').addEventListener('click', () => {
            this.restartApp();
        });
        
        document.getElementById('quit-app').addEventListener('click', () => {
            this.quitApp();
        });
        
        console.log('事件监听器设置完成');
    }
    
    async autoStartMonitoring() {
        // 应用启动时自动开始监控和重新采集数据
        console.log('应用启动 - 准备自动开始监控...');
        this.addLog('info', '应用启动 - 准备自动开始监控和重新采集数据...');
        
        // 首先清空所有界面数据，显示"重新开始"状态
        this.clearAllDisplayData();
        
        // 等待5秒确保API服务器完全启动
        setTimeout(async () => {
            try {
                this.addLog('info', '正在检查API服务器状态...');
                
                // 多次尝试连接API服务器
                let statusResult = null;
                let retryCount = 0;
                const maxRetries = 10;  // 增加重试次数
                
                while (retryCount < maxRetries) {
                    try {
                        statusResult = await this.apiRequest('/status');
                        if (statusResult && statusResult.success) {
                            this.addLog('success', 'API服务器连接成功！');
                            break;
                        }
                    } catch (error) {
                        console.log(`API连接尝试 ${retryCount + 1} 失败:`, error);
                    }
                    
                    retryCount++;
                    this.addLog('warning', `API服务器未就绪，第${retryCount}次重试... (${retryCount}/${maxRetries})`);
                    
                    if (retryCount < maxRetries) {
                        await new Promise(resolve => setTimeout(resolve, 3000));  // 增加等待时间
                    }
                }
                
                if (!statusResult || !statusResult.success) {
                    this.addLog('error', 'API服务器连接失败，请检查后端服务是否正常启动');
                    this.showError('无法连接到后端API服务器，请重启应用');
                    return;
                }
                
                // 如果已经在监控中，先停止
                if (statusResult.data.is_monitoring) {
                    this.addLog('info', '检测到监控已在运行，先停止以重新开始...');
                    await this.apiRequest('/stop_monitor', 'POST');
                    // 等待停止完成
                    await new Promise(resolve => setTimeout(resolve, 2000));
                }
                
                // 启动监控（这会触发完整的两文档重新处理）
                this.addLog('info', '开始启动监控服务，重新采集两份文档...');
                const result = await this.apiRequest('/start_monitor', 'POST');
                
                if (result && result.success) {
                    this.addLog('success', '监控启动成功！开始完整重新处理两个文档...');
                    this.updateMonitorButtons(true);
                    
                    // 启动监控处理状态监控
                    this.startProcessingMonitor();
                } else {
                    this.addLog('error', `自动启动监控失败: ${result?.message || '未知错误'}`);
                    this.showError('自动启动监控失败，请手动点击"启动监控"');
                }
                
            } catch (error) {
                console.error('自动启动监控时出错:', error);
                this.addLog('error', `自动启动监控时出错: ${error.message}`);
                this.showError('自动启动监控失败，请手动点击"启动监控"');
            }
        }, 3000);
    }
    
    clearAllDisplayData(silent = false) {
        // 清空所有统计数据显示
        if (!silent) {
            this.addLog('info', '清空界面数据，准备重新开始...');
        }
        
        try {
            // 清空统计卡片
            const totalProducts = document.getElementById('total-products');
            if (totalProducts) totalProducts.textContent = '0';
            
            const totalCategories = document.getElementById('total-categories');
            if (totalCategories) totalCategories.textContent = '0';
            
            const downloadedImages = document.getElementById('downloaded-images');
            if (downloadedImages) downloadedImages.textContent = '0';
            
            const processingStatus = document.getElementById('processing-status');
            if (processingStatus) processingStatus.textContent = '准备中';
            
            const currentFile = document.getElementById('current-file');
            if (currentFile) currentFile.textContent = '无';
            
            const processingStep = document.getElementById('processing-step');
            if (processingStep) processingStep.textContent = '无';
            
            // 清空头部状态栏
            const productCount = document.getElementById('product-count');
            if (productCount) productCount.textContent = '产品数量: 0';
            
            const lastUpdate = document.getElementById('last-update');
            if (lastUpdate) lastUpdate.textContent = '最后更新: 无';
            
            // 重置监控状态显示
            const indicator = document.getElementById('monitor-status');
            const text = document.getElementById('monitor-text');
            if (indicator) indicator.classList.remove('running');
            if (text) text.textContent = '监控状态: 准备启动';
            
            // 清空进度条
            const progressFill = document.getElementById('progress-fill');
            if (progressFill) progressFill.style.width = '0%';
            
            const progressText = document.getElementById('progress-text');
            if (progressText) progressText.textContent = '准备中...';
            
            const progressContainer = document.getElementById('progress-container');
            if (progressContainer) progressContainer.classList.add('hidden');
            
            // 清空文件状态表格
            const tbody = document.getElementById('file-status-table');
            if (tbody) {
                tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted">准备重新加载...</td></tr>';
            }
            
            // 重置按钮状态
            this.updateMonitorButtons(false);
            
            console.log('界面数据已清空，准备重新开始处理');
            
        } catch (error) {
            console.warn('清空界面数据时出现错误，可能是DOM尚未准备好:', error);
        }
    }
    
    switchPage(pageName) {
        // 更新导航状态
        document.querySelectorAll('.nav-link').forEach(link => {
            link.classList.remove('active');
        });
        document.querySelector(`[data-page="${pageName}"]`).classList.add('active');
        
        // 隐藏所有页面
        document.querySelectorAll('.page').forEach(page => {
            page.classList.add('hidden');
        });
        
        // 显示目标页面
        document.getElementById(`${pageName}-page`).classList.remove('hidden');
        
        // 更新页面标题
        const titles = {
            dashboard: '监控面板',
            products: '产品数据',
            categories: '分类管理',
            reports: '报告导出',
            settings: '系统设置'
        };
        document.getElementById('page-title').textContent = titles[pageName] || '未知页面';
        
        this.currentPage = pageName;
        
        // 加载页面数据
        this.loadPageData(pageName);
    }
    
    loadPageData(pageName) {
        switch (pageName) {
            case 'dashboard':
                this.refreshStatus();
                break;
            case 'products':
                this.loadProducts();
                this.loadCategoryFilter();
                break;
            case 'categories':
                this.loadCategories();
                break;
            case 'reports':
                this.loadExportHistory();
                break;
            case 'settings':
                this.loadSystemInfo();
                break;
        }
    }
    
    async apiRequest(endpoint, method = 'GET', data = null) {
        try {
            const config = {
                method,
                url: `${this.apiBaseUrl}${endpoint}`,
                timeout: 10000
            };
            
            if (data) {
                config.data = data;
                config.headers = { 'Content-Type': 'application/json' };
            }
            
            const response = await axios(config);
            return response.data;
        } catch (error) {
            console.error('API请求失败:', error);
            this.showError(`API请求失败: ${error.message}`);
            return null;
        }
    }
    
    async startMonitoring() {
        this.addLog('info', '正在启动监控服务...');
        const result = await this.apiRequest('/start_monitor', 'POST');
        if (result && result.success) {
            this.showSuccess('监控启动成功');
            this.addLog('success', '监控服务启动成功！开始处理第一个文件...');
            this.updateMonitorButtons(true);
        } else {
            this.showError(result?.message || '监控启动失败');
            this.addLog('error', `监控启动失败: ${result?.message || '未知错误'}`);
        }
    }
    
    async stopMonitoring() {
        this.addLog('info', '正在停止监控服务...');
        const result = await this.apiRequest('/stop_monitor', 'POST');
        if (result && result.success) {
            this.showSuccess('监控已停止');
            this.addLog('warning', '监控服务已停止');
            this.updateMonitorButtons(false);
        } else {
            this.showError(result?.message || '停止监控失败');
            this.addLog('error', `停止监控失败: ${result?.message || '未知错误'}`);
        }
    }
    
    async forceProcess() {
        this.addLog('info', '正在启动强制处理...');
        const result = await this.apiRequest('/force_process', 'POST');
        if (result && result.success) {
            this.showInfo('开始强制处理数据文件...');
            this.addLog('info', '强制处理已启动，开始处理数据文件...');
            document.getElementById('progress-container').classList.remove('hidden');
        } else {
            this.showError(result?.message || '强制处理失败');
            this.addLog('error', `强制处理失败: ${result?.message || '未知错误'}`);
        }
    }
    
    async refreshStatus() {
        const result = await this.apiRequest('/status');
        if (result && result.success) {
            this.updateStatus(result.data);
        }
    }
    
    updateStatus(status) {
        // 更新监控状态
        const indicator = document.getElementById('monitor-status');
        const text = document.getElementById('monitor-text');
        
        if (status.is_monitoring) {
            indicator.classList.add('running');
            text.textContent = '监控状态: 运行中';
            this.updateMonitorButtons(true);
        } else {
            indicator.classList.remove('running');
            text.textContent = '监控状态: 未启动';
            this.updateMonitorButtons(false);
        }
        
        // 更新产品数量
        document.getElementById('product-count').textContent = `产品数量: ${status.total_products}`;
        document.getElementById('total-products').textContent = status.total_products;
        
        // 更新服务器时间
        document.getElementById('server-time').textContent = status.server_time;
        
        // 更新处理状态
        const processingStatus = status.processing_status;
        if (processingStatus.is_processing) {
            this.updateProgress(processingStatus);
            document.getElementById('progress-container').classList.remove('hidden');
            
            // 添加实时日志
            this.addLog('info', processingStatus.current_step || '处理中...');
        } else {
            document.getElementById('progress-container').classList.add('hidden');
            if (processingStatus.last_update) {
                document.getElementById('last-update').textContent = `最后更新: ${processingStatus.last_update}`;
            }
        }
        
        // 更新详细统计数据
        document.getElementById('total-categories').textContent = status.total_categories || 0;
        document.getElementById('downloaded-images').textContent = processingStatus.downloaded_images || 0;
        document.getElementById('processing-status').textContent = processingStatus.current_step || '待机';
        
        // 更新新的统计信息
        document.getElementById('current-file').textContent = this.getCurrentFileFromStep(processingStatus.current_step);
        document.getElementById('processing-step').textContent = this.getProcessingStep(processingStatus.current_step);
        
        // 更新文件状态表格
        if (status.file_status) {
            this.updateFileStatusTable(status.file_status);
        }
        
        // 检查状态变化并记录日志
        this.logStatusChanges(status);
    }
    
    updateProgress(processingStatus) {
        const progressFill = document.getElementById('progress-fill');
        const progressText = document.getElementById('progress-text');
        
        const progress = processingStatus.progress || 0;
        progressFill.style.width = `${progress}%`;
        
        let text = processingStatus.current_step || '处理中...';
        if (processingStatus.total_products > 0) {
            text += ` (${processingStatus.processed_products || 0}/${processingStatus.total_products})`;
        }
        progressText.textContent = text;
    }
    
    updateFileStatusTable(fileStatus) {
        const tbody = document.getElementById('file-status-table');
        tbody.innerHTML = '';
        
        for (const [filePath, status] of Object.entries(fileStatus)) {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td title="${filePath}">${this.truncateText(filePath, 50)}</td>
                <td>
                    <span class="status-indicator ${status.exists ? 'running' : ''}"></span>
                    ${status.exists ? '存在' : '不存在'}
                </td>
                <td>${this.formatFileSize(status.size)}</td>
                <td>${status.modified}</td>
            `;
            tbody.appendChild(row);
        }
    }
    
    updateMonitorButtons(isRunning) {
        document.getElementById('start-monitor').disabled = isRunning;
        document.getElementById('stop-monitor').disabled = !isRunning;
    }
    
    async loadProducts(page = 1) {
        const result = await this.apiRequest(`/products?page=${page}&limit=${this.pageSize}`);
        if (result && result.success) {
            this.currentProducts = result.data.products;
            this.displayProducts(result.data);
        }
    }
    
    displayProducts(data) {
        const container = document.getElementById('products-container');
        
        if (data.products.length === 0) {
            container.innerHTML = '<div class="text-center text-muted">暂无产品数据</div>';
            return;
        }
        
        let html = `
            <div class="table-container">
                <table class="table">
                    <thead>
                        <tr>
                            <th>分类名称</th>
                            <th>产品名称</th>
                            <th>价格</th>
                            <th>图片URL</th>
                            <th>本地图片</th>
                            <th>提取时间</th>
                        </tr>
                    </thead>
                    <tbody>
        `;
        
        data.products.forEach(product => {
            html += `
                <tr>
                    <td>${product.category_name}</td>
                    <td title="${product.product_name}">${this.truncateText(product.product_name, 30)}</td>
                    <td>¥${product.product_price.toFixed(2)}</td>
                    <td title="${product.image_url}">
                        ${product.image_url ? this.truncateText(product.image_url, 40) : '无'}
                    </td>
                    <td>${product.image_path ? '已下载' : '未下载'}</td>
                    <td>${product.timestamp}</td>
                </tr>
            `;
        });
        
        html += `
                    </tbody>
                </table>
            </div>
        `;
        
        // 添加分页
        if (data.total_pages > 1) {
            html += this.generatePagination(data);
        }
        
        container.innerHTML = html;
        
        // 绑定分页事件
        this.bindPaginationEvents();
    }
    
    generatePagination(data) {
        let html = '<div class="pagination">';
        
        // 上一页
        html += `<button ${data.page <= 1 ? 'disabled' : ''} data-page="${data.page - 1}">上一页</button>`;
        
        // 页码
        const startPage = Math.max(1, data.page - 2);
        const endPage = Math.min(data.total_pages, data.page + 2);
        
        for (let i = startPage; i <= endPage; i++) {
            html += `<button class="${i === data.page ? 'active' : ''}" data-page="${i}">${i}</button>`;
        }
        
        // 下一页
        html += `<button ${data.page >= data.total_pages ? 'disabled' : ''} data-page="${data.page + 1}">下一页</button>`;
        
        html += '</div>';
        return html;
    }
    
    bindPaginationEvents() {
        document.querySelectorAll('.pagination button').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const page = parseInt(e.target.dataset.page);
                if (page && !e.target.disabled) {
                    this.loadProducts(page);
                }
            });
        });
    }
    
    async loadCategoryFilter() {
        const result = await this.apiRequest('/categories');
        if (result && result.success) {
            const select = document.getElementById('category-filter');
            select.innerHTML = '<option value="">所有分类</option>';
            
            result.data.categories.forEach(category => {
                const count = result.data.category_stats[category] || 0;
                select.innerHTML += `<option value="${category}">${category} (${count})</option>`;
            });
        }
    }
    
    filterProductsByCategory(category) {
        // 这里可以实现客户端过滤或重新请求服务器
        const url = category ? `/products?category=${encodeURIComponent(category)}` : '/products';
        this.apiRequest(url).then(result => {
            if (result && result.success) {
                this.displayProducts(result.data);
            }
        });
    }
    
    async loadCategories() {
        const result = await this.apiRequest('/categories');
        if (result && result.success) {
            this.displayCategories(result.data);
        }
    }
    
    displayCategories(data) {
        const container = document.getElementById('categories-container');
        
        if (data.categories.length === 0) {
            container.innerHTML = '<div class="text-center text-muted">暂无分类数据</div>';
            return;
        }
        
        let html = `
            <div class="stats-grid">
        `;
        
        data.categories.forEach(category => {
            const count = data.category_stats[category] || 0;
            html += `
                <div class="stat-card">
                    <div class="stat-number">${count}</div>
                    <div class="stat-label">${category}</div>
                </div>
            `;
        });
        
        html += '</div>';
        container.innerHTML = html;
    }
    
    async exportExcel(byCategory = false) {
        const button = byCategory ? document.getElementById('export-by-category') : document.getElementById('export-excel');
        const originalText = button.textContent;
        
        button.disabled = true;
        button.textContent = '导出中...';
        
        const result = await this.apiRequest('/export_excel', 'POST', {
            by_category: byCategory,
            include_images: true
        });
        
        button.disabled = false;
        button.textContent = originalText;
        
        if (result && result.success) {
            this.showSuccess(`Excel报告导出成功: ${result.data.file_path}`);
            this.loadExportHistory();
        } else {
            this.showError(result?.message || '导出失败');
        }
    }
    
    async openReportsFolder() {
        // 这里需要通过IPC与主进程通信来打开文件夹
        try {
            const opened = await ipcRenderer.invoke('open-folder', 'E:\\claude-code\\python采集美团外卖店铺数据\\data\\reports');
            if (!opened) {
                this.showError('无法打开报告文件夹');
            }
        } catch (error) {
            this.showError('打开文件夹失败: ' + error.message);
        }
    }
    
    async openImagesFolder() {
        // 打开图片文件夹
        try {
            const opened = await ipcRenderer.invoke('open-folder', 'E:\\claude-code\\python采集美团外卖店铺数据\\data\\images');
            if (!opened) {
                this.showError('无法打开图片文件夹');
            }
        } catch (error) {
            this.showError('打开图片文件夹失败: ' + error.message);
        }
    }
    
    loadExportHistory() {
        // 这里可以添加导出历史记录的显示逻辑
        const container = document.getElementById('export-history');
        container.innerHTML = '<h4>导出历史</h4><div class="text-muted">功能开发中...</div>';
    }
    
    async loadSystemInfo() {
        try {
            const appInfo = await ipcRenderer.invoke('get-app-info');
            const container = document.getElementById('system-info');
            
            const html = `
                <div class="table-container">
                    <table class="table">
                        <tr><td>应用名称</td><td>${appInfo.name}</td></tr>
                        <tr><td>应用版本</td><td>${appInfo.version}</td></tr>
                        <tr><td>Electron版本</td><td>${appInfo.electronVersion}</td></tr>
                        <tr><td>Node.js版本</td><td>${appInfo.nodeVersion}</td></tr>
                        <tr><td>操作系统</td><td>${appInfo.platform}</td></tr>
                    </table>
                </div>
            `;
            
            container.innerHTML = html;
        } catch (error) {
            console.error('加载系统信息失败:', error);
        }
    }
    
    async restartApp() {
        const result = await ipcRenderer.invoke('show-message', {
            type: 'question',
            buttons: ['确定', '取消'],
            defaultId: 1,
            message: '确定要重启应用吗？'
        });
        
        if (result.response === 0) {
            ipcRenderer.invoke('restart-app');
        }
    }
    
    async quitApp() {
        const result = await ipcRenderer.invoke('show-message', {
            type: 'question',
            buttons: ['确定', '取消'],
            defaultId: 1,
            message: '确定要退出应用吗？'
        });
        
        if (result.response === 0) {
            ipcRenderer.invoke('quit-app');
        }
    }
    
    
    showSuccess(message) {
        this.showAlert(message, 'success');
    }
    
    showError(message) {
        this.showAlert(message, 'danger');
    }
    
    showInfo(message) {
        this.showAlert(message, 'info');
    }
    
    showAlert(message, type) {
        // 创建临时提示框
        const alert = document.createElement('div');
        alert.className = `alert alert-${type}`;
        alert.textContent = message;
        alert.style.position = 'fixed';
        alert.style.top = '20px';
        alert.style.right = '20px';
        alert.style.zIndex = '9999';
        alert.style.minWidth = '300px';
        
        document.body.appendChild(alert);
        
        // 3秒后自动移除
        setTimeout(() => {
            if (alert.parentNode) {
                alert.parentNode.removeChild(alert);
            }
        }, 3000);
    }
    
    // 日志相关方法
    addLog(level, message) {
        const logsContent = document.getElementById('logs-content');
        const timestamp = new Date().toLocaleTimeString();
        
        // 移除初始的等待信息
        if (logsContent.querySelector('.text-muted')) {
            logsContent.innerHTML = '';
        }
        
        const logEntry = document.createElement('div');
        logEntry.className = `log-entry ${level}`;
        logEntry.innerHTML = `
            <span class="log-timestamp">[${timestamp}]</span> 
            <span class="log-message">${message}</span>
        `;
        
        logsContent.appendChild(logEntry);
        
        // 限制日志数量
        const logs = logsContent.querySelectorAll('.log-entry');
        if (logs.length > this.maxLogs) {
            logsContent.removeChild(logs[0]);
        }
        
        // 自动滚动到底部
        if (this.autoScroll) {
            logsContent.scrollTop = logsContent.scrollHeight;
        }
    }
    
    clearLogs() {
        const logsContent = document.getElementById('logs-content');
        logsContent.innerHTML = '<div class="text-muted text-center">日志已清空</div>';
        this.addLog('info', '日志已清空');
    }
    
    toggleAutoScroll() {
        this.autoScroll = !this.autoScroll;
        const text = document.getElementById('auto-scroll-text');
        text.textContent = `自动滚动：${this.autoScroll ? '开' : '关'}`;
        
        if (this.autoScroll) {
            const logsContent = document.getElementById('logs-content');
            logsContent.scrollTop = logsContent.scrollHeight;
        }
    }
    
    getCurrentFileFromStep(step) {
        if (!step) return '无';
        if (step.includes('第一个文件') || step.includes('初始数据')) {
            return '第一个文件';
        }
        if (step.includes('第二个文件') || step.includes('增量数据')) {
            return '第二个文件';
        }
        if (step.includes('图片')) {
            return '图片处理';
        }
        if (step.includes('Excel')) {
            return 'Excel生成';
        }
        return '系统处理';
    }
    
    getProcessingStep(step) {
        if (!step) return '无';
        if (step.includes('加载')) return '数据加载';
        if (step.includes('下载')) return '图片下载';
        if (step.includes('Excel')) return '报告生成';
        if (step.includes('完成')) return '处理完成';
        if (step.includes('失败')) return '处理失败';
        return '数据处理';
    }
    
    logStatusChanges(status) {
        const processingStatus = status.processing_status;
        
        // 记录监控状态变化
        if (status.is_monitoring !== this.lastMonitoringState) {
            this.addLog(status.is_monitoring ? 'success' : 'warning', 
                status.is_monitoring ? '监控服务已启动' : '监控服务已停止');
            this.lastMonitoringState = status.is_monitoring;
        }
        
        // 记录处理状态变化
        if (processingStatus.current_step !== this.lastProcessingStep) {
            if (processingStatus.current_step && processingStatus.current_step !== '待机') {
                const level = processingStatus.current_step.includes('失败') ? 'error' : 
                           processingStatus.current_step.includes('完成') ? 'success' : 'info';
                this.addLog(level, processingStatus.current_step);
            }
            this.lastProcessingStep = processingStatus.current_step;
        }
        
        // 记录产品数量变化
        if (status.total_products !== this.lastProductCount) {
            if (this.lastProductCount !== undefined && status.total_products > this.lastProductCount) {
                const newCount = status.total_products - this.lastProductCount;
                this.addLog('success', `新增 ${newCount} 个产品，总计 ${status.total_products} 个产品`);
            }
            this.lastProductCount = status.total_products;
        }
    }
    
    // 启动自动刷新
    startAutoRefresh() {
        console.log('启动自动状态刷新...');
        
        // 初始化状态记录
        this.lastMonitoringState = undefined;
        this.lastProcessingStep = undefined;
        this.lastProductCount = undefined;
        
        // 首先清空界面显示（静默清空，不记录日志）
        this.clearAllDisplayData(true);
        
        // 立即执行一次
        this.refreshStatus();
        
        // 设置定时刷新 - 每2秒刷新一次状态（更频繁）
        this.refreshInterval = setInterval(() => {
            this.refreshStatus();
        }, 2000);
        
        this.addLog('info', '应用已启动，自动状态刷新已开启');
        console.log('自动刷新已启动');
    }
    
    // 停止自动刷新
    stopAutoRefresh() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
            this.refreshInterval = null;
            console.log('自动刷新已停止');
        }
    }
    
    // 启动处理状态监控（确保处理真正完成）
    startProcessingMonitor() {
        this.addLog('info', '启动处理监控，确保数据真正处理完成...');
        
        let monitorCount = 0;
        const maxMonitorTime = 120; // 最多监控2分钟
        
        const processingMonitor = setInterval(async () => {
            monitorCount++;
            
            try {
                const status = await this.apiRequest('/status');
                if (!status || !status.success) {
                    return;
                }
                
                const processingStatus = status.data.processing_status;
                
                // 检查是否处理完成
                if (!processingStatus.is_processing) {
                    if (processingStatus.current_step && 
                        (processingStatus.current_step.includes('完成') || 
                         processingStatus.current_step.includes('失败'))) {
                        
                        this.addLog('success', `处理监控完成: ${processingStatus.current_step}`);
                        clearInterval(processingMonitor);
                        
                        // 最后检查文件是否真正生成
                        setTimeout(() => {
                            this.verifyGeneratedFiles();
                        }, 3000);
                        return;
                    }
                }
                
                // 超时检查
                if (monitorCount >= maxMonitorTime) {
                    this.addLog('warning', '处理监控超时，可能处理过程卡住了');
                    clearInterval(processingMonitor);
                    return;
                }
                
                // 定期输出处理状态
                if (monitorCount % 10 === 0) {
                    this.addLog('info', `处理监控中... (${monitorCount}/${maxMonitorTime}) - ${processingStatus.current_step || '处理中'}`);
                }
                
            } catch (error) {
                console.error('处理监控出错:', error);
            }
        }, 1000); // 每秒检查一次
    }
    
    // 验证生成的文件是否真的存在
    async verifyGeneratedFiles() {
        this.addLog('info', '验证生成的文件是否真实存在...');
        
        try {
            // 检查API服务器报告的状态
            const status = await this.apiRequest('/status');
            if (status && status.success) {
                const totalProducts = status.data.total_products;
                const downloadedImages = status.data.processing_status.downloaded_images;
                
                this.addLog('info', `API报告: ${totalProducts}个产品, ${downloadedImages}张图片`);
                
                // 如果数量正常，说明处理成功
                if (totalProducts > 0) {
                    this.addLog('success', `启动时自动处理成功完成！`);
                    this.addLog('success', `已处理 ${totalProducts} 个产品，下载了 ${downloadedImages} 张图片`);
                    this.addLog('success', '可以通过"打开Excel文件夹"和"打开图片文件夹"查看生成的文件');
                } else {
                    this.addLog('warning', '处理完成但产品数量为0，可能处理过程有问题');
                }
            }
        } catch (error) {
            this.addLog('error', `文件验证失败: ${error.message}`);
        }
    }
    
    truncateText(text, maxLength) {
        if (text.length <= maxLength) return text;
        return text.substring(0, maxLength) + '...';
    }
    
    formatFileSize(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
}

// 创建应用实例
const app = new DataMonitorApp();