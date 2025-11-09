from enum import Enum
from urllib.parse import urljoin

BASE_URL = "https://www.rrdynb.com"


class ContentType(Enum):
    MOVIE = "movie"
    DRAMA = "drama"
    # 后续可以添加 ANIME = "anime" 等


CONTENT_CONFIG = {
    ContentType.MOVIE: {
        "name": "电影",
        "start_url": urljoin(BASE_URL, "/movie/list_2_1.html"),
        "table_name": "movies",
        "list_selector": "#movielist",
        "item_selector": "li.pure-g.shadow",
        "has_imdb": True,
        "route": "movie"
    },
    ContentType.DRAMA: {
        "name": "电视剧",
        "start_url": urljoin(BASE_URL, "/dianshiju/list_6_1.html"),
        "table_name": "dramas",
        "list_selector": "#movielist",
        "item_selector": "li.pure-g.shadow",
        "has_imdb": False,
        "route": "dianshiju"
    }
}

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "457101825",
    "database": "scraper",
    "charset": "utf8mb4"
}

CLOUD_DOMAINS = {
    "pan.baidu.com": "百度网盘",
    "pan.quark.cn": "夸克网盘",
    "pan.aliyun.com": "阿里云盘",
    "yunpan.360.cn": "360网盘",
    "lixian.xunlei.com": "迅雷离线"
}

DOC_DOMAINS = {
    "docs.qq.com": "腾讯文档",
    "docs.google.com": "Google文档",
    "doc.weixin.qq.com": "微信文档",
    "shimo.im": "石墨文档",
    "yuque.com": "语雀文档",
    "kancloud.cn": "看云文档",
    "kdocs.cn": "金山文档",
    "doc.xiaomiquan.com": "小密圈文档"
}
