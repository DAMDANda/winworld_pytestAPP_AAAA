# 单词表爬取程序使用说明

## 功能介绍

这是一个用于爬取权威网站英语单词表的Python程序，支持从多个数据源获取单词，并将其转换为适合我们单词默写程序使用的格式。

## 支持的数据源

1. **英语词汇网 (yywords)** - 专注英语词汇学习，分类词汇表丰富
2. **剑桥词典 (cambridge)** - 权威词典，提供详细的单词信息

## 安装依赖

在运行程序前，需要安装所需的Python库：

```bash
pip install requests beautifulsoup4
```

## 使用方法

### 方法一：命令行参数方式

```bash
# 基本使用
python word_crawler.py -u [URL] -o [输出文件] -s [数据源]

# 示例1：爬取英语词汇网的单词表
python word_crawler.py -u http://www.yywords.com/Index.html -o world/yywords.txt -s yywords

# 示例2：爬取剑桥词典的单词表
python word_crawler.py -u https://dictionary.cambridge.org/dictionary/english-chinese-simplified/ -o world/cambridge.txt -s cambridge

# 示例3：同时保存为JSON格式
python word_crawler.py -u http://www.yywords.com/Index.html -o world/yywords.txt -s yywords -j
```

### 方法二：交互式方式

```bash
python word_crawler.py
```

然后根据提示选择要爬取的单词表类型。

## 命令行参数说明

- `-u, --url`：目标URL，指定要爬取的单词表页面
- `-o, --output`：输出文件路径，默认保存到 `world/crawled_wordlist.txt`
- `-s, --source`：数据源，可选值为 `yywords` 或 `cambridge`，默认为 `yywords`
- `-j, --json`：可选参数，指定是否同时保存为JSON格式

## 输出格式

程序会生成符合我们单词默写程序要求的格式：

```
单词 词性 释义
```

示例：
```
hello int 你好
world n 世界
python n 蟒蛇；Python编程语言
```

## 注意事项

1. **遵守robots.txt协议**：尊重目标网站的爬取规则
2. **控制爬取频率**：避免对目标网站造成过大负担
3. **合法使用数据**：仅用于个人学习，不用于商业用途
4. **网站结构变化**：如果网站结构发生变化，可能需要调整爬取规则
5. **网络连接**：确保网络连接正常，爬取过程中不要中断程序

## 扩展建议

1. 可以根据需要添加更多数据源
2. 可以扩展程序，支持自定义爬取规则
3. 可以添加代理支持，避免IP被封禁
4. 可以添加进度显示，提高用户体验

## 技术支持

如果在使用过程中遇到问题，可以检查以下几点：

1. 确认依赖库已正确安装
2. 确认URL格式正确
3. 确认数据源选择正确
4. 检查目标网站是否可以正常访问
5. 检查输出文件路径是否可写

## 后续计划

将这个爬取程序集成到主程序中，通过GUI界面控制，实现更友好的用户体验。