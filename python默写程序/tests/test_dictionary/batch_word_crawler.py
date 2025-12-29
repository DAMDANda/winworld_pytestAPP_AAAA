#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量单词爬虫脚本
演示如何使用API批量获取单词数据
"""

import requests
import time
import random
import os

class BatchWordCrawler:
    """批量单词爬虫类"""
    
    def __init__(self, output_dir="."):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        
        # API基础URL
        self.api_base_url = "https://api.dictionaryapi.dev/api/v2/entries/en/"
        
        # 常用英语单词列表（可根据需要扩展）
        self.common_words = [
            # 常用100个英语单词
            "the", "of", "and", "to", "a", "in", "for", "is", "on", "that",
            "by", "this", "with", "i", "you", "it", "not", "or", "be", "are",
            "from", "at", "as", "your", "all", "have", "new", "more", "an", "was",
            "we", "will", "home", "can", "us", "about", "if", "page", "my", "has",
            "search", "free", "but", "our", "one", "other", "do", "no", "information",
            "time", "they", "site", "he", "up", "may", "what", "which", "their", "news",
            "out", "use", "any", "there", "see", "only", "so", "his", "when", "contact",
            "here", "business", "who", "web", "also", "now", "help", "get", "pm", "view",
            "online", "c", "email", "first", "am", "been", "would", "how", "were", "me",
            "s", "services", "some", "these", "click", "its", "like", "x", "y", "find"
        ]
        
        # API请求间隔（秒），避免请求过于频繁
        self.request_interval = 1.0
    
    def get_word_details(self, word):
        """获取单个单词的详细信息"""
        try:
            # 构建完整的API URL
            full_url = f"{self.api_base_url}{word}"
            
            # 发送请求
            response = requests.get(full_url, timeout=10)
            response.raise_for_status()  # 检查请求是否成功
            
            # 解析响应
            data = response.json()
            if isinstance(data, list) and len(data) > 0:
                word_data = data[0]
                word = word_data.get("word", "")
                meanings = word_data.get("meanings", [])
                
                if meanings:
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
    
    def batch_crawl_words(self, total_words=50):
        """批量爬取单词数据"""
        print("=== 批量单词爬虫 ===")
        print(f"目标: 批量获取 {total_words} 个单词数据")
        print(f"使用API: {self.api_base_url}")
        print(f"请求间隔: {self.request_interval} 秒")
        
        words_found = []
        
        # 遍历单词列表，逐个获取详细信息
        for i, word in enumerate(self.common_words[:total_words]):
            print(f"\n- 正在获取第 {i+1}/{total_words} 个单词: {word}")
            
            # 获取单词详情
            word_details = self.get_word_details(word)
            
            if word_details:
                words_found.append(word_details)
                print(f"  成功: {word_details['word']} {word_details['pos']} {word_details['meaning'][:50]}...")
            else:
                print(f"  失败: 无法获取 '{word}' 的详细信息")
            
            # 等待指定的时间间隔，避免请求过于频繁
            print(f"  等待 {self.request_interval} 秒后继续...")
            time.sleep(self.request_interval)
        
        print(f"\n=== 爬取完成 ===")
        print(f"共成功获取 {len(words_found)} 个单词")
        
        # 保存结果到文件
        if words_found:
            self.save_words_to_file(words_found)
        
        return words_found
    
    def save_words_to_file(self, words, filename="batch_dictionary.txt"):
        """保存单词到文件"""
        file_path = os.path.join(self.output_dir, filename)
        
        with open(file_path, "w", encoding="utf-8") as f:
            for word in words:
                line = f"{word['word']} {word['pos']} {word['meaning']}\n"
                f.write(line)
        
        print(f"\n已保存单词到: {file_path}")
        print(f"格式: word pos meaning")
        print(f"共保存 {len(words)} 个单词")
    
    def run(self, total_words=50):
        """运行批量爬虫"""
        self.batch_crawl_words(total_words=total_words)
        
        print("\n=== 关于API使用的说明 ===")
        print("1. 可以使用API批量获取单词数据，但需要注意以下几点:")
        print("   - 这个API是为单个单词查询设计的，不是为下载整个单词表设计的")
        print("   - 批量获取时需要设置合理的请求间隔，避免被封禁")
        print("   - 建议每1-2秒发送一个请求")
        print("   - 可以分批次获取，避免一次请求过多")
        print("2. 如何扩展单词列表:")
        print("   - 可以从其他来源获取完整的单词列表")
        print("   - 例如：使用已有的单词表文件，或者从公开的单词库获取")
        print("   - 然后遍历这个列表，逐个调用API获取详细信息")
        print("3. 替代方案:")
        print("   - 如果需要大量单词数据，可以考虑购买专业的词典数据库")
        print("   - 或者使用其他提供批量下载功能的词典API")
        print("   - 也可以使用开源的词典数据，如WordNet")

if __name__ == "__main__":
    # 创建爬虫实例
    crawler = BatchWordCrawler()
    
    try:
        # 运行批量爬虫，获取20个单词
        crawler.run(total_words=20)
    except KeyboardInterrupt:
        print("\n爬取被用户中断")
    except Exception as e:
        print(f"\n爬取过程中发生错误: {e}")
