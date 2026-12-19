"""品牌模板：浅色暖调，一句 slogan + 一个商城高光数字。"""

from __future__ import annotations

from .. import copy, svgkit as k

W, H = 1080, 1440
PAD = 80
INK = "#1F2937"
BROWN = "#92400E"
DEEP = "#7C2D12"
ORANGE = "#EA580C"


def _m(metrics: dict, key: str) -> dict:
    base = {"value": None, "unit": "", "delta": None, "kind": "sum", "name": key}
    base.update(metrics.get(key) or {})
    return base


def _pill(x: float, y: float, content: str, size: int = 26):
    width = k.tw(content, size) + 60
    svg = k.rect(
        x, y, width, 64, "rgba(234,88,12,0.10)", rx=32, stroke="rgba(234,88,12,0.22)"
    ) + k.text(x + 30, y + 42, content, size, BROWN, 500)
    return svg, width


def render(facts: dict, meta: dict) -> str:
    metrics = facts["metrics"]
    window = facts["window"]
    display_city = facts["display_city"]
    brand_city = display_city[:-1] if display_city.endswith("市") else display_city
    hero = _m(metrics, "mall_gmv")
    orders = _m(metrics, "mall_orders")

    slogan = copy.brand_slogan(brand_city, window["end"], orders["value"])
    size, line_height = 82, 108
    lines = k.wrap_cn(slogan, 11)
    if len(lines) > 2:
        size, line_height = 64, 86
        lines = k.wrap_cn(slogan, 14)

    hero_num, hero_unit = k.compact(hero["value"], hero["unit"])
    kicker = f"{display_city} · {copy.pick(copy.BRAND_KICKERS, display_city + window['end'])}"

    pills = [
        f"商城订单 {k.num(orders['value'], '单')}",
        f"实物GMV占比 {k.num(_m(metrics, 'physical_share')['value'], 'ratio')}",
        f"包邮订单占比 {k.num(_m(metrics, 'free_order_share')['value'], 'ratio')}",
    ]
    pill_parts: list[str] = []
    cursor = PAD
    for content in pills:
        svg, width = _pill(cursor, 950, content)
        if cursor + width > W - PAD:
            break
        pill_parts.append(svg)
        cursor += width + 16

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        "<defs>",
        '<linearGradient id="bgb" x1="0" y1="0" x2="0.65" y2="1">',
        '<stop offset="0" stop-color="#FFFBF4"/>',
        '<stop offset="0.55" stop-color="#FFF1DC"/>',
        '<stop offset="1" stop-color="#FFDFB4"/>',
        "</linearGradient>",
        '<linearGradient id="accb" x1="0" y1="0" x2="1" y2="1">',
        '<stop offset="0" stop-color="#F97316"/>',
        '<stop offset="1" stop-color="#DC2626"/>',
        "</linearGradient>",
        "</defs>",
        k.rect(0, 0, W, H, "url(#bgb)"),
        # 装饰：光斑与包裹轨迹
        '<circle cx="1000" cy="120" r="380" fill="#F97316" opacity="0.10"/>',
        '<circle cx="40" cy="1300" r="330" fill="#FB923C" opacity="0.12"/>',
        '<path d="M-40 1190 C 260 1090, 640 1270, 1140 1080" stroke="#1F2937" stroke-opacity="0.05" stroke-width="80" fill="none"/>',
        k.rect(26, 26, W - 52, H - 52, "none", stroke="rgba(31,41,55,0.10)", sw=2),
        # 页眉
        k.text(PAD, 96, "数映 · 商城好物", 24, "#B45309", 600, letter=4),
        k.text(W - PAD, 96, window["end"][:7].replace("-", "."), 22, "#B45309", 500, "end"),
        k.rect(PAD, 262, 56, 6, "url(#accb)", rx=3),
        # 标题
        k.text(PAD, 300, kicker, 30, BROWN, 500),
        *[
            k.text(PAD, 450 + index * line_height, line, size, INK, 700)
            for index, line in enumerate(lines)
        ],
        # 高光数字
        k.text(PAD, 680, "累计商城GMV", 28, BROWN, 500, letter=1),
        k.text(PAD, 870, hero_num, 190, "url(#accb)", 700),
        k.text(PAD + k.tw(hero_num, 190) + 14, 860, hero_unit, 56, ORANGE, 600),
        *pill_parts,
        # 行动号召
        k.text(PAD, 1100, "好物到家，福利到手", 42, DEEP, 700),
        k.text(
            PAD,
            1146,
            f"数据截至 {window['end']}"
            + (f" · 覆盖 {metrics['active_cities']['value']} 城" if facts["city"] == "all" else ""),
            24,
            BROWN,
            400,
            "start",
            0.78,
        ),
        # 页脚
        k.text(
            PAD,
            1336,
            f"数据来源：数据中台商城宽表 · 口径见 conf/metrics.json v{facts['source']['metrics_registry_version']}",
            19,
            BROWN,
            400,
            "start",
            0.66,
        ),
        k.text(W - PAD, 1336, "SHUYING", 18, BROWN, 500, "end", 0.45, 3),
        "</svg>",
    ]
    return "".join(parts)
