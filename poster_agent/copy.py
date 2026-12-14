"""文案：确定性模板，同一输入永远得到同一句话，方便复现与审稿。"""

from __future__ import annotations

import hashlib

BATTLE_TAGLINES = [
    "数据说话，增长可见",
    "每一单，都是城市的脉搏",
    "把增长，写进城市日历",
]

BRAND_SLOGANS = [
    "每一程出发，都算数",
    "把城市，装进车轮里",
    "{city}的清晨与深夜，我们都在",
    "一座城，{n}万次安心抵达",
    "让城市，更近一点",
    "从第一单开始，和城市一起长大",
]

BRAND_KICKERS = ["城市出行报告", "城市出行季", "城市移动力"]


def pick(items: list[str], seed: str) -> str:
    index = int(hashlib.sha256(seed.encode("utf-8")).hexdigest(), 16) % len(items)
    return items[index]


def brand_slogan(city: str, end: str, orders) -> str:
    template = pick(BRAND_SLOGANS, f"{city}:{end}")
    wan = f"{orders / 1e4:.1f}" if orders else "0"
    return template.format(city=city, n=wan)
