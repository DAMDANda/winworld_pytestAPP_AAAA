import sys
import os

# 模拟单词解析逻辑
def test_parse():
    # 从world/1.txt读取文件
    word_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'world', '1.txt')
    
    try:
        with open(word_file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        print(f"读取到 {len(lines)} 行数据")
        
        for i, line in enumerate(lines[:10], 1):
            line = line.strip()
            if line:
                print(f"\n第 {i} 行: '{line}'")
                
                # 兼容处理：移除可能的BOM标记
                if line.startswith('\ufeff'):
                    line = line[1:]
                
                word_info = line
                
                # 解析每行数据，支持三种格式：
                # 1. 序号→单词 词性 释义
                # 2. 序号 单词 词性 释义
                # 3. 单词 词性 释义（无序号）
                
                # 第一步：处理包含→的格式
                if '→' in line:
                    # 格式1：序号→单词 词性 释义
                    parts = line.split('→', 1)
                    if len(parts) == 2:
                        word_info = parts[1].strip()
                        print(f"  格式1处理后: '{word_info}'")
                # 第二步：处理纯空格分隔且有数字开头的格式（序号 单词 词性 释义）
                elif line[0].isdigit():
                    # 格式2：序号 单词 词性 释义
                    # 用空格分割，跳过序号
                    parts = line.split(' ', 1)
                    if len(parts) == 2:
                        word_info = parts[1].strip()
                        print(f"  格式2处理后: '{word_info}'")
                # 第三步：其他情况直接作为单词信息（格式3：单词 词性 释义）
                else:
                    print(f"  格式3处理后: '{word_info}'")
                
                # 寻找单词结束位置（第一个空格）
                word_end = word_info.find(' ')
                if word_end == -1:
                    print("  解析错误：没有空格分隔")
                    continue
                
                # 提取单词
                word = word_info[:word_end].strip()
                print(f"  提取单词: '{word}'")
                
                # 剩余部分：词性 释义
                remaining = word_info[word_end+1:].strip()
                
                # 寻找词性结束位置（下一个空格）
                pos_end = remaining.find(' ')
                if pos_end == -1:
                    # 没有词性，只有释义
                    pos = ''
                    meaning = remaining
                    print(f"  提取结果: 单词='{word}', 词性='{pos}', 释义='{meaning}'")
                else:
                    # 提取词性和释义
                    pos = remaining[:pos_end].strip()
                    meaning = remaining[pos_end+1:].strip()
                    print(f"  提取结果: 单词='{word}', 词性='{pos}', 释义='{meaning}'")
    
    except Exception as e:
        print(f"错误: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    test_parse()