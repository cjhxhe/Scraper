from datetime import datetime
from bs4 import BeautifulSoup

from config import BASE_URL, ContentType
from func_utils import *
from db_utils import *


# =================== 主爬虫逻辑 ===================
def scrape_page(content_type, url, start_date=None, end_date=None):
    """
    抓取数据
    content_type: 内容类型（MOVIE 或 DRAMA）
    start_date: 从哪一天开始抓取（包含）
    end_date: 直到抓取到这一天为止（包含）
    """
    if start_date is None:
        start_date = datetime.now().strftime("%Y-%m-%d")

    config = get_content_config(content_type)
    type_name = get_type_name(content_type)

    print(f"正在抓取{type_name}列表页: {url} (起始日期: {start_date}, 结束日期: {end_date})")
    soup = get_soup(url)
    ul = soup.select_one(config["list_selector"])
    if not ul:
        print(f"未找到 {config['list_selector']}，可能页面结构变化。")
        return False

    lis = ul.select(config["item_selector"])
    should_continue = True

    for li in lis:
        date_tag = li.select_one(".tags")
        if not date_tag:
            continue
        date_text = date_tag.get_text(strip=True)

        # 提取日期
        movie_date = extract_date_from_text(date_text)
        if not movie_date:
            continue

        # ✅ 检查日期是否在目标范围内
        # 如果电影日期早于开始日期，跳过
        if movie_date >= start_date:
            continue

        # 如果指定了结束日期，且电影日期早于结束日期，停止抓取
        if end_date and movie_date < end_date:
            print(f"到达结束日期 {end_date}，停止抓取")
            should_continue = False
            break

        link_tag = li.select_one("a.movie-thumbnails")
        if not link_tag:
            continue
        href = BASE_URL + link_tag["href"]
        title_tag = li.select_one("h2 a")
        title = title_tag.get("title") if title_tag else "未知标题"
        title = extract_text_in_brackets(title)

        # ✅ 添加异常处理：单个电影抓取失败时跳过继续下一个
        try:
            # 抓取详情页
            sleep(1)
            detail_soup = get_soup(href)

            # ✅ 提取主要内容部分：只取 <div class="movie-des shadow"> 中的内容
            main_content = detail_soup.select_one("div.movie-des")
            if main_content:
                # 使用主要内容部分创建新的 soup 对象
                detail_soup = BeautifulSoup(str(main_content), 'html.parser')

            # ✅ 提取IMDb ID（仅电影）
            imdb_id = extract_imdb_id(detail_soup) if content_type == ContentType.MOVIE else None

            poster = extract_poster(detail_soup)
            pan_info = extract_pan_links(detail_soup)

            movie_data = {
                "title": title,
                "poster": poster,
                "category": type_name,
                "pan_info": pan_info,
                "created_at": datetime.now(),
                "updated_at": datetime.now()
            }

            # ✅ 保存数据，检查重复
            if save_to_db(content_type, movie_data, imdb_id, href):
                imdb_info = f" - IMDb: {imdb_id}" if imdb_id else ""
                print(f"✅ 已保存{type_name}：{title} ({movie_date}){imdb_info}")

        except Exception as e:
            print(f"❌ 抓取{type_name}失败：{title}，错误：{e}")
            continue  # 跳过当前电影，继续下一个

    # 如果应该继续且还有下一页，则继续抓取
    if should_continue:
        next_link = soup.select_one(".pagea a:-soup-contains('下一页')")
        if next_link:
            next_url = BASE_URL + "/" + config["route"] + "/" + next_link["href"]
            return scrape_page(content_type, next_url, start_date, end_date)

    return True


def scrape_content(content_type, start_date=None, end_date=None):
    """抓取指定类型的内容数据"""
    config = get_content_config(content_type)
    type_name = get_type_name(content_type)

    if start_date is None:
        start_date = datetime.now().strftime("%Y-%m-%d")

    print(f"🎬 开始抓取{type_name}数据 (起始日期: {start_date}, 结束日期: {end_date})...")
    scrape_page(content_type, config["start_url"], start_date, end_date)


# =================== 便捷函数 ===================
def scrape_movies(start_date=None, end_date=None):
    """抓取电影数据"""
    scrape_content(ContentType.MOVIE, start_date, end_date)


def scrape_dramas(start_date=None, end_date=None):
    """抓取电视剧数据"""
    scrape_content(ContentType.DRAMA, start_date, end_date)


if __name__ == "__main__":
    # 初始化表
    init_tables()

    # ✅ 使用方法示例：

    # 1. 抓取电影数据
    # scrape_movies()  # 抓取当天开始的电影
    # scrape_movies("2024-01-15")  # 抓取从指定日期开始的电影
    # scrape_movies("2024-01-10", "2024-01-15")  # 抓取日期范围内的电影

    # 2. 抓取电视剧数据
    # scrape_dramas()  # 抓取当天开始的电视剧
    # scrape_dramas("2024-01-15")  # 抓取从指定日期开始的电视剧
    # scrape_dramas("2024-01-10", "2024-01-15")  # 抓取日期范围内的电视剧

    # 这里使用抓取从当天开始的所有电影数据作为默认
    scrape_dramas(end_date="2025-10-27")

    close_connection()
    print("🎉 所有数据抓取完成！")
