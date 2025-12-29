#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单词表爬取程序
功能：从指定网站爬取单词表，支持多种格式转换和保存
"""

import requests
from bs4 import BeautifulSoup
import os
import time
import json
import argparse

class WordCrawler:
    """单词表爬取类"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.word_list = []
    
    def crawl_cambridge_wordlist(self, url, output_file):
        """爬取剑桥词典的单词表"""
        try:
            print(f"正在爬取: {url}")
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 根据剑桥词典的页面结构提取单词
            # 注意：这里需要根据实际页面结构调整选择器
            word_elements = soup.select('.entry-body__el')
            
            for element in word_elements:
                # 提取单词
                word = element.select_one('.hw')
                if not word:
                    continue
                word_text = word.text.strip()
                
                # 提取词性
                pos = element.select_one('.pos')
                pos_text = pos.text.strip() if pos else ''
                
                # 提取释义
                meaning = element.select_one('.def')
                meaning_text = meaning.text.strip() if meaning else ''
                
                if word_text:
                    self.word_list.append({
                        'word': word_text,
                        'pos': pos_text,
                        'meaning': meaning_text
                    })
            
            self.save_wordlist(output_file)
            print(f"爬取完成，共获取 {len(self.word_list)} 个单词")
            
        except Exception as e:
            print(f"爬取失败: {str(e)}")
    
    def crawl_yywords(self, url, output_file):
        """爬取英语词汇网的单词表"""
        try:
            print(f"正在爬取: {url}")
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 英语词汇网的单词表结构相对简单，通常是表格形式
            tables = soup.find_all('table')
            
            for table in tables:
                rows = table.find_all('tr')
                for row in rows[1:]:  # 跳过表头
                    cols = row.find_all(['td', 'th'])
                    if len(cols) >= 2:
                        word_text = cols[0].text.strip()
                        meaning_text = cols[1].text.strip()
                        
                        if word_text and meaning_text:
                            self.word_list.append({
                                'word': word_text,
                                'pos': '',
                                'meaning': meaning_text
                            })
            
            self.save_wordlist(output_file)
            print(f"爬取完成，共获取 {len(self.word_list)} 个单词")
            
        except Exception as e:
            print(f"爬取失败: {str(e)}")
    
    def save_wordlist(self, output_file):
        """保存单词表到文件"""
        try:
            # 确保输出目录存在
            output_dir = os.path.dirname(output_file)
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir)
            
            with open(output_file, 'w', encoding='utf-8') as f:
                for word_info in self.word_list:
                    # 格式：单词 词性 释义
                    line = f"{word_info['word']} {word_info['pos']} {word_info['meaning']}\n"
                    f.write(line)
            print(f"单词表已保存到: {output_file}")
            
        except Exception as e:
            print(f"保存失败: {str(e)}")
    
    def save_as_json(self, output_file):
        """保存为JSON格式"""
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(self.word_list, f, ensure_ascii=False, indent=2)
            print(f"JSON格式已保存到: {output_file}")
            
        except Exception as e:
            print(f"保存JSON失败: {str(e)}")
    
    def clear(self):
        """清空当前单词列表"""
        self.word_list.clear()
    
    def show_stats(self):
        """显示爬取统计信息"""
        print(f"当前单词列表共 {len(self.word_list)} 个单词")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='单词表爬取程序')
    parser.add_argument('-u', '--url', type=str, help='目标URL')
    parser.add_argument('-o', '--output', type=str, default='world/crawled_wordlist.txt', help='输出文件路径')
    parser.add_argument('-s', '--source', type=str, choices=['cambridge', 'yywords'], default='yywords', help='数据源')
    parser.add_argument('-j', '--json', action='store_true', help='同时保存为JSON格式')
    
    args = parser.parse_args()
    
    crawler = WordCrawler()
    
    if args.url:
        if args.source == 'cambridge':
            crawler.crawl_cambridge_wordlist(args.url, args.output)
        elif args.source == 'yywords':
            crawler.crawl_yywords(args.url, args.output)
        
        if args.json:
            json_output = os.path.splitext(args.output)[0] + '.json'
            crawler.save_as_json(json_output)
    else:
        # 预设几个常用的单词表URL
        print("请选择要爬取的单词表:")
        print("1. 英语词汇网 - 常用英语单词表")
        print("2. 英语词汇网 - 分类词汇表")
        
        choice = input("请输入序号: ")
        
        if choice == '1':
            url = "http://www.yywords.com/Index.html"
            crawler.crawl_yywords(url, args.output)
        elif choice == '2':
            url = "http://www.yywords.com/SiteMap/Article4.htm"
            crawler.crawl_yywords(url, args.output)
        
        if args.json:
            json_output = os.path.splitext(args.output)[0] + '.json'
            crawler.save_as_json(json_output)


if __name__ == '__main__':
    main()