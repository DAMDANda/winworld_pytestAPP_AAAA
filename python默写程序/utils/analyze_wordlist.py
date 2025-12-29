from bs4 import BeautifulSoup

# 读取保存的HTML文件
with open('cambridge_page.html', 'r', encoding='utf-8') as f:
    html_content = f.read()

# 解析HTML
soup = BeautifulSoup(html_content, 'html.parser')

print('=== 单词表页面分析 ===')
print(f'Title: {soup.title.text}')

print('\n=== 寻找单词列表 ===')

# 查找包含单词的主要区域
main_content = soup.find('main')
if main_content:
    print("找到main标签")
    
    # 查找所有列表相关标签
    ul_tags = main_content.find_all('ul')
    ol_tags = main_content.find_all('ol')
    print(f"找到 {len(ul_tags)} 个ul标签和 {len(ol_tags)} 个ol标签")
    
    # 查找所有带class的div，寻找可能的单词列表容器
    divs = main_content.find_all('div', class_=True)
    print(f"\n找到 {len(divs)} 个带class的div标签")
    
    # 打印前20个div的class属性，寻找可能的单词列表容器
    print("\n前20个div的class属性：")
    for div in divs[:20]:
        print(f"  {div['class']}")
    
    # 查找包含单词的卡片或列表项
    print('\n=== 寻找单词卡片 ===')
    # 尝试查找常见的单词列表结构
    word_items = main_content.find_all(['li', 'div'], class_=lambda x: x and ('word' in x.lower() or 'item' in x.lower() or 'list' in x.lower()))
    print(f"找到 {len(word_items)} 个可能的单词项")
    
    # 打印前5个可能的单词项内容
    if word_items:
        print("\n前5个可能的单词项内容：")
        for i, item in enumerate(word_items[:5]):
            print(f"\n--- 项 {i+1} ---")
            print(item.prettify()[:500])  # 只显示前500个字符

print('\n=== 查找所有链接 ===')
# 查找页面中的所有链接，可能指向具体的单词列表
all_links = soup.find_all('a', href=True)
wordlist_links = []

for a in all_links:
    href = a['href']
    text = a.text.strip()
    # 查找包含wordlist或具体单词列表的链接
    if 'wordlist' in href or '/english/' in href or 'top-' in href or 'frequency' in href:
        wordlist_links.append((text, href))

print(f"找到 {len(wordlist_links)} 个可能的单词列表链接：")
for text, href in wordlist_links[:10]:  # 只显示前10个
    print(f"  {text}: {href}")

if len(wordlist_links) > 10:
    print(f"  ... 还有 {len(wordlist_links) - 10} 个链接")
