"""文案：确定性模板，同一输入永远得到同一句话，方便复现与审稿。"""

from __future__ import annotations

import hashlib

MALL_TAGLINES = [
    "好物成交，件件有数",
    "商城数据，一屏看懂",
    "把增长，写进购物车",
]

FREIGHT_TAGLINES = [
    "包邮有边界，履约无盲区",
    "运费算得清，履约跑得稳",
    "一单一件，送到手上",
]

REFUND_TAGLINES = [
    "规则说清楚，退款不扯皮",
    "核销有边界，退款有依据",
    "把规则，写在数字前面",
]

BRAND_SLOGANS = [
    "每一单好物，都算数",
    "把商城，装进生活里",
    "{city}的好物清单，我们都在",
    "一座城，{n}万单好物送达",
    "好物，离你更近一点",
    "从第一单开始，和商城一起长大",
]

BRAND_KICKERS = ["商城好物季", "商城福利报告", "城市好物清单"]


def pick(items: list[str], seed: str) -> str:
    index = int(hashlib.sha256(seed.encode("utf-8")).hexdigest(), 16) % len(items)
    return items[index]


def brand_slogan(city: str, end: str, orders) -> str:
    template = pick(BRAND_SLOGANS, f"{city}:{end}")
    wan = f"{orders / 1e4:.1f}" if orders else "0"
    return template.format(city=city, n=wan)
