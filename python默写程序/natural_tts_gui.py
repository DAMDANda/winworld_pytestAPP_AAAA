import os
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox

def install_edge_tts():
    """安装edge-tts"""
    try:
        result = subprocess.run(
            ["python", "-m", "pip", "list"],
            capture_output=True,
            text=True,
            check=True
        )
        if "edge-tts" not in result.stdout:
            subprocess.run(
                ["python", "-m", "pip", "install", "edge-tts"],
                check=True
            )
        return True
    except Exception as e:
        messagebox.showerror("错误", f"安装edge-tts失败：{e}")
        return False

def get_english_voices():
    """获取可用的英文语音列表"""
    try:
        result = subprocess.run(
            ["edge-tts", "--list-voices"],
            capture_output=True,
            text=True,
            check=True
        )
        voices = []
        for line in result.stdout.splitlines():
            if "en-" in line and "Female" in line or "Male" in line:
                parts = line.strip().split()
                voice_id = parts[0]
                gender = parts[1]
                voices.append((voice_id, gender))
        return voices
    except Exception as e:
        messagebox.showerror("错误", f"获取语音列表失败：{e}")
        return []

class NaturalTTSGUI:
    """高质量TTS GUI应用"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("高质量英文TTS - 实时控制")
        self.root.geometry("900x700")
        self.root.resizable(True, True)
        
        # 初始化状态
        self.is_speaking = False
        self.voice_process = None
        self.english_voices = []
        self.output_folder = "AI 朗读音频测试"
        
        # 创建输出文件夹
        os.makedirs(self.output_folder, exist_ok=True)
        
        # 安装edge-tts
        if not install_edge_tts():
            self.root.destroy()
            return
        
        # 获取语音列表
        self.english_voices = get_english_voices()
        if not self.english_voices:
            messagebox.showerror("错误", "无法获取语音列表")
            self.root.destroy()
            return
        
        # 创建GUI组件
        self.create_widgets()
        
        # 设置默认值
        self.set_default_values()
    
    def create_widgets(self):
        """创建所有GUI组件"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # ========== 实时控制区域 ==========
        control_frame = ttk.LabelFrame(main_frame, text="实时朗读控制", padding="15")
        control_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))
        
        # 文本输入
        self.text_input = scrolledtext.ScrolledText(
            control_frame, 
            wrap=tk.WORD, 
            font=(
                "SimSun", 12
            ),
            height=12
        )
        self.text_input.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # 快捷文本按钮
        quick_text_frame = ttk.Frame(control_frame)
        quick_text_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Button(quick_text_frame, text="示例句子", command=self.set_sample_sentence).pack(side=tk.LEFT, padx=5)
        ttk.Button(quick_text_frame, text="清空", command=self.clear_text).pack(side=tk.RIGHT, padx=5)
        
        # 控制按钮
        button_frame = ttk.Frame(control_frame)
        button_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 开始/停止按钮
        self.speak_btn = ttk.Button(
            button_frame, 
            text="🔊 开始朗读", 
            command=self.toggle_speak,
            style="Accent.TButton",
            width=20
        )
        self.speak_btn.pack(side=tk.LEFT, padx=5)
        
        # 保存音频按钮
        self.save_btn = ttk.Button(
            button_frame, 
            text="💾 保存音频", 
            command=self.save_audio,
            width=15
        )
        self.save_btn.pack(side=tk.LEFT, padx=5)
        
        # 紧急停止按钮
        self.stop_all_btn = ttk.Button(
            button_frame, 
            text="⏹️ 停止所有", 
            command=self.stop_all,
            style="Danger.TButton",
            width=15
        )
        self.stop_all_btn.pack(side=tk.RIGHT, padx=5)
        
        # ========== 参数设置区域 ==========
        param_frame = ttk.LabelFrame(main_frame, text="参数设置", padding="15")
        param_frame.pack(fill=tk.X, pady=(0, 15))
        
        # 语音选择
        voice_frame = ttk.Frame(param_frame)
        voice_frame.pack(fill=tk.X, pady=8)
        
        ttk.Label(voice_frame, text="英文语音：", width=15).pack(side=tk.LEFT)
        self.voice_var = tk.StringVar()
        voice_options = [f"{voice[0]} ({voice[1]})" for voice in self.english_voices]
        self.voice_combo = ttk.Combobox(
            voice_frame, 
            textvariable=self.voice_var, 
            values=voice_options,
            state="readonly",
            width=40
        )
        self.voice_combo.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
        
        # 语速调节
        rate_frame = ttk.Frame(param_frame)
        rate_frame.pack(fill=tk.X, pady=8)
        
        ttk.Label(rate_frame, text="语速：", width=15).pack(side=tk.LEFT)
        self.rate_var = tk.IntVar(value=0)
        self.rate_scale = ttk.Scale(
            rate_frame, 
            from_=-50, 
            to=50, 
            variable=self.rate_var,
            orient=tk.HORIZONTAL,
            command=self.on_rate_changed
        )
        self.rate_scale.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
        self.rate_label = ttk.Label(rate_frame, text="正常", width=10)
        self.rate_label.pack(side=tk.LEFT)
        
        # 音量调节
        volume_frame = ttk.Frame(param_frame)
        volume_frame.pack(fill=tk.X, pady=8)
        
        ttk.Label(volume_frame, text="音量：", width=15).pack(side=tk.LEFT)
        self.volume_var = tk.IntVar(value=0)
        self.volume_scale = ttk.Scale(
            volume_frame, 
            from_=-30, 
            to=30, 
            variable=self.volume_var,
            orient=tk.HORIZONTAL,
            command=self.on_volume_changed
        )
        self.volume_scale.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
        self.volume_label = ttk.Label(volume_frame, text="正常", width=10)
        self.volume_label.pack(side=tk.LEFT)
        
        # ========== 状态显示 ==========
        status_frame = ttk.Frame(main_frame)
        status_frame.pack(fill=tk.X, pady=(0, 15))
        
        ttk.Label(status_frame, text="状态：").pack(side=tk.LEFT)
        self.status_var = tk.StringVar(value="就绪")
        self.status_label = ttk.Label(status_frame, textvariable=self.status_var, foreground="green", font=(
            "SimSun", 10, "bold"
        ))
        self.status_label.pack(side=tk.LEFT, padx=10)
        
        # ========== 输出文件列表 ==========
        file_frame = ttk.LabelFrame(main_frame, text="生成的音频文件", padding="15")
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
        
        self.file_tree.column("name", width=350, anchor=tk.W)
        self.file_tree.column("size", width=100, anchor=tk.CENTER)
        self.file_tree.column("date", width=150, anchor=tk.CENTER)
        
        # 滚动条
        file_scrollbar = ttk.Scrollbar(file_frame, orient=tk.VERTICAL, command=self.file_tree.yview)
        self.file_tree.configure(yscrollcommand=file_scrollbar.set)
        
        # 布局
        self.file_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        file_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 文件操作按钮
        file_op_frame = ttk.Frame(file_frame, padding="10")
        file_op_frame.pack(fill=tk.X)
        
        ttk.Button(file_op_frame, text="播放选中", command=self.play_selected_file).pack(side=tk.LEFT, padx=5)
        ttk.Button(file_op_frame, text="打开文件夹", command=self.open_output_folder).pack(side=tk.LEFT, padx=5)
        ttk.Button(file_op_frame, text="刷新列表", command=self.refresh_file_list).pack(side=tk.RIGHT, padx=5)
        
        # 右键菜单
        self.file_tree.bind("<Button-3>", self.show_file_menu)
        self.file_menu = tk.Menu(self.root, tearoff=0)
        self.file_menu.add_command(label="播放", command=self.play_selected_file)
        self.file_menu.add_command(label="删除", command=self.delete_selected_file)
        self.file_menu.add_separator()
        self.file_menu.add_command(label="打开所在文件夹", command=self.open_output_folder)
    
    def set_default_values(self):
        """设置默认值"""
        # 设置默认语音（美式英语女性）
        for i, voice in enumerate(self.english_voices):
            if voice[0] == "en-US-AriaNeural":
                self.voice_var.set(f"{voice[0]} ({voice[1]})")
                break
        else:
            # 如果没有找到，使用第一个
            if self.english_voices:
                voice = self.english_voices[0]
                self.voice_var.set(f"{voice[0]} ({voice[1]})")
        
        # 设置示例文本
        self.set_sample_sentence()
        
        # 刷新文件列表
        self.refresh_file_list()
    
    def set_sample_sentence(self):
        """设置示例句子"""
        sample_text = "This is a real-time English text-to-speech demonstration. You can type any text here and click the 'Start Speaking' button to hear it read aloud immediately."
        self.text_input.delete(1.0, tk.END)
        self.text_input.insert(tk.END, sample_text)
    
    def clear_text(self):
        """清空文本"""
        self.text_input.delete(1.0, tk.END)
    
    def get_selected_voice(self):
        """获取选中的语音ID"""
        selected = self.voice_var.get()
        if selected:
            return selected.split()[0]  # 获取语音ID部分
        return self.english_voices[0][0]  # 默认返回第一个
    
    def on_rate_changed(self, value):
        """语速变化处理"""
        rate = self.rate_var.get()
        if rate == 0:
            self.rate_label.config(text="正常")
        elif rate > 0:
            self.rate_label.config(text=f"快 {rate}%")
        else:
            self.rate_label.config(text=f"慢 {abs(rate)}%")
    
    def on_volume_changed(self, value):
        """音量变化处理"""
        volume = self.volume_var.get()
        if volume == 0:
            self.volume_label.config(text="正常")
        elif volume > 0:
            self.volume_label.config(text=f"大 {volume}%")
        else:
            self.volume_label.config(text=f"小 {abs(volume)}%")
    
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
        
        # 获取选中的语音
        voice_id = self.get_selected_voice()
        
        # 构建命令
        cmd = [
            "edge-tts",
            "--text", text,
            "--voice", voice_id
        ]
        
        # 添加语速和音量参数
        rate = self.rate_var.get()
        if rate != 0:
            cmd.extend(["--rate", f"{rate:+d}%"])
        
        volume = self.volume_var.get()
        if volume != 0:
            cmd.extend(["--volume", f"{volume:+d}%"])
        
        # 使用线程执行，避免阻塞UI
        threading.Thread(target=self._speak_thread, args=(cmd,), daemon=True).start()
    
    def _speak_thread(self, cmd):
        """朗读线程"""
        try:
            self.voice_process = subprocess.Popen(cmd)
            self.voice_process.wait()
        except Exception as e:
            self.update_status(f"朗读失败：{e}", "red")
        finally:
            self.is_speaking = False
            self.root.after(0, lambda: self.speak_btn.config(text="🔊 开始朗读"))
            self.root.after(0, lambda: self.update_status("就绪"))
    
    def stop_speaking(self):
        """停止朗读"""
        if self.voice_process:
            try:
                self.voice_process.terminate()
                self.voice_process.wait(timeout=1)
            except:
                self.voice_process.kill()
        
        self.is_speaking = False
        self.speak_btn.config(text="🔊 开始朗读")
        self.update_status("朗读已停止")
    
    def stop_all(self):
        """停止所有操作"""
        self.stop_speaking()
        self.update_status("所有操作已停止")
    
    def save_audio(self):
        """保存音频文件"""
        text = self.text_input.get(1.0, tk.END).strip()
        if not text:
            messagebox.showwarning("警告", "请输入要保存的文本！")
            return
        
        # 获取文件名
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_filename = f"tts_{timestamp}.mp3"
        
        filename = tk.filedialog.asksaveasfilename(
            initialdir=self.output_folder,
            initialfile=default_filename,
            defaultextension=".mp3",
            filetypes=[("MP3音频文件", "*.mp3"), ("所有文件", "*.*")]
        )
        
        if not filename:
            return
        
        self.update_status("正在生成音频文件...")
        
        # 获取选中的语音
        voice_id = self.get_selected_voice()
        
        # 构建命令
        cmd = [
            "edge-tts",
            "--text", text,
            "--voice", voice_id,
            "--write-media", filename
        ]
        
        # 添加语速和音量参数
        rate = self.rate_var.get()
        if rate != 0:
            cmd.extend(["--rate", f"{rate:+d}%"])
        
        volume = self.volume_var.get()
        if volume != 0:
            cmd.extend(["--volume", f"{volume:+d}%"])
        
        # 使用线程执行
        threading.Thread(target=self._save_audio_thread, args=(cmd, filename), daemon=True).start()
    
    def _save_audio_thread(self, cmd, filename):
        """保存音频线程"""
        try:
            subprocess.run(cmd, check=True)
            self.update_status(f"音频已保存：{os.path.basename(filename)}")
            self.root.after(0, self.refresh_file_list)
        except Exception as e:
            self.update_status(f"保存失败：{e}", "red")
    
    def refresh_file_list(self):
        """刷新文件列表"""
        # 清空现有列表
        for item in self.file_tree.get_children():
            self.file_tree.delete(item)
        
        # 获取所有MP3文件
        try:
            mp3_files = [f for f in os.listdir(self.output_folder) if f.endswith('.mp3')]
            mp3_files.sort(key=lambda x: os.path.getmtime(os.path.join(self.output_folder, x)), reverse=True)
            
            for file in mp3_files:
                file_path = os.path.join(self.output_folder, file)
                stat = os.stat(file_path)
                size = stat.st_size
                mtime = stat.st_mtime
                
                # 格式化大小
                if size < 1024:
                    size_str = f"{size} B"
                elif size < 1024 * 1024:
                    size_str = f"{size / 1024:.1f} KB"
                else:
                    size_str = f"{size / (1024 * 1024):.1f} MB"
                
                # 格式化时间
                date_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime))
                
                # 添加到列表
                self.file_tree.insert("", tk.END, values=(file, size_str, date_str), tags=(file_path,))
        except Exception as e:
            self.update_status(f"刷新文件列表失败：{e}", "red")
    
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
            
            try:
                os.startfile(file_path)  # Windows
            except Exception as e:
                self.update_status(f"播放失败：{e}", "red")
    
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
                    self.update_status(f"删除失败：{e}", "red")
    
    def open_output_folder(self):
        """打开输出文件夹"""
        try:
            os.startfile(self.output_folder)  # Windows
        except Exception as e:
            self.update_status(f"打开文件夹失败：{e}", "red")
    
    def update_status(self, message, color="green"):
        """更新状态显示"""
        self.status_var.set(message)
        self.status_label.config(foreground=color)

if __name__ == "__main__":
    root = tk.Tk()
    
    # 设置样式
    style = ttk.Style()
    style.configure(
        "Accent.TButton",
        font=(
            "SimHei", 11, "bold"
        )
    )
    
    style.configure(
        "Danger.TButton",
        font=(
            "SimHei", 11, "bold"
        )
    )
    
    # 运行应用
    app = NaturalTTSGUI(root)
    root.mainloop()