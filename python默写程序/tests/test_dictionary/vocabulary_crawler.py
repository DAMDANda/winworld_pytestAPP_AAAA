#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
词典爬虫 - 针对vocabulary.com网站
获取完整的单词列表，包括单词、词性和释义
"""

import requests
from bs4 import BeautifulSoup
import time
import random
import os

class VocabularyCrawler:
    """针对vocabulary.com的词典爬虫"""
    
    def __init__(self, output_dir="."):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 常用请求头，模拟浏览器
        self.headers = [
            {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            },
            {
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15'
            },
            {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0'
            }
        ]
    
    def get_random_header(self):
        """获取随机请求头"""
        return random.choice(self.headers)
    
    def crawl_wordlist(self, url="https://www.vocabulary.com/lists/1", max_pages=5):
        """爬取单词列表"""
        all_words = []
        current_page = 1
        
        print(f"开始爬取: {url}")
        print(f"计划爬取 {max_pages} 页")
        
        while current_page <= max_pages:
            print(f"\n=== 爬取第 {current_page} 页 ===")
            
            # 构建当前页URL
            page_url = f"{url}?page={current_page}" if current_page > 1 else url
            
            try:
                # 发送请求，使用随机请求头
                headers = self.get_random_header()
                response = requests.get(page_url, headers=headers, timeout=10)
                response.raise_for_status()  # 检查请求是否成功
                
                print(f"请求状态: {response.status_code}")
                
                # 解析HTML
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 查找单词列表容器
                wordlist_container = soup.find('ul', class_='wordlist')
                if not wordlist_container:
                    print("未找到单词列表容器")
                    break
                
                # 查找所有单词项
                word_items = wordlist_container.find_all('li', class_='entry')
                
                if not word_items:
                    print("未找到单词项")
                    break
                
                print(f"找到 {len(word_items)} 个单词项")
                
                # 提取每个单词的信息
                for item in word_items:
                    word_data = self._extract_word_info(item)
                    if word_data:
                        all_words.append(word_data)
                        print(f"- {word_data['word']} {word_data['pos']} {word_data['meaning'][:30]}...")
                
                # 模拟网络延迟，避免被封禁
                delay = random.uniform(1, 3)
                print(f"等待 {delay:.2f} 秒后继续...")
                time.sleep(delay)
                
                current_page += 1
                
            except Exception as e:
                print(f"爬取第 {current_page} 页时出错: {e}")
                break
        
        print(f"\n=== 爬取完成 ===")
        print(f"共提取 {len(all_words)} 个单词")
        
        return all_words
    
    def _extract_word_info(self, item):
        """从单词项中提取单词、词性和释义"""
        try:
            # 提取单词
            word_elem = item.find('a', class_='word')
            if not word_elem:
                return None
            word = word_elem.text.strip()
            
            # 提取词性和释义
            definition_elem = item.find('div', class_='definition')
            if not definition_elem:
                return None
            
            # 提取词性
            pos_elem = definition_elem.find('span', class_='pos')
            pos = pos_elem.text.strip() if pos_elem else 'n'  # 默认名词
            
            # 提取释义
            meaning_elem = definition_elem.find('span', class_='text')
            if not meaning_elem:
                return None
            meaning = meaning_elem.text.strip()
            
            return {
                'word': word,
                'pos': pos,
                'meaning': meaning
            }
            
        except Exception as e:
            print(f"提取单词信息时出错: {e}")
            return None
    
    def save_to_standard_format(self, words, filename="standard_wordlist.txt"):
        """保存为标准格式"""
        file_path = os.path.join(self.output_dir, filename)
        
        with open(file_path, "w", encoding="utf-8") as f:
            for word in words:
                line = f"{word['word']} {word['pos']} {word['meaning']}\n"
                f.write(line)
        
        print(f"\n已保存到: {file_path}")
        print(f"格式: word pos meaning")
        print(f"共保存 {len(words)} 个单词")
    
    def save_raw_words(self, words, filename="raw_words.txt"):
        """保存原始格式的单词数据"""
        file_path = os.path.join(self.output_dir, filename)
        
        with open(file_path, "w", encoding="utf-8") as f:
            for word in words:
                f.write(f"单词: {word['word']}\n")
                f.write(f"词性: {word['pos']}\n")
                f.write(f"释义: {word['meaning']}\n")
                f.write("-" * 50 + "\n")
        
        print(f"已保存原始数据到: {file_path}")

if __name__ == "__main__":
    # 创建爬虫实例
    crawler = VocabularyCrawler(output_dir=".")
    
    try:
        # 爬取单词列表，最多爬取5页
        words = crawler.crawl_wordlist(max_pages=5)
        
        if words:
            # 保存为标准格式
            crawler.save_to_standard_format(words)
            
            # 保存原始格式
            crawler.save_raw_words(words)
            
            print("\n=== 任务完成 ===")
            print("词典数据已成功获取并保存")
        else:
            print("\n未获取到任何单词数据")
            
    except KeyboardInterrupt:
        print("\n爬取被用户中断")
    except Exception as e:
        print(f"\n爬取过程中发生错误: {e}")
