import os
import pyttsx3
import time

def create_test_folder():
    """创建测试文件夹"""
    test_folder = "AI 朗读音频测试"
    if not os.path.exists(test_folder):
        os.makedirs(test_folder)
    return test_folder

def pyttsx3_test(text, output_folder):
    """使用pyttsx3进行离线文本转语音"""
    print("\n=== 使用pyttsx3（离线）生成音频 ===")
    try:
        engine = pyttsx3.init()
        
        # 设置中文语音
        voices = engine.getProperty('voices')
        for voice in voices:
            if 'zh' in voice.id.lower() or 'chinese' in voice.name.lower():
                engine.setProperty('voice', voice.id)
                break
        
        # 设置参数
        engine.setProperty('rate', 150)  # 语速
        engine.setProperty('volume', 0.8)  # 音量
        
        # 保存音频
        output_path = os.path.join(output_folder, "pyttsx3_test.mp3")
        engine.save_to_file(text, output_path)
        engine.runAndWait()
        
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            size_kb = os.path.getsize(output_path) / 1024
            print(f"✓ 成功生成：{output_path}")
            print(f"   文件大小：{size_kb:.2f} KB")
            return output_path
        else:
            print("✗ pyttsx3生成失败")
            return None
    except Exception as e:
        print(f"✗ pyttsx3错误：{e}")
        return None

def simple_tts_demo():
    """简单的TTS演示，只使用pyttsx3离线方案"""
    # 测试文本
    test_text = "这是一个AI朗读音频测试，使用Python实现。"
    
    # 创建测试文件夹
    test_folder = create_test_folder()
    
    # 生成音频
    pyttsx3_path = pyttsx3_test(test_text, test_folder)
    
    # 直接播放（可选）
    if pyttsx3_path:
        print("\n=== 播放音频 ===")
        print(f"正在播放：{os.path.basename(pyttsx3_path)}")
        # 这里可以添加播放代码，或者让用户手动播放
    
    print("\n=== 测试完成 ===")
    print(f"所有生成的音频文件都保存在：{test_folder}")
    
    # 显示文件列表
    print("\n生成的文件：")
    for file in os.listdir(test_folder):
        file_path = os.path.join(test_folder, file)
        size_kb = os.path.getsize(file_path) / 1024
        print(f"  - {file} ({size_kb:.2f} KB)")

if __name__ == "__main__":
    simple_tts_demo()