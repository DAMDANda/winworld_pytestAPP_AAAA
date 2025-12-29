# 简单分析HTML文件，寻找单词列表
with open('cambridge_page.html', 'r', encoding='utf-8') as f:
    content = f.read()

print('HTML文件分析')
print(f'总长度: {len(content)} 字符')

# 查找包含"top"和"word"的常见单词表模式
import re

# 查找可能的单词表标题或描述
print('\n=== 可能的单词表标题 ===')
top_patterns = re.findall(r'<h[1-6][^>]*>(.*?top.*?word.*?)</h[1-6>]', content, re.IGNORECASE)
top_patterns += re.findall(r'<div[^>]*class=["\'].*?title.*?["\'][^>]*>(.*?top.*?word.*?)</div>', content, re.IGNORECASE)

for i, pattern in enumerate(top_patterns[:10]):
    print(f'{i+1}. {pattern.strip()}')

# 查找包含单词的列表项
print('\n=== 可能的单词列表项 ===')
word_items = re.findall(r'<li[^>]*>(.*?)</li>', content, re.DOTALL)
print(f'找到 {len(word_items)} 个li标签')

# 打印前10个li标签内容，寻找单词
if word_items:
    for i, item in enumerate(word_items[:10]):
        print(f'\n--- li {i+1} ---')
        print(item.strip()[:200])  # 只显示前200个字符

# 查找可能的单词卡片结构
print('\n=== 寻找单词卡片 ===')
card_pattern = re.compile(r'<div[^>]*class=["\'].*?(word|card|item).*?["\'][^>]*>(.*?)</div>', re.DOTALL | re.IGNORECASE)
cards = card_pattern.findall(content)
print(f'找到 {len(cards)} 个可能的单词卡片')

# 打印前5个卡片
if cards:
    for i, (cls, card_content) in enumerate(cards[:5]):
        print(f'\n--- 卡片 {i+1} (class: {cls}) ---')
        print(card_content.strip()[:300])  # 只显示前300个字符

print('\n=== 查找所有URL中的单词表 ===')
# 从所有链接中提取可能的单词表URL
all_urls = re.findall(r'href=["\'](https?://[^"]*)["\']', content)
wordlist_urls = []

for url in all_urls:
    if 'wordlist' in url or 'top-' in url or 'frequency' in url or '/english/' in url:
        wordlist_urls.append(url)

# 去重并显示前10个
wordlist_urls = list(set(wordlist_urls))
print(f'找到 {len(wordlist_urls)} 个唯一的单词表相关URL')
for url in wordlist_urls[:10]:
    print(f'  {url}')
