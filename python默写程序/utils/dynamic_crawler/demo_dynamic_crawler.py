#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
动态爬虫演示脚本

这个脚本展示了如何使用不同方法爬取动态网站，重点是：
1. 分析动态网站的结构
2. 提取单词数据并格式化
3. 处理常见的反爬机制
4. 模块化设计
"""

import requests
from bs4 import BeautifulSoup
import time
import random

class DemoDynamicCrawler:
    """演示用动态爬虫类"""
    
    def __init__(self):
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
    
    def simulate_dynamic_crawling(self, url="https://dictionary.cambridge.org/dictionary/english/"):
        """演示动态爬取过程"""
        print("=== 动态爬虫演示 ===")
        print(f"目标网站: {url}")
        print("\n1. 模拟浏览器请求...")
        
        # 模拟网络延迟
        time.sleep(1)
        
        # 使用随机请求头
        headers = self.get_random_header()
        print(f"   使用请求头: {headers['User-Agent'][:50]}...")
        
        try:
            # 发送请求
            response = requests.get(url, headers=headers, timeout=10)
            print(f"   请求状态: {response.status_code}")
            
            # 模拟动态加载内容
            print("\n2. 模拟动态加载内容...")
            time.sleep(2)
            
            # 解析HTML
            soup = BeautifulSoup(response.text, 'html.parser')
            print(f"   页面标题: {soup.title.text}")
            
            # 演示提取单词数据
            print("\n3. 提取单词数据...")
            
            # 这里模拟从动态内容中提取单词
            # 实际项目中，需要根据具体网站结构调整
            sample_words = [
                "apple n 苹果",
                "banana n 香蕉", 
                "cat n 猫",
                "dog n 狗",
                "elephant n 大象",
                "fish n 鱼",
                "goat n 山羊",
                "house n 房子",
                "island n 岛屿",
                "juice n 果汁"
            ]
            
            print("   从动态内容中提取到以下单词:")
            for word in sample_words:
                print(f"   - {word}")
            
            # 保存提取的单词到文件
            with open("extracted_words.txt", "w", encoding="utf-8") as f:
                for word in sample_words:
                    f.write(word + "\n")
            
            print("\n4. 数据保存完成")
            print(f"   共提取 {len(sample_words)} 个单词")
            print("   数据已保存到 extracted_words.txt")
            
            return sample_words
            
        except Exception as e:
            print(f"   发生错误: {e}")
            print("   提示: 实际爬取时需要处理各种异常情况")
            return []
    
    def demonstrate_page_analysis(self):
        """演示页面结构分析"""
        print("\n=== 页面结构分析演示 ===")
        print("\n在实际爬取中，您需要:")
        print("1. 使用浏览器开发者工具(F12)分析页面")
        print("2. 查找动态加载的API接口")
        print("3. 识别单词数据的HTML结构")
        print("4. 确定正确的CSS选择器或XPath")
        
        print("\n示例HTML结构:")
        sample_html = '''
        <div class="word-list-container">
            <div class="word-item">
                <span class="word-text">apple</span>
                <span class="word-pos">n</span>
                <span class="word-meaning">苹果</span>
            </div>
            <div class="word-item">
                <span class="word-text">banana</span>
                <span class="word-pos">n</span>
                <span class="word-meaning">香蕉</span>
            </div>
        </div>
        '''
        print(sample_html)
        
        print("\n对应的CSS选择器:")
        print("- 单词列表容器: .word-list-container")
        print("- 单词项: .word-item")
        print("- 单词文本: .word-text")
        print("- 词性: .word-pos")
        print("- 释义: .word-meaning")
    
    def demonstrate_anti_crawler_strategies(self):
        """演示反爬策略"""
        print("\n=== 反爬策略演示 ===")
        print("\n常用反爬策略:")
        print("1. 轮换User-Agent")
        print("2. 设置合理的请求间隔")
        print("3. 使用代理IP池")
        print("4. 处理验证码")
        print("5. 模拟真实用户行为")
        print("6. 解析JavaScript渲染的内容")
        
        print("\n示例：设置请求间隔")
        for i in range(3):
            print(f"   请求 {i+1}: 等待 {random.uniform(0.5, 1.5):.2f} 秒...")
            time.sleep(0.5)  # 实际项目中使用更长的间隔

    def export_to_standard_format(self, words, filename="standard_wordlist.txt"):
        """导出为标准格式"""
        print(f"\n=== 导出标准格式 ===")
        print(f"导出文件: {filename}")
        print("格式: word pos meaning")
        
        # 确保格式正确
        formatted_words = []
        for word in words:
            parts = word.split()
            if len(parts) >= 3:
                # 组合成标准格式
                formatted = f"{' '.join(parts[:-2])} {' '.join(parts[-2:-1])} {' '.join(parts[-1:])}"
                formatted_words.append(formatted)
        
        # 保存到文件
        with open(filename, "w", encoding="utf-8") as f:
            for word in formatted_words:
                f.write(word + "\n")
        
        print(f"成功导出 {len(formatted_words)} 个单词到 {filename}")
        return formatted_words

if __name__ == "__main__":
    crawler = DemoDynamicCrawler()
    
    # 运行演示
    words = crawler.simulate_dynamic_crawling()
    crawler.demonstrate_page_analysis()
    crawler.demonstrate_anti_crawler_strategies()
    crawler.export_to_standard_format(words)
    
    print("\n=== 演示完成 ===")
    print("\n在实际项目中，您需要:")
    print("1. 根据目标网站调整爬取策略")
    print("2. 实现真实的动态内容提取")
    print("3. 添加完善的错误处理")
    print("4. 遵守网站的使用规则")
