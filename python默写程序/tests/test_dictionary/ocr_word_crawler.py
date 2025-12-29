#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OCR单词爬虫脚本
用于爬取网站上的单词表图片，并使用OCR技术识别单词
"""

import requests
from bs4 import BeautifulSoup
import os
import time
import random
from PIL import Image
import pytesseract

class OCRWordCrawler:
    """OCR单词爬虫类"""
    
    def __init__(self, output_dir="."):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(os.path.join(self.output_dir, "images"), exist_ok=True)
        
        # 设置OCR引擎路径（如果需要）
        # pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
        
        # 常用请求头
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
    
    def crawl_images_from_website(self, url="https://example.com/wordlists"):
        """从网站爬取单词表图片"""
        print(f"=== 开始爬取网站图片 ===")
        print(f"目标网站: {url}")
        
        try:
            # 发送请求
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            
            # 解析HTML
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找所有图片标签
            img_tags = soup.find_all('img')
            print(f"找到 {len(img_tags)} 个图片标签")
            
            # 过滤可能的单词表图片
            wordlist_images = []
            for img in img_tags:
                src = img.get('src')
                alt = img.get('alt', '')
                
                # 过滤条件：图片URL包含wordlist或alt属性包含单词、vocabulary等关键词
                if src and ("wordlist" in src.lower() or "vocabulary" in alt.lower() or "word" in alt.lower() or "单词" in alt.lower()):
                    # 确保URL是完整的
                    if not src.startswith('http'):
                        from urllib.parse import urljoin
                        src = urljoin(url, src)
                    
                    wordlist_images.append(src)
            
            print(f"过滤后找到 {len(wordlist_images)} 个可能的单词表图片")
            
            # 下载图片
            downloaded_images = []
            for i, img_url in enumerate(wordlist_images[:5]):  # 只下载前5个图片
                print(f"\n- 正在下载第 {i+1} 张图片: {img_url}")
                
                try:
                    # 下载图片
                    img_response = requests.get(img_url, headers=self.headers, timeout=10)
                    img_response.raise_for_status()
                    
                    # 保存图片
                    img_filename = f"images/wordlist_{i+1}.jpg"
                    img_path = os.path.join(self.output_dir, img_filename)
                    
                    with open(img_path, "wb") as f:
                        f.write(img_response.content)
                    
                    print(f"  成功: 图片已保存到 {img_path}")
                    downloaded_images.append(img_path)
                    
                    # 模拟网络延迟
                    time.sleep(random.uniform(0.5, 1.5))
                    
                except Exception as e:
                    print(f"  失败: {e}")
            
            print(f"\n共成功下载 {len(downloaded_images)} 张图片")
            return downloaded_images
            
        except Exception as e:
            print(f"爬取网站图片时出错: {e}")
            return []
    
    def recognize_words_from_image(self, image_path):
        """使用OCR技术识别图片中的单词"""
        print(f"\n=== 正在识别图片中的单词 ===")
        print(f"图片路径: {image_path}")
        
        try:
            # 打开图片
            img = Image.open(image_path)
            
            # 使用OCR识别文字
            text = pytesseract.image_to_string(img, lang='eng')
            
            print(f"识别结果:\n{text}")
            
            # 简单处理识别结果，提取单词
            words = self._extract_words_from_text(text)
            
            print(f"提取到 {len(words)} 个单词")
            return words
            
        except Exception as e:
            print(f"OCR识别时出错: {e}")
            print("请确保已安装tesseract-ocr，并正确配置路径")
            return []
    
    def _extract_words_from_text(self, text):
        """从OCR识别结果中提取单词"""
        # 简单的单词提取逻辑，可以根据实际情况调整
        import re
        
        # 使用正则表达式提取单词
        # 匹配连续的字母字符
        words = re.findall(r'\b[a-zA-Z]+\b', text)
        
        # 去重并排序
        unique_words = sorted(list(set(words)))
        
        return unique_words
    
    def save_words_to_file(self, words, filename="ocr_words.txt"):
        """保存识别出的单词到文件"""
        file_path = os.path.join(self.output_dir, filename)
        
        with open(file_path, "w", encoding="utf-8") as f:
            for word in words:
                f.write(f"{word} n 识别出的单词\n")  # 默认词性为n，释义为"识别出的单词"
        
        print(f"\n已保存识别出的单词到: {file_path}")
        print(f"共保存 {len(words)} 个单词")
    
    def run(self):
        """运行OCR单词爬虫"""
        print("=== OCR单词爬虫 ===")
        
        # 步骤1: 爬取网站上的单词表图片
        # 这里使用example.com作为示例，实际使用时需要替换为真实的教材网站
        # 注意：实际使用时需要遵守网站的robots.txt规则
        website_url = "https://example.com/wordlists"
        downloaded_images = self.crawl_images_from_website(website_url)
        
        if not downloaded_images:
            print("\n未下载到任何图片，将使用示例图片进行OCR测试")
            # 创建一个简单的示例图片
            self._create_sample_image()
            downloaded_images = [os.path.join(self.output_dir, "images/sample_wordlist.jpg")]
        
        # 步骤2: 使用OCR识别图片中的单词
        all_words = []
        for img_path in downloaded_images:
            words = self.recognize_words_from_image(img_path)
            all_words.extend(words)
        
        # 步骤3: 保存识别出的单词
        if all_words:
            # 去重
            all_words = list(set(all_words))
            self.save_words_to_file(all_words)
        
        print("\n=== OCR单词爬虫完成 ===")
    
    def _create_sample_image(self):
        """创建一个示例单词表图片，用于测试OCR功能"""
        try:
            from PIL import Image, ImageDraw, ImageFont
            
            # 创建一个简单的单词表图片
            img = Image.new('RGB', (400, 300), color='white')
            draw = ImageDraw.Draw(img)
            
            # 使用默认字体
            try:
                font = ImageFont.truetype("arial.ttf", 20)
            except:
                font = ImageFont.load_default()
            
            # 绘制单词表标题
            draw.text((100, 20), "Word List", fill='black', font=font)
            
            # 绘制单词
            words = ["apple", "banana", "cat", "dog", "elephant", "fish", "goat", "house", "island", "juice"]
            for i, word in enumerate(words):
                draw.text((50, 60 + i*25), word, fill='black', font=font)
            
            # 保存示例图片
            sample_path = os.path.join(self.output_dir, "images/sample_wordlist.jpg")
            img.save(sample_path)
            print(f"已创建示例单词表图片: {sample_path}")
            
        except Exception as e:
            print(f"创建示例图片时出错: {e}")

if __name__ == "__main__":
    # 创建OCR单词爬虫实例
    crawler = OCRWordCrawler()
    
    try:
        # 运行OCR单词爬虫
        crawler.run()
    except KeyboardInterrupt:
        print("\nOCR单词爬虫被用户中断")
    except Exception as e:
        print(f"\nOCR单词爬虫运行时出错: {e}")
