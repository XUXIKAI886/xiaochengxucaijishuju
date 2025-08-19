/**
 * 美团外卖数据监控应用 - Electron主进程
 * 负责主进程管理和Python服务启动
 */

const { app, BrowserWindow, ipcMain, dialog, shell } = require('electron');
const path = require('path');
const { spawn } = require('child_process');
const fs = require('fs');

class MainProcess {
    constructor() {
        this.mainWindow = null;
        this.pythonProcess = null;
        this.isQuitting = false;
        
        // 初始化应用
        this.initializeApp();
    }
    
    initializeApp() {
        // 应用就绪时创建窗口
        app.whenReady().then(() => {
            this.createMainWindow();
            this.startPythonService();
            this.setupIpcHandlers();
        });
        
        // 所有窗口关闭时的处理
        app.on('window-all-closed', () => {
            if (process.platform !== 'darwin') {
                this.cleanup();
                app.quit();
            }
        });
        
        // 应用激活时的处理
        app.on('activate', () => {
            if (BrowserWindow.getAllWindows().length === 0) {
                this.createMainWindow();
            }
        });
        
        // 应用退出前的清理
        app.on('before-quit', () => {
            this.isQuitting = true;
            this.cleanup();
        });
    }
    
    createMainWindow() {
        // 主窗口配置
        const windowConfig = {
            width: 1200,
            height: 1000,
            minWidth: 800,
            minHeight: 600,
            webPreferences: {
                nodeIntegration: true,
                contextIsolation: false,
                enableRemoteModule: true
            },
            icon: path.join(__dirname, '../assets/icon.png'), // 可选图标
            title: '呈尚策划小程序数据采集',
            show: false, // 窗口准备好后再显示
            autoHideMenuBar: true, // 自动隐藏菜单栏
            menuBarVisible: false // 隐藏菜单栏
        };
        
        // 创建浏览器窗口
        this.mainWindow = new BrowserWindow(windowConfig);
        
        // 移除菜单栏
        this.mainWindow.setMenuBarVisibility(false);
        this.mainWindow.setAutoHideMenuBar(true);
        
        // 加载页面
        const indexPath = path.join(__dirname, 'index.html');
        this.mainWindow.loadFile(indexPath);
        
        // 窗口准备好后显示
        this.mainWindow.once('ready-to-show', () => {
            this.mainWindow.show();
            
            // 开发模式下打开开发者工具
            if (process.env.NODE_ENV === 'development') {
                this.mainWindow.webContents.openDevTools();
            }
        });
        
        // 窗口关闭事件
        this.mainWindow.on('closed', () => {
            this.mainWindow = null;
        });
        
        // 阻止导航到外部链接
        this.mainWindow.webContents.on('will-navigate', (event, navigationUrl) => {
            const parsedUrl = new URL(navigationUrl);
            
            if (parsedUrl.origin !== 'file://') {
                event.preventDefault();
                shell.openExternal(navigationUrl);
            }
        });
        
        console.log('主窗口创建完成');
    }
    
    startPythonService() {
        try {
            console.log('启动Python后端服务...');
            
            // 确定Python可执行文件路径
            let pythonExecutable;
            
            // 检查是否在开发环境中
            const isDev = process.env.NODE_ENV === 'development' || !app.isPackaged;
            
            if (isDev) {
                // 开发环境：使用Python脚本
                pythonExecutable = 'python';
                const pythonScript = path.join(__dirname, '../python/main.py');
                
                if (!fs.existsSync(pythonScript)) {
                    console.error('Python脚本不存在:', pythonScript);
                    this.showErrorDialog('Python脚本不存在', '请确保项目文件完整');
                    return;
                }
                
                this.pythonProcess = spawn(pythonExecutable, [pythonScript, '--mode', 'server'], {
                    cwd: path.join(__dirname, '../../'),
                    stdio: ['pipe', 'pipe', 'pipe']
                });
            } else {
                // 生产环境：使用打包的可执行文件
                pythonExecutable = path.join(process.resourcesPath, '../python_backend.exe');
                
                // 如果在app.asar中，需要向上查找
                if (!fs.existsSync(pythonExecutable)) {
                    pythonExecutable = path.join(process.resourcesPath, '../../python_backend.exe');
                }
                
                // 最后尝试在应用目录中查找
                if (!fs.existsSync(pythonExecutable)) {
                    pythonExecutable = path.join(path.dirname(process.execPath), 'python_backend.exe');
                }
                
                if (!fs.existsSync(pythonExecutable)) {
                    console.error('Python可执行文件不存在:', pythonExecutable);
                    this.showErrorDialog('Python后端不存在', '请确保python_backend.exe文件在应用目录中');
                    return;
                }
                
                console.log('使用Python可执行文件:', pythonExecutable);
                this.pythonProcess = spawn(pythonExecutable, ['--mode', 'server'], {
                    stdio: ['pipe', 'pipe', 'pipe']
                });
            }
            
            // Python进程输出处理
            this.pythonProcess.stdout.on('data', (data) => {
                console.log('Python输出:', data.toString());
            });
            
            this.pythonProcess.stderr.on('data', (data) => {
                console.error('Python错误:', data.toString());
            });
            
            // Python进程退出处理
            this.pythonProcess.on('close', (code) => {
                console.log(`Python进程退出，代码: ${code}`);
                
                if (code !== 0 && !this.isQuitting) {
                    this.showErrorDialog(
                        'Python服务异常退出',
                        `退出代码: ${code}\n请检查Python环境和依赖包`
                    );
                }
            });
            
            this.pythonProcess.on('error', (error) => {
                console.error('Python进程启动失败:', error);
                this.showErrorDialog(
                    'Python服务启动失败',
                    '请确保已安装Python并配置了环境变量'
                );
            });
            
            console.log('Python服务启动命令已执行');
            
        } catch (error) {
            console.error('启动Python服务时出错:', error);
            this.showErrorDialog('服务启动失败', error.message);
        }
    }
    
    setupIpcHandlers() {
        // 获取应用信息
        ipcMain.handle('get-app-info', () => {
            return {
                version: app.getVersion(),
                name: app.getName(),
                platform: process.platform,
                electronVersion: process.versions.electron,
                nodeVersion: process.versions.node
            };
        });
        
        // 选择文件夹
        ipcMain.handle('select-folder', async () => {
            const result = await dialog.showOpenDialog(this.mainWindow, {
                properties: ['openDirectory'],
                title: '选择输出文件夹'
            });
            
            if (!result.canceled && result.filePaths.length > 0) {
                return result.filePaths[0];
            }
            return null;
        });
        
        // 打开文件夹
        ipcMain.handle('open-folder', async (event, folderPath) => {
            try {
                if (fs.existsSync(folderPath)) {
                    shell.openPath(folderPath);
                    return true;
                } else {
                    return false;
                }
            } catch (error) {
                console.error('打开文件夹失败:', error);
                return false;
            }
        });
        
        // 显示消息框
        ipcMain.handle('show-message', async (event, options) => {
            const result = await dialog.showMessageBox(this.mainWindow, options);
            return result;
        });
        
        // 重启应用
        ipcMain.handle('restart-app', () => {
            this.cleanup();
            app.relaunch();
            app.exit();
        });
        
        // 退出应用
        ipcMain.handle('quit-app', () => {
            this.cleanup();
            app.quit();
        });
        
        console.log('IPC处理器设置完成');
    }
    
    showErrorDialog(title, message) {
        if (this.mainWindow) {
            dialog.showErrorBox(title, message);
        } else {
            console.error(`${title}: ${message}`);
        }
    }
    
    cleanup() {
        console.log('开始清理资源...');
        
        // 终止Python进程
        if (this.pythonProcess && !this.pythonProcess.killed) {
            console.log('终止Python进程');
            
            // 尝试优雅关闭
            this.pythonProcess.kill('SIGTERM');
            
            // 5秒后强制杀死
            setTimeout(() => {
                if (!this.pythonProcess.killed) {
                    console.log('强制终止Python进程');
                    this.pythonProcess.kill('SIGKILL');
                }
            }, 5000);
        }
        
        console.log('资源清理完成');
    }
}

// 创建并启动主进程
const mainProcess = new MainProcess();

// 导出主进程实例（用于调试）
module.exports = mainProcess;