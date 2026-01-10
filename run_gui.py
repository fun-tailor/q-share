##!/usr/bin/env python3
"""
FastAPI IM Share - 整合版（GUI + 服务器）
"""
from io import StringIO
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import multiprocessing
import threading
import webbrowser
import os
import sys
import time
import socket
import logging
from datetime import datetime
from typing import Optional
import warnings

# 忽略一些警告
warnings.filterwarnings("ignore")

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 尝试导入必要的模块
try:
    import uvicorn
    from fastapi import FastAPI
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)



class QueueStdout(StringIO):
    """将 stdout 重定向到队列的类"""
    def __init__(self, queue, original_stdout):
        super().__init__()
        self.queue = queue
        self.original_stdout = original_stdout
        
    def write(self, s):
        if s.strip():  # 只处理非空内容
            try:
                self.queue.put(f"[STDOUT] {s.strip()}")
                self.original_stdout.write(s)  # 同时保持原输出
            except Exception:
                pass
                
    def flush(self):
        self.original_stdout.flush()

# ============================================================================
# FastAPI 服务器部分
# ============================================================================


def run_fastapi_server(host: str = "0.0.0.0", port: int = 5000, 
                      reload: bool = False, queue: Optional[multiprocessing.Queue] = None):
    """
    运行 FastAPI 服务器
    queue: 用于将日志和 stdout 发送到 GUI 的队列
    """
    # 保存原始 stdout
    original_stdout = sys.stdout
    
    if queue:
        # 将当前进程的 stdout 重定向到队列
        sys.stdout = QueueStdout(queue, original_stdout)
    
    try:
        # 发送启动消息
        if queue:
            queue.put(f"[SYSTEM] FastAPI 服务器正在启动 (端口: {port})...")
            queue.put(f"[SYSTEM] 服务器地址: http://{host}:{port}")
            queue.put(f"[SYSTEM] API 文档: http://{host}:{port}/docs")
        
        uvicorn.run(
            "app.main:app",
            host=host,
            port=port,
            reload=reload,
            log_level="info",
            access_log=True
        )
        
    except Exception as e:
        error_msg = f"[ERROR] 服务器启动失败: {str(e)}"
        if queue:
            queue.put(error_msg)
        logger.error(error_msg)
        raise
    finally:
        # 恢复原始 stdout
        if queue:
            sys.stdout = original_stdout

# ============================================================================
# GUI 界面部分
# ============================================================================

class FastAPIAppGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("快传 FastAPI 文件传输服务")
        self.root.geometry("800x600")
        
        # 设置图标
        self.setup_icon()
        
        # 应用状态
        self.server_process = None
        self.is_running = False
        self.log_queue = multiprocessing.Queue()
        self.log_reader_thread = None
        self.log_content = ""
        
        # 设置样式
        self.setup_styles()
        
        # 创建界面
        self.create_widgets()
        
        # 检查端口状态
        self.check_port_status()
        
        # 启动日志读取线程
        self.start_log_reader()

    def setup_icon(self):
        """设置窗口图标"""
        try:
            # 尝试多种图标路径
            icon_paths = [
                os.path.join(self.get_app_base_path(), "static", "img", "logo.ico"),
                os.path.join(self.get_app_base_path(), "logo.ico"),
                "logo.ico"
            ]
            
            for icon_path in icon_paths:
                if os.path.exists(icon_path):
                    self.root.iconbitmap(icon_path)
                    break
        except Exception as e:
            logger.warning(f"无法设置图标: {e}")

    def get_app_base_path(self):
        """获取应用程序基础路径"""
        if getattr(sys, 'frozen', False):
            # 打包后的exe所在目录
            print('frozen')
            return os.path.dirname(sys.executable)
            
        else:
            # 开发环境：脚本所在目录
            return os.path.dirname(os.path.abspath(__file__))

    def setup_styles(self):
        """设置界面样式"""
        try:
            style = ttk.Style()
            style.theme_use('clam')
        except:
            pass
        
        # 配置颜色
        self.bg_color = "#f0f0f0"
        self.primary_color = "#4a6fa5"
        self.success_color = "#28a745"
        self.danger_color = "#dc3545"
        self.warning_color = "#ffc107"
        
        # 设置主窗口背景
        self.root.configure(bg=self.bg_color)

    def create_widgets(self):
        """创建界面组件"""
        # 创建主框架
        main_frame = tk.Frame(self.root, bg=self.bg_color)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 标题区域
        title_frame = tk.Frame(main_frame, bg=self.bg_color)
        title_frame.pack(fill=tk.X, pady=(0, 20))
        
        title_label = tk.Label(
            title_frame, 
            text="快传 FastAPI 文件传输服务", 
            font=("Arial", 18, "bold"),
            bg=self.bg_color,
            fg=self.primary_color
        )
        title_label.pack()
        
        subtitle_label = tk.Label(
            title_frame,
            text="简单快速，安全可靠的文件传输服务",
            font=("Arial", 10),
            bg=self.bg_color,
            fg="#666"
        )
        subtitle_label.pack()
        
        # 控制面板
        control_frame = tk.LabelFrame(
            main_frame, 
            text="服务控制", 
            font=("Arial", 11, "bold"),
            bg=self.bg_color,
            relief=tk.GROOVE,
            borderwidth=2
        )
        control_frame.pack(fill=tk.X, pady=(0, 20))
        
        # 端口设置
        port_frame = tk.Frame(control_frame, bg=self.bg_color)
        port_frame.pack(fill=tk.X, pady=10, padx=10)
        
        tk.Label(
            port_frame, 
            text="服务端口:", 
            bg=self.bg_color,
            font=("Arial", 10)
        ).pack(side=tk.LEFT, padx=(0, 10))
        
        self.port_var = tk.StringVar(value="5000")
        self.port_entry = tk.Entry(
            port_frame, 
            textvariable=self.port_var,
            width=10,
            font=("Arial", 10),
            validate='key',
            validatecommand=(self.root.register(self.validate_port), '%P')
        )
        self.port_entry.pack(side=tk.LEFT)
        
        # 状态指示器
        self.status_var = tk.StringVar(value="服务未运行")
        self.status_label = tk.Label(
            port_frame,
            textvariable=self.status_var,
            bg=self.bg_color,
            fg=self.danger_color,
            font=("Arial", 10, "bold")
        )
        self.status_label.pack(side=tk.RIGHT)
        
        # 按钮区域
        button_frame = tk.Frame(control_frame, bg=self.bg_color)
        button_frame.pack(fill=tk.X, pady=10, padx=10)
        
        # 启动按钮
        self.start_button = tk.Button(
            button_frame,
            text="▶ 启动服务",
            command=self.start_server,
            bg=self.success_color,
            fg="white",
            font=("Arial", 10, "bold"),
            padx=20,
            pady=8,
            cursor="hand2"
        )
        self.start_button.pack(side=tk.LEFT, padx=(0, 10))
        
        # 停止按钮
        self.stop_button = tk.Button(
            button_frame,
            text="■ 停止服务",
            command=self.stop_server,
            bg=self.danger_color,
            fg="white",
            font=("Arial", 10, "bold"),
            padx=20,
            pady=8,
            cursor="hand2",
            state=tk.DISABLED
        )
        self.stop_button.pack(side=tk.LEFT)
        
        # 重启按钮
        self.restart_button = tk.Button(
            button_frame,
            text="↻ 重启服务",
            command=self.restart_server,
            bg=self.warning_color,
            fg="white",
            font=("Arial", 10, "bold"),
            padx=20,
            pady=8,
            cursor="hand2",
            state=tk.DISABLED
        )
        self.restart_button.pack(side=tk.LEFT, padx=(10, 0))
        
        # 快速链接区域
        links_frame = tk.LabelFrame(
            main_frame, 
            text="快速访问", 
            font=("Arial", 11, "bold"),
            bg=self.bg_color,
            relief=tk.GROOVE,
            borderwidth=2
        )
        links_frame.pack(fill=tk.X, pady=(0, 20))
        
        links_container = tk.Frame(links_frame, bg=self.bg_color)
        links_container.pack(fill=tk.X, pady=10, padx=10)
        
        # 定义链接按钮
        links = [
            ("🌐 首页", "/"),
            ("📚 API文档", "/docs"),
            ("📖 重定向文档", "/redoc"),
            ("⚙️ 管理后台", "/admin"),
            ("❤️ 健康检查", "/health")
        ]
        
        for text, path in links:
            btn = tk.Button(
                links_container,
                text=text,
                command=lambda p=path: self.open_browser(p),
                bg=self.primary_color,
                fg="white",
                font=("Arial", 9),
                padx=15,
                pady=5,
                cursor="hand2"
            )
            btn.pack(side=tk.LEFT, padx=5)
        
        # 日志区域
        log_frame = tk.LabelFrame(
            main_frame, 
            text="服务日志", 
            font=("Arial", 11, "bold"),
            bg=self.bg_color,
            relief=tk.GROOVE,
            borderwidth=2
        )
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        # 日志工具栏
        log_toolbar = tk.Frame(log_frame, bg=self.bg_color)
        log_toolbar.pack(fill=tk.X, padx=10, pady=(10, 5))
        
        tk.Button(
            log_toolbar,
            text="清空日志",
            command=self.clear_log,
            bg="#6c757d",
            fg="white",
            font=("Arial", 9),
            padx=10,
            pady=3,
            cursor="hand2"
        ).pack(side=tk.LEFT)
        
        tk.Button(
            log_toolbar,
            text="保存日志",
            command=self.save_log,
            bg="#6c757d",
            fg="white",
            font=("Arial", 9),
            padx=10,
            pady=3,
            cursor="hand2"
        ).pack(side=tk.LEFT, padx=(10, 0))
        
        # 日志显示区域
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            wrap=tk.WORD,
            font=("Consolas", 9),
            bg="#1e1e1e",
            fg="#d4d4d4",
            insertbackground="white"
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        
        # 底部状态栏
        status_bar = tk.Frame(main_frame, bg="#333", height=25)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        
        self.bottom_status = tk.Label(
            status_bar,
            text="就绪",
            bg="#333",
            fg="#fff",
            font=("Arial", 9)
        )
        self.bottom_status.pack(side=tk.LEFT, padx=10)
        
        # 版本信息
        version_label = tk.Label(
            status_bar,
            text="v1.0.0",
            bg="#333",
            fg="#aaa",
            font=("Arial", 9)
        )
        version_label.pack(side=tk.RIGHT, padx=10)

    def validate_port(self, value):
        """验证端口输入"""
        if value == "":
            return True
        if value.isdigit():
            port = int(value)
            return 1 <= port <= 65535
        return False

    def log_message(self, message, level="INFO"):
        """添加日志消息到 GUI"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        if level == "ERROR":
            color = "#ff6b6b"
            prefix = "[ERROR]"
        elif level == "WARNING":
            color = "#ffd93d"
            prefix = "[WARN]"
        elif level == "SUCCESS":
            color = "#6bcf7f"
            prefix = "[OK]"
        else:
            color = "#4dabf7"
            prefix = "[INFO]"
            
        log_line = f"[{timestamp}] {prefix} {message}\n"
        
        # 在文本框中显示
        self.log_text.insert(tk.END, log_line)
        
        # 为不同级别的日志设置不同颜色
        start_index = self.log_text.index("end-1c linestart")
        end_index = self.log_text.index("end-1c")
        
        # 标记颜色
        tag_name = f"tag_{len(self.log_content)}"
        self.log_text.tag_add(tag_name, start_index, end_index)
        self.log_text.tag_config(tag_name, foreground=color)
        
        self.log_text.see(tk.END)
        
        # 保存到内存
        self.log_content += log_line
        
        # 更新状态栏
        self.bottom_status.config(text=f"最后更新: {timestamp}")

    def clear_log(self):
        """清空日志"""
        self.log_text.delete(1.0, tk.END)
        self.log_content = ""
        self.log_message("日志已清空", "INFO")

    def save_log(self):
        """保存日志到文件"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            log_filename = f"fastapi_app_{timestamp}.log"
            
            with open(log_filename, "w", encoding="utf-8") as f:
                f.write(self.log_content)
                
            self.log_message(f"日志已保存到: {log_filename}", "SUCCESS")
            messagebox.showinfo("保存成功", f"日志已保存到:\n{log_filename}")
        except Exception as e:
            self.log_message(f"保存日志失败: {str(e)}", "ERROR")
            messagebox.showerror("保存失败", f"保存日志失败:\n{str(e)}")

    def check_port_status(self):
        """检查端口占用情况"""
        try:
            port = int(self.port_var.get())
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex(('127.0.0.1', port))
            sock.close()
            
            if result == 0:
                self.log_message(f"端口 {port} 已被占用", "WARNING")
                return False
            else:
                self.log_message(f"端口 {port} 可用", "SUCCESS")
                return True
        except ValueError:
            self.log_message("端口号必须是数字", "ERROR")
            return False
        except Exception as e:
            self.log_message(f"检查端口时出错: {str(e)}", "ERROR")
            return False

    def start_log_reader(self):
        """启动日志读取线程"""
        self.log_reader_thread = threading.Thread(
            target=self.read_log_queue,
            daemon=True
        )
        self.log_reader_thread.start()

    def read_log_queue(self):
        """从队列读取日志消息"""
        while True:
            try:
                # 从队列获取消息（非阻塞）
                try:
                    message = self.log_queue.get_nowait()
                except:
                    time.sleep(0.1)
                    continue
                
                # 处理消息
                if message:
                    # 在 GUI 线程中更新显示
                    self.root.after(0, self.process_server_message, message)
            except Exception as e:
                logger.error(f"读取日志队列时出错: {e}")
                time.sleep(1)

    def process_server_message(self, message):
        """处理服务器消息"""
        message_lower = message.lower()
        
        if "error" in message_lower:
            self.log_message(message, "ERROR")
        elif "warning" in message_lower:
            self.log_message(message, "WARNING")
        elif "success" in message_lower or "启动成功" in message_lower:
            self.log_message(message, "SUCCESS")
        elif "uvicorn running" in message_lower:
            self.log_message("FastAPI 服务器启动成功！", "SUCCESS")
            self.status_var.set("服务运行中")
            self.status_label.config(fg=self.success_color)
            self.restart_button.config(state=tk.NORMAL)
        else:
            self.log_message(message, "INFO")

    def start_server(self):
        """启动 FastAPI 服务器"""
        if self.is_running:
            self.log_message("服务已在运行中", "WARNING")
            return
        
        # 检查端口
        if not self.check_port_status():
            response = messagebox.askyesno(
                "端口被占用", 
                f"端口 {self.port_var.get()} 已被占用。\n是否强制启动？（可能导致冲突）"
            )
            if not response:
                return
        
        try:
            port = int(self.port_var.get())
            
            # 检查 FastAPI 是否可用
            if not HAS_FASTAPI:
                self.log_message("错误: FastAPI/UVicorn 未安装", "ERROR")
                messagebox.showerror(
                    "依赖缺失",
                    "FastAPI 或 UVicorn 未安装。\n请使用以下命令安装:\n\npip install fastapi uvicorn"
                )
                return
            
            # 创建新的队列用于进程间通信
            self.log_queue = multiprocessing.Queue()
            
            # 启动服务器进程
            self.server_process = multiprocessing.Process(
                target=run_fastapi_server,
                args=("0.0.0.0", port, False, self.log_queue),
                daemon=True
            )
            
            self.server_process.start()
            self.is_running = True
            self.update_ui_state()
            
            self.log_message(f"正在启动 FastAPI 服务器 (端口: {port})...", "INFO")
            
            # 检查进程是否启动成功
            threading.Thread(
                target=self.check_process_status,
                daemon=True
            ).start()
            
        except Exception as e:
            self.log_message(f"启动服务器失败: {str(e)}", "ERROR")
            messagebox.showerror("启动失败", f"启动服务器失败:\n{str(e)}")
            self.is_running = False
            self.update_ui_state()

    def check_process_status(self):
        """检查进程状态"""
        time.sleep(2)  # 等待进程启动
        
        if self.server_process and self.server_process.is_alive():
            self.log_message("服务器进程已启动", "SUCCESS")
            self.root.after(1000, self.check_server_connection)
        else:
            self.log_message("服务器进程启动失败", "ERROR")
            self.is_running = False
            self.update_ui_state()

    def check_server_connection(self):
        """检查服务器连接状态"""
        try:
            port = int(self.port_var.get())
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex(('127.0.0.1', port))
            sock.close()
            
            if result == 0:
                self.log_message(f"服务器在端口 {port} 上运行正常", "SUCCESS")
            else:
                self.log_message(f"服务器未响应，可能启动失败", "WARNING")
        except:
            pass

    def stop_server(self):
        """停止服务器"""
        if not self.is_running or not self.server_process:
            return
        
        response = messagebox.askyesno("确认", "确定要停止服务器吗？")
        if not response:
            return
        
        try:
            self.log_message("正在停止服务器...", "INFO")
            
            # 终止进程
            self.server_process.terminate()
            
            # 等待进程结束
            try:
                self.server_process.join(timeout=5)
            except Exception:
                self.server_process.kill()
                self.log_message("服务器已强制停止", "WARNING")
            
            self.on_server_stopped()
            
        except Exception as e:
            self.log_message(f"停止服务器时出错: {str(e)}", "ERROR")

    def on_server_stopped(self):
        """服务器停止时的处理"""
        self.is_running = False
        self.update_ui_state()
        self.status_var.set("服务已停止")
        self.status_label.config(fg=self.danger_color)
        self.log_message("服务器已停止", "INFO")

    def restart_server(self):
        """重启服务器"""
        if self.is_running:
            self.stop_server()
            # 等待一小段时间再启动
            self.root.after(1500, self.start_server)
        else:
            self.start_server()

    def update_ui_state(self):
        """更新 UI 状态"""
        if self.is_running:
            self.start_button.config(state=tk.DISABLED, bg="#6c757d")
            self.stop_button.config(state=tk.NORMAL, bg=self.danger_color)
            self.port_entry.config(state="readonly")
        else:
            self.start_button.config(state=tk.NORMAL, bg=self.success_color)
            self.stop_button.config(state=tk.DISABLED, bg="#6c757d")
            self.restart_button.config(state=tk.DISABLED, bg="#6c757d")
            self.port_entry.config(state="normal")

    def open_browser(self, path):
        """在浏览器中打开链接"""
        if not self.is_running:
            messagebox.showwarning("服务未运行", "请先启动服务器")
            return
        
        try:
            port = self.port_var.get()
            url = f"http://localhost:{port}{path}"
            webbrowser.open(url)
            self.log_message(f"在浏览器中打开: {url}", "INFO")
        except Exception as e:
            self.log_message(f"打开浏览器失败: {str(e)}", "ERROR")

    def on_closing(self):
        """窗口关闭时的处理"""
        if self.is_running and self.server_process:
            response = messagebox.askyesnocancel(
                "确认退出", 
                "服务器正在运行中。\n\n停止服务器并退出？"
            )
            
            if response is None:  # 取消
                return
            elif response:  # 是，停止服务器
                try:
                    if self.server_process.is_alive():
                        self.server_process.terminate()
                        self.server_process.join(timeout=3)
                except:
                    pass
        
        # 清理队列
        try:
            while not self.log_queue.empty():
                self.log_queue.get_nowait()
        except:
            pass
        
        self.root.destroy()

# ============================================================================
# 主函数和入口点
# ============================================================================

def run_as_gui():
    """以 GUI 模式运行"""
    root = tk.Tk()
    app = FastAPIAppGUI(root)
    
    # 设置关闭事件处理
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    
    # 添加初始日志
    app.log_message("快传 FastAPI GUI 启动", "SUCCESS")
    app.log_message("等待用户操作...", "INFO")
    
    root.mainloop()


def main():
    """主函数，根据参数决定运行模式"""

    
    # # 添加 Windows 多进程支持
    # if sys.platform == "win32":
    #     multiprocessing.freeze_support()
    

    run_as_gui()

if __name__ == "__main__":
    main()