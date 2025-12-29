import requests
from bs4 import BeautifulSoup

# 设置请求头，模拟浏览器访问
headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# 目标URL - 访问单词表页面
url = 'https://dictionary.cambridge.org/plus/wordlist'

# 发送请求
print('正在获取页面内容...')
try:
    response = requests.get(url, headers=headers, timeout=10)
    print(f'Status Code: {response.status_code}')
    
    # 保存页面内容到文件
    with open('cambridge_page.html', 'w', encoding='utf-8') as f:
        f.write(response.text)
    
    # 解析页面
    soup = BeautifulSoup(response.text, 'html.parser')
    print(f'Title: {soup.title.text}')
    
    # 打印页面前1000个字符
    print('\nFirst 1000 characters of page:')
    print(response.text[:1000])
    
    print('\n脚本执行成功！页面内容已保存到 cambridge_page.html')
    
except Exception as e:
    print(f'请求失败: {e}')
