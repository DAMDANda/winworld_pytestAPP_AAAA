import os
import subprocess
import time

def create_test_folder():
    """创建测试文件夹"""
    test_folder = "AI 朗读音频测试"
    if not os.path.exists(test_folder):
        os.makedirs(test_folder)
    return test_folder

def install_edge_tts():
    """安装edge-tts"""
    print("检查edge-tts是否已安装...")
    try:
        result = subprocess.run(
            ["python", "-m", "pip", "list"],
            capture_output=True,
            text=True,
            check=True
        )
        if "edge-tts" in result.stdout:
            print("edge-tts已安装")
            return True
        else:
            print("正在安装edge-tts...")
            subprocess.run(
                ["python", "-m", "pip", "install", "edge-tts"],
                check=True
            )
            print("edge-tts安装成功")
            return True
    except Exception as e:
        print(f"安装edge-tts失败：{e}")
        return False

def list_edge_voices():
    """列出edge-tts支持的英文语音"""
    print("\n=== 可用的英文语音列表 ===")
    try:
        result = subprocess.run(
            ["edge-tts", "--list-voices"],
            capture_output=True,
            text=True,
            check=True
        )
        
        # 过滤英文语音
        voices = []
        for line in result.stdout.splitlines():
            if "en-" in line:
                print(line.strip())
                voices.append(line.strip())
        
        return voices
    except Exception as e:
        print(f"获取语音列表失败：{e}")
        return []

def generate_natural_tts(text, filename, voice="en-US-AriaNeural", output_folder="AI 朗读音频测试"):
    """使用edge-tts生成自然的TTS音频"""
    print(f"\n=== 生成音频：{filename} ===")
    print(f"文本：{text}")
    print(f"语音：{voice}")
    
    output_path = os.path.join(output_folder, filename)
    
    try:
        # 使用edge-tts生成音频
        cmd = [
            "edge-tts",
            "--text", text,
            "--voice", voice,
            "--write-media", output_path
        ]
        
        subprocess.run(cmd, check=True)
        
        # 检查文件是否生成成功
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            size_kb = os.path.getsize(output_path) / 1024
            print(f"✓ 成功生成：{output_path}")
            print(f"   文件大小：{size_kb:.2f} KB")
            return output_path
        else:
            print(f"✗ 生成失败，文件大小为0")
            return None
    except Exception as e:
        print(f"✗ 生成失败：{e}")
        return None

def batch_generate_english():
    """批量生成英文音频测试"""
    # 高质量英文测试文本
    english_texts = [
        "The quick brown fox jumps over the lazy dog.",
        "Artificial intelligence is transforming the world in remarkable ways.",
        "Python programming language is widely used for data science and machine learning.",
        "Natural language processing enables computers to understand human speech.",
        "Edge TTS provides high-quality, natural-sounding voices for text-to-speech conversion."
    ]
    
    output_folder = create_test_folder()
    
    # 测试不同的英文语音
    voices_to_test = [
        "en-US-AriaNeural",     # 美式英语 - 女性
        "en-US-GuyNeural",      # 美式英语 - 男性
        "en-GB-SoniaNeural",    # 英式英语 - 女性
        "en-GB-RyanNeural"       # 英式英语 - 男性
    ]
    
    for voice in voices_to_test:
        print(f"\n--- 测试语音：{voice} ---")
        for i, text in enumerate(english_texts):
            filename = f"{voice.replace('-', '_')}_test_{i+1:02d}.mp3"
            generate_natural_tts(text, filename, voice, output_folder)
            time.sleep(0.5)  # 避免请求过于频繁

if __name__ == "__main__":
    print("=== 高质量英文TTS测试 ===")
    
    # 安装edge-tts
    if install_edge_tts():
        # 列出可用英文语音
        list_edge_voices()
        
        # 测试单句生成
        test_text = "This is a test of high-quality English text-to-speech conversion using Edge TTS."
        generate_natural_tts(test_text, "high_quality_test.mp3", "en-US-AriaNeural")
        
        # 批量生成不同语音的测试音频
        batch_generate_english()
        
        print("\n=== 测试完成 ===")
        print("所有生成的音频文件都保存在：AI 朗读音频测试")