"""
资料定向采集 Agent (Data Collection Agent)
功能：根据输入的关键词，自动在搜索引擎检索相关网页，并抓取网页正文，去除广告、导航栏等噪音代码。

环境依赖 (请在运行前安装)：
pip install requests beautifulsoup4
"""

import requests
from bs4 import BeautifulSoup
import time
import json
import logging
import re
import zipfile
from urllib.parse import urlparse

# 配置日志输出，方便观察 Agent 运行状态
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class DataCollectionAgent:
    def __init__(self):
        # 模拟真实浏览器，防止被反爬虫策略拦截
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        }
        self.request_timeout = 10 # 网页请求超时时间（秒）

    def search_keyword(self, keyword, max_results=3):
        """
        第一步：根据关键词搜索相关 URL（这里使用 Bing 搜索作为稳定免费的演示）
        """
        logging.info(f"🔍 Agent 正在检索关键词: {keyword}")
        search_url = f"https://cn.bing.com/search?q={keyword}"
        
        try:
            response = requests.get(search_url, headers=self.headers, timeout=self.request_timeout)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            
            urls = []
            # 解析搜索结果中的普通网页链接
            for h2 in soup.find_all('h2'):
                a_tag = h2.find('a')
                if a_tag and 'href' in a_tag.attrs:
                    href = a_tag['href']
                    # 过滤掉一些无效链接或内部功能链接
                    if href.startswith('http') and "microsoft.com" not in href:
                        urls.append(href)
                    
                    if len(urls) >= max_results:
                        break
                        
            logging.info(f"✅ 成功找到 {len(urls)} 个相关数据源链接。")
            return urls
            
        except Exception as e:
            logging.error(f"❌ 搜索阶段发生错误: {e}")
            return []

    def fetch_and_clean_content(self, url):
        """
        第二步：抓取指定 URL 的网页内容，并进行深度清洗（去噪）
        """
        logging.info(f"🌐 Agent 正在抓取: {url}")
        try:
            response = requests.get(url, headers=self.headers, timeout=self.request_timeout)
            # 处理编码问题，优先使用内容检测到的编码
            response.encoding = response.apparent_encoding 
            
            if response.status_code != 200:
                logging.warning(f"⚠️ 网页访问失败，状态码: {response.status_code}")
                return None

            soup = BeautifulSoup(response.text, 'html.parser')

            # --- 数据清洗核心逻辑 ---
            # 1. 移除无关标签（脚本、样式、导航栏、底部版权、广告位）
            for tag in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'iframe']):
                tag.decompose()

            # 2. 提取正文内容（通常在 p 标签或带有 article 类的 div 中）
            paragraphs = soup.find_all('p')
            
            # 3. 过滤并拼接文本
            cleaned_text = []
            for p in paragraphs:
                text = p.get_text(strip=True)
                # 过滤掉太短的无意义短句（通常是面包屑导航或按钮）
                if len(text) > 20: 
                    # 简单去除多余的空格和换行
                    text = re.sub(r'\s+', ' ', text)
                    cleaned_text.append(text)

            final_content = "\n".join(cleaned_text)
            
            if len(final_content) < 100:
                logging.warning(f"⚠️ {url} 提取到的有效正文过少，可能包含反爬机制或不是文章类型。")
                return None

            logging.info(f"✂️ 抓取清洗成功，共提取 {len(final_content)} 字。")
            return final_content

        except requests.exceptions.Timeout:
            logging.error(f"⏳ 请求超时: {url}")
            return None
        except Exception as e:
            logging.error(f"❌ 抓取内容时发生错误: {e}")
            return None

    def run(self, keyword, max_pages=3):
        """
        执行 Agent 完整工作流
        """
        logging.info("🚀 资料定向采集 Agent 启动...")
        
        # 1. 搜索目标链接
        target_urls = self.search_keyword(keyword, max_results=max_pages)
        
        if not target_urls:
            logging.error("未能找到相关链接，Agent 任务终止。")
            return []

        # 2. 遍历链接，抓取并清洗数据
        collected_data = []
        for url in target_urls:
            # 礼貌性延迟，防止被封 IP
            time.sleep(2) 
            
            content = self.fetch_and_clean_content(url)
            if content:
                # 结构化保存结果
                domain = urlparse(url).netloc
                collected_data.append({
                    "source_url": url,
                    "domain": domain,
                    "content_length": len(content),
                    "content": content
                })

        logging.info(f"🎉 Agent 任务完成！共成功采集 {len(collected_data)} 篇有效资料。")
        return collected_data

    def save_to_zip(self, collected_data, zip_filename="collected_data.zip"):
        """
        第三步：将采集到的数据导出为 ZIP 压缩包
        """
        if not collected_data:
            logging.warning("⚠️ 没有数据可保存到 ZIP。")
            return

        logging.info(f"📦 正在将数据打包至 {zip_filename} ...")
        try:
            with zipfile.ZipFile(zip_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
                metadata = []
                for i, data in enumerate(collected_data, 1):
                    # 构造安全的文件名
                    safe_domain = re.sub(r'[^a-zA-Z0-9]', '_', data['domain'])
                    filename = f"article_{i}_{safe_domain}.txt"
                    
                    # 将正文写入 zip 内部的 txt 文件
                    zipf.writestr(filename, data['content'])
                    
                    # 记录元数据
                    metadata.append({
                        "id": i,
                        "filename": filename,
                        "source_url": data['source_url'],
                        "domain": data['domain'],
                        "content_length": data['content_length']
                    })
                
                # 在 zip 内生成一个总览的 metadata.json
                zipf.writestr("metadata.json", json.dumps(metadata, ensure_ascii=False, indent=2))
                
            logging.info(f"✅ 打包完成！已在当前目录生成文件: {zip_filename}")
        except Exception as e:
            logging.error(f"❌ 打包 ZIP 失败: {e}")


# ================= 运行测试 =================
if __name__ == "__main__":
    # 实例化 Agent
    agent = DataCollectionAgent()
    
    # 模拟我们要监测的赛道和竞品
    target_keyword = "2024新能源汽车行业 发展趋势 研报"
    
    # 执行采集任务（这里设定采集排名前 2 的网页）
    results = agent.run(keyword=target_keyword, max_pages=2)
    
    # 自动生成 ZIP 压缩包
    agent.save_to_zip(results, zip_filename="新能源汽车研报资料.zip")
    
    # 打印最终输出结果（作为提供给大模型长上下文推理的输入）
    print("\n" + "="*50)
    print("Agent 输出的结构化数据（即将发送给大模型进行深度分析）:")
    print("="*50)
    
    for i, data in enumerate(results, 1):
        print(f"\n【资料 {i}】")
        print(f"来源域名: {data['domain']}")
        print(f"原链接: {data['source_url']}")
        print(f"正文字数: {data['content_length']}")
        print(f"正文预览 (前200字): \n{data['content'][:200]}......")