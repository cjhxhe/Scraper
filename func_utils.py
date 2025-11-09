import re
import time
from urllib.parse import urlparse, urljoin

import requests
from bs4 import BeautifulSoup

from config import BASE_URL, CLOUD_DOMAINS, DOC_DOMAINS


def get_soup(url):
    """获取并解析 HTML"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/118.0.0.0 Safari/537.36"
    }
    r = requests.get(url, headers=headers, timeout=10)
    r.encoding = "utf-8"
    return BeautifulSoup(r.text, "html.parser")


def is_cloud_url(href: str):
    """✅ 严格判断是否属于白名单网盘域名"""
    if not href:
        return False
    try:
        parsed = urlparse(href)
        netloc = parsed.netloc.lower()
        path = parsed.path

        for domain in CLOUD_DOMAINS:
            if netloc == domain or netloc.endswith("." + domain):
                if domain == "pan.baidu.com":
                    return path.startswith("/s")
                else:
                    return True
    except Exception:
        return False
    return False


def is_doc_url(href: str):
    """✅ 判断是否是文档链接"""
    if not href:
        return False
    try:
        parsed = urlparse(href)
        netloc = parsed.netloc.lower()

        for domain in DOC_DOMAINS:
            if netloc == domain or netloc.endswith("." + domain):
                return True
    except Exception:
        return False
    return False


def extract_pan_links(detail_soup):
    """✅ 提取严格匹配白名单网盘链接"""
    pan_list = []

    for link in detail_soup.find_all("a", href=True):
        href = link["href"].strip()
        full_url = urljoin(BASE_URL, href)
        if is_cloud_url(full_url):  # 严格匹配域名
            domain = urlparse(full_url).netloc.lower()
            name = next(
                (CLOUD_DOMAINS[d] for d in CLOUD_DOMAINS if domain == d or domain.endswith("." + d)),
                domain
            )
            # 提取提取码
            parent = link.find_parent()
            code = ""
            if parent and "提取码" in parent.text:
                m = re.search(r"提取码[:：]?\s*([0-9A-Za-z]{4,})", parent.text)
                if m:
                    code = m.group(1)
            pan_list.append({"name": name, "url": full_url, "code": code})
        # ✅ 检查是否是文档链接
        elif is_doc_url(full_url):
            domain = urlparse(full_url).netloc.lower()
            name = next(
                (DOC_DOMAINS[d] for d in DOC_DOMAINS if domain == d or domain.endswith("." + d)),
                f"{domain}文档"
            )
            # 文档链接不需要提取码
            pan_list.append({"name": name, "url": full_url, "code": ""})

    return pan_list


def extract_poster(detail_soup):
    """✅ 从详情页提取 poster（.movie-txt 内的 img）"""
    container = detail_soup.select_one(".movie-txt img")
    if container and container.get("src"):
        return urljoin(BASE_URL, container["src"].strip())
    # 备用方案：meta og:image
    og_img = detail_soup.find("meta", property="og:image")
    if og_img and og_img.get("content"):
        return urljoin(BASE_URL, og_img["content"].strip())
    return None


def extract_text_in_brackets(text):
    """提取《》中的文字，如果匹配不到则返回原文本"""
    match = re.search(r'《(.*?)》', text)
    return match.group(1) if match else text


def extract_date_from_text(date_text):
    """从日期文本中提取日期"""
    # 匹配 YYYY-MM-DD 格式的日期
    match = re.search(r'(\d{4}-\d{2}-\d{2})', date_text)
    return match.group(1) if match else None


def extract_imdb_id(detail_soup):
    """从详情页提取IMDb ID"""
    # 查找包含"IMDb:"的文本
    imdb_text = detail_soup.find(string=re.compile(r'IMDb:'))
    if imdb_text:
        # 提取tt开头的ID
        match = re.search(r'tt\d+', imdb_text)
        if match:
            return match.group(0)
    return None


def sleep(seconds=1):
    """休眠函数"""
    time.sleep(seconds)
