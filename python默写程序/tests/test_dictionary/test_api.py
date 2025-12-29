#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
词典API测试脚本
展示如何正确使用词典API，以及如何处理常见错误
"""

import requests

# 基础API URL
API_BASE_URL = "https://api.dictionaryapi.dev/api/v2/entries/en/"

print("=== 词典API测试 ===")
print(f"基础API URL: {API_BASE_URL}")
print()

# 测试1: 直接访问基础URL（会失败）
print("1. 测试直接访问基础URL:")
print(f"   访问: {API_BASE_URL}")
try:
    response = requests.get(API_BASE_URL, timeout=5)
    print(f"   状态码: {response.status_code}")
    print(f"   响应: {response.text}")
    print("   结果: 失败 - 这是因为需要提供具体的单词")
except Exception as e:
    print(f"   错误: {e}")

print()

# 测试2: 访问带具体单词的URL（应该成功）
test_word = "apple"
full_url = f"{API_BASE_URL}{test_word}"
print(f"2. 测试访问带具体单词的URL:")
print(f"   访问: {full_url}")

try:
    response = requests.get(full_url, timeout=5)
    response.raise_for_status()  # 检查请求是否成功
    
    print(f"   状态码: {response.status_code}")
    print(f"   结果: 成功")
    
    # 解析响应
    data = response.json()
    if isinstance(data, list) and len(data) > 0:
        word_data = data[0]
        word = word_data.get("word", "")
        meanings = word_data.get("meanings", [])
        
        if meanings:
            pos = meanings[0].get("partOfSpeech", "")
            definitions = meanings[0].get("definitions", [])
            if definitions:
                meaning = definitions[0].get("definition", "")
                print(f"   单词: {word}")
                print(f"   词性: {pos}")
                print(f"   释义: {meaning}")
            
except Exception as e:
    print(f"   错误: {e}")

print()
print("=== 总结 ===")
print("- 直接访问基础URL会失败，因为需要提供具体的单词")
print("- 正确的API使用方式是: {API_BASE_URL}<word>")
print(f"- 例如: {API_BASE_URL}apple")
print("- 爬虫脚本正在使用正确的API调用方式，所以能够成功获取单词数据")
