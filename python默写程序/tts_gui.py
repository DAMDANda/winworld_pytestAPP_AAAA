import os
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import pyttsx3
import time
import threading

def create_output_folder():
    """创建输出文件夹"""
    output_folder = "AI 朗读音频测试"
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
    return output_folder

class TTSGUI:
    """TTS图形界面类"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("AI朗读音频工具 - 本地版")
        self.root.geometry("800x600")
        self.root.resizable(True, True)
        
        # 初始化本地TTS引擎 (pyttsx3 - 完全离线)
        self.engine = pyttsx3.init()
        self.output_folder = create_output_folder()
        self.available_voices = self._get_available_voices()
        
        # 当前状态
        self.is_speaking = False
        
        # 创建GUI组件
        self.create_widgets()
        
        # 设置默认值
        self.set_default_values()
    
    def _get_available_voices(self):
        """获取可用的语音列表"""
        voices = self.engine.getProperty('voices')
        voice_list = []
        for voice in voices:
            voice_info = {
                "name": voice.name,
                "id_string": voice.id
            }
            voice_list.append(voice_info)
        return voice_list
    
    def create_widgets(self):
        """创建所有GUI组件"""
        # 创建主框架
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # ========== 文本输入区域 ==========
        text_frame = ttk.LabelFrame(main_frame, text="文本输入", padding="10")
        text_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))
        
        self.text_input = scrolledtext.ScrolledText(
            text_frame, 
            wrap=tk.WORD, 
            width=80, 
            height=10,
            font=(
                "SimSun", 12
            )
        )
        self.text_input.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # 快捷文本按钮
        quick_text_frame = ttk.Frame(text_frame)
        quick_text_frame.pack(fill=tk.X, pady=(5, 0))
        
        ttk.Button(quick_text_frame, text="示例文本1", command=lambda: self.set_sample_text(1)).pack(side=tk.LEFT, padx=5)
        ttk.Button(quick_text_frame, text="示例文本2", command=lambda: self.set_sample_text(2)).pack(side=tk.LEFT, padx=5)
        ttk.Button(quick_text_frame, text="清空", command=self.clear_text).pack(side=tk.RIGHT, padx=5)
        
        # ========== 参数设置区域 ==========
        param_frame = ttk.LabelFrame(main_frame, text="参数设置", padding="10")
        param_frame.pack(fill=tk.X, pady=(0, 15))
        
        # 语音选择
        voice_frame = ttk.Frame(param_frame)
        voice_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(voice_frame, text="语音选择：", width=10).pack(side=tk.LEFT)
        self.voice_var = tk.StringVar()
        voice_names = [voice["name"] for voice in self.available_voices]
        self.voice_combo = ttk.Combobox(
            voice_frame, 
            textvariable=self.voice_var, 
            values=voice_names,
            state="readonly",
            width=40
        )
        self.voice_combo.pack(side=tk.LEFT, padx=5)
        self.voice_combo.bind("<<ComboboxSelected>>", self.on_voice_selected)
        
        # 语速调节
        rate_frame = ttk.Frame(param_frame)
        rate_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(rate_frame, text="语速：", width=10).pack(side=tk.LEFT)
        self.rate_var = tk.IntVar(value=150)
        self.rate_scale = ttk.Scale(
            rate_frame, 
            from_=100, 
            to=300, 
            variable=self.rate_var,
            orient=tk.HORIZONTAL,
            command=self.on_rate_changed
        )
        self.rate_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.rate_label = ttk.Label(rate_frame, text="150", width=5)
        self.rate_label.pack(side=tk.LEFT)
        
        # 音量调节
        volume_frame = ttk.Frame(param_frame)
        volume_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(volume_frame, text="音量：", width=10).pack(side=tk.LEFT)
        self.volume_var = tk.DoubleVar(value=0.8)
        self.volume_scale = ttk.Scale(
            volume_frame, 
            from_=0.0, 
            to=1.0, 
            variable=self.volume_var,
            orient=tk.HORIZONTAL,
            command=self.on_volume_changed
        )
        self.volume_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.volume_label = ttk.Label(volume_frame, text="0.8", width=5)
        self.volume_label.pack(side=tk.LEFT)
        
        # ========== 控制按钮区域 ==========
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=(0, 15))
        
        self.speak_btn = ttk.Button(
            button_frame, 
            text="🔊 开始朗读", 
            command=self.toggle_speak,
            style="Accent.TButton"
        )
        self.speak_btn.pack(side=tk.LEFT, padx=5)
        
        self.save_btn = ttk.Button(
            button_frame, 
            text="💾 保存音频", 
            command=self.save_audio
        )
        self.save_btn.pack(side=tk.LEFT, padx=5)
        
        self.batch_btn = ttk.Button(
            button_frame, 
            text="📋 批量生成", 
            command=self.batch_generate
        )
        self.batch_btn.pack(side=tk.LEFT, padx=5)
        
        self.refresh_btn = ttk.Button(
            button_frame, 
            text="🔄 刷新文件列表", 
            command=self.refresh_file_list
        )
        self.refresh_btn.pack(side=tk.RIGHT, padx=5)
        
        # ========== 本地版提示区域 ==========
        local_frame = ttk.Frame(main_frame, padding="10", style="Local.TFrame")
        local_frame.pack(fill=tk.X, pady=(0, 15))
        
        local_label = ttk.Label(
            local_frame, 
            text="✅ 本地版 - 完全离线运行，无需网络连接",
            font=(
                "SimHei", 10, "bold"
            ),
            foreground="green"
        )
        local_label.pack(anchor=tk.CENTER)
        
        # ========== 状态显示区域 ==========
        status_frame = ttk.Frame(main_frame)
        status_frame.pack(fill=tk.X, pady=(0, 15))
        
        ttk.Label(status_frame, text="状态：").pack(side=tk.LEFT)
        self.status_var = tk.StringVar(value="就绪")
        self.status_label = ttk.Label(status_frame, textvariable=self.status_var, foreground="green")
        self.status_label.pack(side=tk.LEFT, padx=5)
        
        # ========== 生成文件列表区域 ==========
        file_frame = ttk.LabelFrame(main_frame, text="生成的音频文件", padding="10")
        file_frame.pack(fill=tk.BOTH, expand=True)
        
        # 文件列表
        self.file_tree = ttk.Treeview(
            file_frame, 
            columns=("name", "size", "date"), 
            show="headings",
            height=10
        )
        
        # 配置列
        self.file_tree.heading("name", text="文件名", anchor=tk.W)
        self.file_tree.heading("size", text="大小", anchor=tk.CENTER)
        self.file_tree.heading("date", text="创建时间", anchor=tk.CENTER)
        
        self.file_tree.column("name", width=300, anchor=tk.W)
        self.file_tree.column("size", width=100, anchor=tk.CENTER)
        self.file_tree.column("date", width=150, anchor=tk.CENTER)
        
        # 滚动条
        file_scrollbar = ttk.Scrollbar(file_frame, orient=tk.VERTICAL, command=self.file_tree.yview)
        self.file_tree.configure(yscrollcommand=file_scrollbar.set)
        
        # 布局
        self.file_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        file_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 右键菜单
        self.file_tree.bind("<Button-3>", self.show_file_menu)
        self.file_menu = tk.Menu(self.root, tearoff=0)
        self.file_menu.add_command(label="播放", command=self.play_selected_file)
        self.file_menu.add_command(label="打开文件夹", command=self.open_output_folder)
        self.file_menu.add_command(label="删除", command=self.delete_selected_file)
        
        # 刷新文件列表
        self.refresh_file_list()
    
    def set_default_values(self):
        """设置默认值"""
        # 设置默认语音
        if self.available_voices:
            self.voice_var.set(self.available_voices[0]["name"])
            self.engine.setProperty('voice', self.available_voices[0]["id_string"])
        
        # 设置默认参数
        self.engine.setProperty('rate', 150)
        self.engine.setProperty('volume', 0.8)
        
        # 设置示例文本
        self.set_sample_text(1)
    
    def set_sample_text(self, sample_id):
        """设置示例文本"""
        sample_texts = {
            1: "这是一个AI朗读音频测试，用于演示TTS工具的基本功能。Python是一种功能强大的编程语言，广泛应用于人工智能领域。",
            2: "AI朗读技术可以帮助视障人士，也可以用于有声书制作。通过调整语速和音量，可以获得不同的朗读效果。"
        }
        
        self.text_input.delete(1.0, tk.END)
        self.text_input.insert(tk.END, sample_texts.get(sample_id, ""))
    
    def clear_text(self):
        """清空文本输入"""
        self.text_input.delete(1.0, tk.END)
    
    def on_voice_selected(self, event):
        """当选择语音时触发"""
        selected_voice = self.voice_var.get()
        for voice in self.available_voices:
            if voice["name"] == selected_voice:
                self.engine.setProperty('voice', voice["id_string"])
                self.update_status(f"已切换到语音：{selected_voice}")
                break
    
    def on_rate_changed(self, value):
        """当语速改变时触发"""
        rate = int(float(value))
        self.rate_label.config(text=str(rate))
        self.engine.setProperty('rate', rate)
    
    def on_volume_changed(self, value):
        """当音量改变时触发"""
        volume = round(float(value), 1)
        self.volume_label.config(text=str(volume))
        self.engine.setProperty('volume', volume)
    
    def toggle_speak(self):
        """切换朗读状态"""
        if self.is_speaking:
            self.stop_speaking()
        else:
            self.start_speaking()
    
    def start_speaking(self):
        """开始朗读"""
        text = self.text_input.get(1.0, tk.END).strip()
        if not text:
            messagebox.showwarning("警告", "请输入要朗读的文本！")
            return
        
        self.is_speaking = True
        self.speak_btn.config(text="⏹️ 停止朗读")
        self.update_status("正在朗读...")
        
        # 使用线程避免UI冻结
        speak_thread = threading.Thread(target=self._speak_thread, args=(text,))
        speak_thread.daemon = True
        speak_thread.start()
    
    def _speak_thread(self, text):
        """朗读线程"""
        try:
            self.engine.say(text)
            self.engine.runAndWait()
        except Exception as e:
            self.update_status(f"朗读失败：{str(e)}", "red")
        finally:
            self.is_speaking = False
            self.root.after(0, lambda: self.speak_btn.config(text="🔊 开始朗读"))
            self.root.after(0, lambda: self.update_status("就绪"))
    
    def stop_speaking(self):
        """停止朗读"""
        self.engine.stop()
        self.is_speaking = False
        self.speak_btn.config(text="🔊 开始朗读")
        self.update_status("朗读已停止")
    
    def save_audio(self):
        """保存音频文件"""
        text = self.text_input.get(1.0, tk.END).strip()
        if not text:
            messagebox.showwarning("警告", "请输入要转换的文本！")
            return
        
        # 获取文件名
        default_filename = f"audio_{time.strftime('%Y%m%d_%H%M%S')}.mp3"
        filename = filedialog.asksaveasfilename(
            initialdir=self.output_folder,
            initialfile=default_filename,
            defaultextension=".mp3",
            filetypes=[("MP3音频文件", "*.mp3"), ("所有文件", "*.*")]
        )
        
        if filename:
            self.update_status("正在生成音频文件...")
            
            # 使用线程避免UI冻结
            save_thread = threading.Thread(target=self._save_audio_thread, args=(text, filename))
            save_thread.daemon = True
            save_thread.start()
    
    def _save_audio_thread(self, text, filename):
        """保存音频线程"""
        try:
            self.engine.save_to_file(text, filename)
            self.engine.runAndWait()
            self.update_status(f"音频文件已保存：{os.path.basename(filename)}")
            self.root.after(0, self.refresh_file_list)
        except Exception as e:
            self.update_status(f"保存失败：{str(e)}", "red")
    
    def batch_generate(self):
        """批量生成音频"""
        text = self.text_input.get(1.0, tk.END).strip()
        if not text:
            messagebox.showwarning("警告", "请输入要批量生成的文本！")
            return
        
        # 按换行分割文本
        texts = [t.strip() for t in text.split('\n') if t.strip()]
        if len(texts) < 2:
            messagebox.showwarning("警告", "请输入多行文本进行批量生成！")
            return
        
        self.update_status(f"开始批量生成 {len(texts)} 个音频文件...")
        
        # 使用线程避免UI冻结
        batch_thread = threading.Thread(target=self._batch_generate_thread, args=(texts,))
        batch_thread.daemon = True
        batch_thread.start()
    
    def _batch_generate_thread(self, texts):
        """批量生成线程"""
        success_count = 0
        for i, text in enumerate(texts):
            try:
                filename = os.path.join(self.output_folder, f"batch_{i+1:03d}.mp3")
                self.engine.save_to_file(text, filename)
                self.engine.runAndWait()
                success_count += 1
                self.update_status(f"正在生成 {i+1}/{len(texts)}...")
                time.sleep(0.3)  # 避免连续生成导致问题
            except Exception as e:
                self.update_status(f"生成第 {i+1} 个文件失败：{str(e)}", "red")
        
        self.update_status(f"批量生成完成！成功 {success_count}/{len(texts)} 个文件")
        self.root.after(0, self.refresh_file_list)
    
    def refresh_file_list(self):
        """刷新生成的文件列表"""
        # 清空现有列表
        for item in self.file_tree.get_children():
            self.file_tree.delete(item)
        
        # 获取所有mp3文件
        try:
            files = []
            for file in os.listdir(self.output_folder):
                if file.endswith('.mp3'):
                    file_path = os.path.join(self.output_folder, file)
                    stat = os.stat(file_path)
                    files.append({
                        "name": file,
                        "path": file_path,
                        "size": stat.st_size,
                        "mtime": stat.st_mtime
                    })
            
            # 按修改时间排序
            files.sort(key=lambda x: x["mtime"], reverse=True)
            
            # 添加到列表
            for file in files:
                size_str = self._format_size(file["size"])
                date_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(file["mtime"]))
                self.file_tree.insert("", tk.END, values=(file["name"], size_str, date_str), tags=(file["path"],))
        except Exception as e:
            self.update_status(f"刷新文件列表失败：{str(e)}", "red")
    
    def _format_size(self, size_bytes):
        """格式化文件大小"""
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        else:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
    
    def show_file_menu(self, event):
        """显示文件右键菜单"""
        item = self.file_tree.identify_row(event.y)
        if item:
            self.file_tree.selection_set(item)
            self.file_menu.post(event.x_root, event.y_root)
    
    def play_selected_file(self):
        """播放选中的文件"""
        selected_items = self.file_tree.selection()
        if not selected_items:
            return
        
        item = selected_items[0]
        tags = self.file_tree.item(item, "tags")
        if tags:
            file_path = tags[0]
            self.update_status(f"正在播放：{os.path.basename(file_path)}")
            
            # 使用默认播放器打开文件
            try:
                os.startfile(file_path)  # Windows
            except Exception as e:
                self.update_status(f"播放失败：{str(e)}", "red")
    
    def open_output_folder(self):
        """打开输出文件夹"""
        try:
            os.startfile(self.output_folder)  # Windows
        except Exception as e:
            self.update_status(f"打开文件夹失败：{str(e)}", "red")
    
    def delete_selected_file(self):
        """删除选中的文件"""
        selected_items = self.file_tree.selection()
        if not selected_items:
            return
        
        item = selected_items[0]
        tags = self.file_tree.item(item, "tags")
        if tags:
            file_path = tags[0]
            filename = os.path.basename(file_path)
            
            if messagebox.askyesno("确认删除", f"确定要删除文件 '{filename}' 吗？"):
                try:
                    os.remove(file_path)
                    self.file_tree.delete(item)
                    self.update_status(f"已删除文件：{filename}")
                except Exception as e:
                    self.update_status(f"删除失败：{str(e)}", "red")
    
    def update_status(self, message, color="green"):
        """更新状态显示"""
        self.status_var.set(message)
        self.status_label.config(foreground=color)
        # 输出到控制台
        print(f"[{time.strftime('%H:%M:%S')}] {message}")

if __name__ == "__main__":
    # 创建主窗口
    root = tk.Tk()
    
    # 设置主题和样式
    style = ttk.Style()
    
    # 强调按钮样式
    style.configure(
        "Accent.TButton",
        font=(
            "SimHei", 10, "bold"
        )
    )
    
    # 本地版提示框样式
    style.configure(
        "Local.TFrame",
        background="#f0fff0",
        borderwidth=2,
        relief="groove"
    )
    
    # 创建应用实例
    app = TTSGUI(root)
    
    # 启动主循环
    root.mainloop()