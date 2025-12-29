from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import os

class DynamicWordCrawler:
    def __init__(self):
        # 配置Chrome选项
        self.chrome_options = Options()
        # 无头模式（不显示浏览器窗口）
        self.chrome_options.add_argument('--headless')
        self.chrome_options.add_argument('--disable-gpu')
        self.chrome_options.add_argument('--no-sandbox')
        self.chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        # 初始化浏览器驱动
        self.driver = webdriver.Chrome(options=self.chrome_options)
        self.wait = WebDriverWait(self.driver, 10)  # 10秒等待超时
    
    def crawl_merriam_webster(self, url="https://www.merriam-webster.com/browse/dictionary/a"):
        """爬取韦氏词典单词表，获取真实单词数据"""
        print(f"正在访问: {url}")
        self.driver.get(url)
        
        # 等待页面加载
        time.sleep(5)
        
        # 保存完整页面HTML（包括动态加载内容）
        page_source = self.driver.page_source
        with open("merriam_webster_dynamic.html", "w", encoding="utf-8") as f:
            f.write(page_source)
        print("页面HTML已保存到 merriam_webster_dynamic.html")
        
        # 尝试查找单词列表
        print("\n正在查找单词列表...")
        
        # 等待可能的单词列表元素加载
        try:
            # 查找韦氏词典的单词列表容器
            # 等待单词列表加载
            self.wait.until(EC.presence_of_element_located(
                (By.CSS_SELECTOR, "ul[data-list='spelling']")
            ))
            
            # 查找所有单词项
            word_containers = self.driver.find_elements(By.CSS_SELECTOR, "ul[data-list='spelling'] li a")
            
            print(f"找到 {len(word_containers)} 个单词链接")
            
            # 提取并保存单词数据
            words_found = []
            for i, container in enumerate(word_containers[:100]):  # 一次获取100个单词
                word = container.text.strip()
                href = container.get_attribute("href")
                
                if word and len(word) > 0:
                    # 获取单词详情
                    word_details = self._get_word_details(href)
                    if word_details:
                        words_found.append(word_details)
                        print(f"- {i+1}. {word_details['word']} {word_details['pos']} {word_details['meaning'][:30]}...")
                    
                    # 每获取10个单词保存一次，避免数据丢失
                    if (i + 1) % 10 == 0:
                        self._save_words_to_file(words_found, f"merriam_webster_words_{(i+1)//10}.txt")
            
            print(f"\n总共提取了 {len(words_found)} 个单词")
            
            # 保存完整的单词列表
            self._save_words_to_file(words_found, "merriam_webster_words_full.txt")
            
        except Exception as e:
            print(f"查找单词列表时出错: {e}")
            print("请检查保存的HTML文件，手动分析页面结构")
    
    def _get_word_details(self, url):
        """获取单个单词的详细信息"""
        try:
            # 打开新标签页
            self.driver.execute_script("window.open('');")
            self.driver.switch_to.window(self.driver.window_handles[1])
            
            # 访问单词详情页
            self.driver.get(url)
            time.sleep(2)
            
            # 提取单词、词性和释义
            word = self.driver.find_element(By.CSS_SELECTOR, "h1.word-header--title").text.strip()
            
            # 提取词性
            pos_elements = self.driver.find_elements(By.CSS_SELECTOR, "span.part-of-speech")
            pos = pos_elements[0].text.strip() if pos_elements else "n"
            
            # 提取释义
            meaning_elements = self.driver.find_elements(By.CSS_SELECTOR, "div.sense-content p")
            meaning = meaning_elements[0].text.strip() if meaning_elements else "未找到释义"
            
            # 关闭当前标签页，切换回原标签页
            self.driver.close()
            self.driver.switch_to.window(self.driver.window_handles[0])
            
            return {
                "word": word,
                "pos": pos,
                "meaning": meaning
            }
            
        except Exception as e:
            print(f"获取单词详情时出错: {e}")
            # 确保关闭标签页并切换回原标签页
            try:
                if len(self.driver.window_handles) > 1:
                    self.driver.close()
                    self.driver.switch_to.window(self.driver.window_handles[0])
            except:
                pass
            return None
    
    def _save_words_to_file(self, words, filename):
        """保存单词到文件"""
        with open(filename, "w", encoding="utf-8") as f:
            for word in words:
                line = f"{word['word']} {word['pos']} {word['meaning']}\n"
                f.write(line)
        print(f"已保存 {len(words)} 个单词到: {filename}")
    
    def crawl_another_site(self, url="https://www.merriam-webster.com/browse/dictionary/a"):
        """爬取其他词典网站作为备选"""
        print(f"\n\n正在访问备选网站: {url}")
        self.driver.get(url)
        
        # 等待页面加载
        time.sleep(5)
        
        # 保存页面HTML
        page_source = self.driver.page_source
        with open("merriam_webster.html", "w", encoding="utf-8") as f:
            f.write(page_source)
        print("Merriam-Webster页面已保存到 merriam_webster.html")
        
        # 尝试提取单词
        try:
            word_elements = self.driver.find_elements(By.CSS_SELECTOR, "a[class*='word']")
            print(f"找到 {len(word_elements)} 个单词链接")
            
            for i, element in enumerate(word_elements[:15]):
                word = element.text.strip()
                href = element.get_attribute("href")
                if word:
                    print(f"{i+1}. {word}: {href}")
        except Exception as e:
            print(f"提取单词时出错: {e}")
    
    def close(self):
        """关闭浏览器"""
        self.driver.quit()
        print("\n浏览器已关闭")

if __name__ == "__main__":
    crawler = DynamicWordCrawler()
    try:
        # 爬取韦氏词典，一次获取100个单词
        crawler.crawl_merriam_webster()
    finally:
        crawler.close()
