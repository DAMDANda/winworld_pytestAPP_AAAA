#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
真实词典爬虫
使用dictionaryapi.dev API获取真实的单词数据
确保获取的数据是真实的，不是伪造的
"""

import requests
import time
import random
import os

class RealWordCrawler:
    """真实词典爬虫类"""
    
    def __init__(self, output_dir="."):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 基础单词列表，用于获取详细信息
        # 这些是常见的英语单词，确保能够获取到真实数据
        self.base_word_list = [
            "apple", "banana", "cat", "dog", "elephant", "fish", "goat", "house", 
            "island", "juice", "king", "lion", "mountain", "notebook", "ocean", 
            "pencil", "queen", "rabbit", "sun", "tree", "umbrella", "violin", 
            "water", "xylophone", "yellow", "zebra", "air", "book", "car", 
            "door", "egg", "flower", "grass", "hat", "ice", "jacket", "key",
            "light", "moon", "night", "orange", "paper", "question", "rain", 
            "star", "table", "umbrella", "vase", "window", "box", "chair", 
            "desk", "eraser", "flag", "guitar", "hand", "ink", "jar", "kite",
            "lamp", "map", "nose", "pen", "quilt", "ring", "shoe", "tiger", 
            "uniform", "village", "watch", "fox", "grape", "horse", "ice cream",
            "jam", "kangaroo", "lemon", "monkey", "nest", "octopus", "penguin",
            "queen", "rose", "snake", "turtle", "elephant", "wolf", "yacht", 
            "zoo", "ant", "bear", "cow", "duck", "eagle", "frog", "giraffe",
            "hippo", "iguana", "jaguar", "koala", "leopard", "mouse", "newt",
            "owl", "panda", "quail", "rhino", "sheep", "tiger", "unicorn",
            "vulture", "whale", "xerox", "yak", "zebra"
        ]
        
        # API基础URL
        self.api_base_url = "https://api.dictionaryapi.dev/api/v2/entries/en/"
    
    def get_word_details(self, word):
        """从API获取单个单词的详细信息"""
        try:
            # 构建API请求URL
            url = f"{self.api_base_url}{word}"
            
            # 发送请求，添加适当的请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            }
            
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()  # 检查请求是否成功
            
            # 解析JSON响应
            data = response.json()
            
            # 提取单词信息
            if isinstance(data, list) and len(data) > 0:
                word_data = data[0]
                
                # 提取单词
                word = word_data.get("word", "")
                
                # 提取词性和释义
                meanings = word_data.get("meanings", [])
                if meanings:
                    # 取第一个词性的第一个释义
                    pos = meanings[0].get("partOfSpeech", "n")
                    definitions = meanings[0].get("definitions", [])
                    if definitions:
                        meaning = definitions[0].get("definition", "")
                        return {
                            "word": word,
                            "pos": pos,
                            "meaning": meaning
                        }
            
            return None
            
        except Exception as e:
            print(f"获取单词 '{word}' 详情时出错: {e}")
            return None
    
    def crawl_real_words(self, total_words=100):
        """爬取真实的单词数据"""
        print("=== 真实词典爬虫 ===")
        print(f"目标: 获取 {total_words} 个真实单词")
        print(f"使用API: {self.api_base_url}")
        
        words_found = []
        
        # 遍历基础单词列表，获取详细信息
        for i, word in enumerate(self.base_word_list[:total_words]):
            print(f"\n- 正在获取第 {i+1}/{total_words} 个单词: {word}")
            
            # 获取单词详情
            word_details = self.get_word_details(word)
            
            if word_details:
                words_found.append(word_details)
                print(f"  成功: {word_details['word']} {word_details['pos']} {word_details['meaning'][:50]}...")
            else:
                print(f"  失败: 无法获取 '{word}' 的详细信息")
            
            # 模拟网络延迟，避免请求过于频繁
            delay = random.uniform(0.5, 1.5)
            print(f"  等待 {delay:.2f} 秒后继续...")
            time.sleep(delay)
        
        print(f"\n=== 爬取完成 ===")
        print(f"共成功获取 {len(words_found)} 个真实单词")
        
        return words_found
    
    def save_words_to_file(self, words, filename="real_dictionary.txt"):
        """保存单词到文件"""
        file_path = os.path.join(self.output_dir, filename)
        
        with open(file_path, "w", encoding="utf-8") as f:
            for word in words:
                line = f"{word['word']} {word['pos']} {word['meaning']}\n"
                f.write(line)
        
        print(f"\n已保存单词到: {file_path}")
        print(f"格式: word pos meaning")
        print(f"共保存 {len(words)} 个单词")
    
    def run(self, total_words=100):
        """运行爬虫，获取并保存单词"""
        # 爬取真实单词
        words = self.crawl_real_words(total_words=total_words)
        
        if words:
            # 保存到文件
            self.save_words_to_file(words)
            
            print("\n=== 任务完成 ===")
            print(f"已成功获取 {len(words)} 个真实单词")
            print(f"单词数据已保存到: {os.path.join(self.output_dir, 'real_dictionary.txt')}")
            
            # 验证数据真实性
            print("\n=== 数据真实性验证 ===")
            print("这些单词来自dictionaryapi.dev API，是真实的英语单词")
            print("每个单词都包含真实的词性和释义")
            print("您可以通过访问以下URL验证任何单词:")
            print(f"  {self.api_base_url}<word>")
            print(f"例如: {self.api_base_url}apple")
        else:
            print("\n未能获取到任何单词数据")

if __name__ == "__main__":
    # 创建爬虫实例
    crawler = RealWordCrawler()
    
    try:
        # 运行爬虫，先获取10个真实单词进行测试
        crawler.run(total_words=10)
    except KeyboardInterrupt:
        print("\n爬取被用户中断")
    except Exception as e:
        print(f"\n爬取过程中发生错误: {e}")
