from bs4 import BeautifulSoup

# 读取保存的HTML文件
with open('cambridge_page.html', 'r', encoding='utf-8') as f:
    html_content = f.read()

# 解析HTML
soup = BeautifulSoup(html_content, 'html.parser')

print('=== 页面分析结果 ===')
print(f'Title: {soup.title.text}')
print('\n=== 寻找单词表相关链接 ===')
print('包含 "word" 或 "wordlist" 的链接：')

# 寻找包含word或wordlist的链接
word_links = []
for a in soup.find_all('a', href=True):
    href = a['href'].lower()
    text = a.text.strip()
    if 'wordlist' in href or 'word' in href:
        word_links.append((text, a['href']))
        print(f"{text}: {a['href']}")

print(f"\n共找到 {len(word_links)} 个相关链接")

print('\n=== 导航栏链接 ===')
# 查找导航栏中的链接
nav = soup.find('nav')
if nav:
    links = nav.find_all('a', href=True)
    print(f"\n导航区域找到 {len(links)} 个链接：")
    for a in links[:5]:  # 只显示前5个
        print(f"  {a.text.strip()}: {a['href']}")
    if len(links) > 5:
        print(f"  ... 还有 {len(links) - 5} 个链接")

print('\n=== 页脚链接 ===')
# 查找页脚中的链接
footer = soup.find('footer')
if footer:
    footer_links = footer.find_all('a', href=True)
    print(f"页脚找到 {len(footer_links)} 个链接：")
    for a in footer_links[:10]:  # 只显示前10个
        print(f"  {a.text.strip()}: {a['href']}")
    if len(footer_links) > 10:
        print(f"  ... 还有 {len(footer_links) - 10} 个链接")

print('\n=== 主要内容区域分析 ===')
# 查找主要内容区域
main_content = soup.find('main')
if main_content:
    print("找到主要内容区域，开始分析...")
    
    # 查找所有section标签
    sections = main_content.find_all('section')
    print(f"\n主要内容包含 {len(sections)} 个section标签")
    
    # 查找所有div标签并显示class属性
    divs = main_content.find_all('div', class_=True)[:10]  # 只显示前10个
    print("\n前10个带class的div标签：")
    for div in divs:
        print(f"  Class: {div['class']}")

