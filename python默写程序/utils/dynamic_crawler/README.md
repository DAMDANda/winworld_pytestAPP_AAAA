# 动态词典爬虫

使用Selenium模拟浏览器访问，爬取动态加载的词典网站内容。

## 功能特点

- 使用Chrome浏览器（无头模式）模拟真实用户访问
- 支持爬取动态加载的网页内容
- 保存完整页面HTML用于后续分析
- 自动提取单词列表
- 支持多网站爬取

## 安装依赖

```bash
pip install selenium
```

## 使用方法

### 运行爬虫

```bash
python selenium_crawler.py
```

### 自定义配置

- 修改脚本中的URL参数，爬取不同网站
- 调整等待时间，适应不同网站的加载速度
- 修改CSS选择器，提取特定网站的单词列表

## 支持的网站

1. **剑桥词典**：https://dictionary.cambridge.org/plus/wordlist
2. **韦氏词典**：https://www.merriam-webster.com/browse/dictionary/a

## 爬取结果

- 完整页面HTML将保存为 `.html` 文件
- 控制台输出找到的单词项
- 可根据保存的HTML手动分析页面结构

## 注意事项

1. 需要安装Chrome浏览器
2. 需要下载对应版本的ChromeDriver（脚本会自动处理）
3. 爬取速度不宜过快，避免IP被封禁
4. 遵守网站的使用条款和robots.txt规则
5. 对于大型网站，建议使用API服务

## 扩展建议

- 实现自动翻页功能
- 添加代理IP支持
- 实现验证码自动识别
- 添加数据清洗和格式化功能
- 支持多线程/异步爬取
