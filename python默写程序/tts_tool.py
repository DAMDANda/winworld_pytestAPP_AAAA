import os
import pyttsx3
import time

def create_output_folder():
    """创建输出文件夹"""
    output_folder = "AI 朗读音频测试"
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
    return output_folder

class TTSTool:
    """TTS工具类，用于生成和播放语音"""
    
    def __init__(self):
        self.engine = pyttsx3.init()
        self.output_folder = create_output_folder()
        self.available_voices = self._get_available_voices()
    
    def _get_available_voices(self):
        """获取可用的语音列表"""
        voices = self.engine.getProperty('voices')
        voice_list = []
        for i, voice in enumerate(voices):
            voice_info = {
                "id": i,
                "name": voice.name,
                "id_string": voice.id
            }
            voice_list.append(voice_info)
        return voice_list
    
    def list_voices(self):
        """列出所有可用语音"""
        print("\n=== 可用语音列表 ===")
        for voice in self.available_voices:
            print(f"[{voice['id']}] {voice['name']} ({voice['id_string']})")
    
    def set_voice(self, voice_id):
        """设置语音"""
        if 0 <= voice_id < len(self.available_voices):
            voice = self.available_voices[voice_id]
            self.engine.setProperty('voice', voice['id_string'])
            print(f"\n已设置语音：{voice['name']}")
            return True
        else:
            print("\n错误：无效的语音ID")
            return False
    
    def set_rate(self, rate):
        """设置语速（100-300）"""
        if 100 <= rate <= 300:
            self.engine.setProperty('rate', rate)
            print(f"\n已设置语速：{rate}")
            return True
        else:
            print("\n错误：语速范围应在100-300之间")
            return False
    
    def set_volume(self, volume):
        """设置音量（0.0-1.0）"""
        if 0.0 <= volume <= 1.0:
            self.engine.setProperty('volume', volume)
            print(f"\n已设置音量：{volume:.1f}")
            return True
        else:
            print("\n错误：音量范围应在0.0-1.0之间")
            return False
    
    def speak(self, text):
        """实时播放语音"""
        print(f"\n=== 正在朗读 ===")
        print(f"内容：{text}")
        self.engine.say(text)
        self.engine.runAndWait()
        print("朗读完成")
    
    def save_to_file(self, text, filename):
        """将语音保存到文件"""
        output_path = os.path.join(self.output_folder, filename)
        print(f"\n=== 保存音频到文件 ===")
        print(f"内容：{text}")
        print(f"输出：{output_path}")
        
        self.engine.save_to_file(text, output_path)
        self.engine.runAndWait()
        
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            size_kb = os.path.getsize(output_path) / 1024
            print(f"✓ 成功保存！文件大小：{size_kb:.2f} KB")
            return output_path
        else:
            print("✗ 保存失败！")
            return None
    
    def batch_process(self, texts, prefix="audio_"):
        """批量处理文本列表"""
        print(f"\n=== 批量处理 {len(texts)} 条文本 ===")
        saved_files = []
        
        for i, text in enumerate(texts):
            filename = f"{prefix}{i+1:02d}.mp3"
            output_path = self.save_to_file(text, filename)
            if output_path:
                saved_files.append(output_path)
            # 避免连续生成导致的问题
            time.sleep(0.5)
        
        print(f"\n批量处理完成！成功生成 {len(saved_files)} 个文件")
        return saved_files
    
    def demo(self):
        """演示功能"""
        print("\n=== TTS工具演示 ===")
        
        # 列出可用语音
        self.list_voices()
        
        # 设置默认语音
        self.set_voice(0)
        
        # 设置参数
        self.set_rate(150)
        self.set_volume(0.8)
        
        # 测试文本
        test_texts = [
            "这是第一个测试句子，用于演示TTS工具的基本功能。",
            "Python是一种功能强大的编程语言，广泛应用于人工智能领域。",
            "AI朗读技术可以帮助视障人士，也可以用于有声书制作。"
        ]
        
        # 实时朗读
        self.speak("欢迎使用AI朗读工具，这是实时朗读功能演示。")
        
        # 批量生成音频
        self.batch_process(test_texts)
        
        # 显示生成的文件
        print(f"\n=== 生成的文件列表 ===")
        for file in os.listdir(self.output_folder):
            if file.endswith('.mp3'):
                file_path = os.path.join(self.output_folder, file)
                size_kb = os.path.getsize(file_path) / 1024
                print(f"- {file} ({size_kb:.2f} KB)")

def main():
    """主函数"""
    print("\n" + "="*50)
    print("         AI 朗读音频测试工具")
    print("="*50)
    
    tts_tool = TTSTool()
    
    # 运行演示
    tts_tool.demo()
    
    print(f"\n" + "="*50)
    print("演示完成！所有音频文件已保存到：")
    print(tts_tool.output_folder)
    print("="*50)

if __name__ == "__main__":
    main()