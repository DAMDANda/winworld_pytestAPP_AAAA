import os
import pyttsx3
from gtts import gTTS
import pygame
import time

def init_pygame():
    """初始化pygame用于播放音频"""
    pygame.mixer.init()

def play_audio(file_path):
    """使用pygame播放音频文件"""
    try:
        pygame.mixer.music.load(file_path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
        print(f"音频播放完成：{os.path.basename(file_path)}")
    except Exception as e:
        print(f"播放音频失败：{e}")

# 创建测试文件夹
test_folder = "AI 朗读音频测试"
if not os.path.exists(test_folder):
    os.makedirs(test_folder)

def test_pyttsx3(text, filename):
    """使用pyttsx3进行离线文本转语音"""
    print(f"\n--- 使用pyttsx3生成音频：{filename} ---")
    try:
        engine = pyttsx3.init()
        
        # 获取可用语音
        voices = engine.getProperty('voices')
        print(f"可用语音数量：{len(voices)}")
        # 选择中文语音
        for voice in voices:
            if 'zh' in voice.id.lower():
                engine.setProperty('voice', voice.id)
                print(f"已选择语音：{voice.name}")
                break
        
        # 设置属性
        engine.setProperty('rate', 150)  # 语速
        engine.setProperty('volume', 0.8)  # 音量
        
        # 保存音频文件
        output_path = os.path.join(test_folder, filename)
        engine.save_to_file(text, output_path)
        engine.runAndWait()
        
        # 检查文件是否生成成功
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            print(f"✓ pyttsx3音频已成功保存到：{output_path}")
            return output_path
        else:
            print(f"✗ pyttsx3音频生成失败，文件大小为0")
            return None
    except Exception as e:
        print(f"✗ pyttsx3生成失败：{e}")
        return None

def test_gtts(text, filename, lang='zh-cn'):
    """使用gTTS进行在线文本转语音"""
    print(f"\n--- 使用gTTS生成音频：{filename} ---")
    try:
        tts = gTTS(text=text, lang=lang, slow=False)
        
        # 保存音频文件
        output_path = os.path.join(test_folder, filename)
        tts.save(output_path)
        
        # 检查文件是否生成成功
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            print(f"✓ gTTS音频已成功保存到：{output_path}")
            return output_path
        else:
            print(f"✗ gTTS音频生成失败，文件大小为0")
            return None
    except Exception as e:
        print(f"✗ gTTS生成失败：{e}")
        return None

def test_edge_tts(text, filename):
    """使用edge-tts进行在线文本转语音（备选方案）"""
    print(f"\n--- 使用edge-tts生成音频：{filename} ---")
    try:
        # 检查edge-tts是否安装
        import subprocess
        result = subprocess.run(['pip', 'list'], capture_output=True, text=True)
        if 'edge-tts' not in result.stdout:
            print("正在安装edge-tts...")
            subprocess.run(['pip', 'install', 'edge-tts'], check=True)
        
        # 使用edge-tts生成音频
        output_path = os.path.join(test_folder, filename)
        cmd = [
            'edge-tts',
            '--text', text,
            '--voice', 'zh-CN-YunxiNeural',
            '--write-media', output_path
        ]
        subprocess.run(cmd, check=True)
        
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            print(f"✓ edge-tts音频已成功保存到：{output_path}")
            return output_path
        else:
            print(f"✗ edge-tts音频生成失败，文件大小为0")
            return None
    except Exception as e:
        print(f"✗ edge-tts生成失败：{e}")
        return None

if __name__ == "__main__":
    # 测试文本
    test_text = "这是一个AI朗读音频测试，用于测试不同TTS引擎的效果。"
    
    # 初始化pygame
    init_pygame()
    
    # 生成音频文件
    pyttsx3_path = test_pyttsx3(test_text, "pyttsx3_test.mp3")
    gtts_path = test_gtts(test_text, "gtts_test.mp3")
    edge_tts_path = test_edge_tts(test_text, "edge_tts_test.mp3")
    
    # 播放生成的音频（如果成功生成）
    print("\n--- 开始播放音频测试 ---")
    if pyttsx3_path:
        play_audio(pyttsx3_path)
    
    if gtts_path:
        play_audio(gtts_path)
    
    if edge_tts_path:
        play_audio(edge_tts_path)
    
    # 显示生成的文件列表
    print("\n--- 生成的音频文件列表 ---")
    for file in os.listdir(test_folder):
        file_path = os.path.join(test_folder, file)
        size_kb = os.path.getsize(file_path) / 1024
        print(f"{file} - {size_kb:.2f} KB")
    
    print("\n所有音频测试完成！")