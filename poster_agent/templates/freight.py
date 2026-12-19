"""运费与履约战报模板：包邮占比、偏远运费、履约异常。"""

from __future__ import annotations

from .. import copy, svgkit as k

W, H = 1080, 1440
PAD = 64
INK = "#E6F6F4"
DIM = "#8FAFB8"
TEAL = "#5FE3C0"
BLUE = "#2FA8FF"
GOOD = "#3DDC84"
BAD = "#FF6B6B"
CARD = "rgba(255,255,255,0.045)"
STROKE = "rgba(255,255,255,0.09)"

ZONES = [
    ("江浙沪包邮", "free_order_cnt"),
    ("常规地区", "standard_order_cnt"),
    ("偏远地区", "remote_order_cnt"),
]


def _m(metrics: dict, key: str) -> dict:
    base = {
        "value": None,
        "prev": None,
        "delta": None,
        "unit": "",
        "kind": "sum",
        "higher_is_better": True,
        "name": key,
    }
    base.update(metrics.get(key) or {})
    return base


def _delta_color(metric: dict) -> str:
    delta = metric.get("delta")
    if delta is None or abs(delta) < 1e-12:
        return DIM
    good = (delta > 0) == metric["higher_is_better"]
    return GOOD if good else BAD


def _pct(value) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _card(x: float, y: float, metric: dict) -> str:
    main, suffix = k.compact(metric["value"], metric["unit"])
    color = _delta_color(metric)
    parts = [
        k.rect(x, y, 300, 186, CARD, rx=20, stroke=STROKE),
        k.text(x + 30, y + 50, metric["name"], 23, DIM, 400),
        k.text(x + 30, y + 118, main, 48, INK, 700),
    ]
    suffix_x = x + 30 + k.tw(main, 48) + 8
    parts.append(k.text(suffix_x, y + 114, suffix, 24, TEAL, 600))
    parts.append(
        k.text(
            x + 30,
            y + 160,
            f"{k.arrow(metric['delta'])} {k.delta_text(metric['kind'], metric['delta'])} 环比",
            22,
            color,
            500,
        )
    )
    return "".join(parts)


def _zone_row(row_y: float, label: str, orders: float, avg_freight: float, peak: float) -> str:
    bar_x = PAD + 186
    bar_w = 380
    width = max(8, bar_w * orders / peak) if peak else 8
    return "".join(
        [
            k.text(PAD, row_y + 7, label, 23, INK, 500),
            k.rect(bar_x, row_y - 12, bar_w, 20, "rgba(255,255,255,0.05)", rx=10),
            k.rect(bar_x, row_y - 12, width, 20, "url(#acc2)", rx=10),
            k.text(bar_x + bar_w + 16, row_y + 7, f"{orders:,.0f} 单", 21, INK, 500),
            k.text(
                W - PAD,
                row_y + 7,
                f"单均运费 {avg_freight:,.1f} 元",
                21,
                TEAL,
                500,
                "end",
            ),
        ]
    )


def render(facts: dict, meta: dict) -> str:
    metrics = facts["metrics"]
    hero = _m(metrics, "free_order_share")
    window = facts["window"]
    display_city = facts["display_city"]

    hero_value = _pct(hero["value"])
    hero_color = _delta_color(hero)
    detail = (
        f"江浙沪 {_m(metrics, 'free_order_cnt')['value'] or 0:,.0f} 单运费恒为 0 元"
        f" · 实物订单 {_m(metrics, 'physical_order_cnt')['value'] or 0:,.0f} 单"
    )
    if hero["prev"] is not None:
        detail += f" · 上期 {_pct(hero['prev'])}"

    covered = window.get("covered_days", window["days"])
    if covered < window["days"]:
        subtitle = f"近 {window['days']} 日 · 数据实际覆盖 {covered} 天"
    else:
        tagline = copy.pick(copy.FREIGHT_TAGLINES, display_city + window["end"])
        subtitle = f"近 {window['days']} 日运费与履约战报 · {tagline}"

    if hero["delta"] is None:
        delta_label, hero_color = "上期无可比数据", DIM
    else:
        delta_label = f"{k.arrow(hero['delta'])} {k.delta_text(hero['kind'], hero['delta'])}  环比上期"

    peak = max(
        (_m(metrics, "free_order_cnt")["value"] or 0),
        (_m(metrics, "standard_order_cnt")["value"] or 0),
        (_m(metrics, "remote_order_cnt")["value"] or 0),
        1,
    )

    zone_parts: list[str] = []
    for index, (label, orders_key) in enumerate(ZONES):
        orders = _m(metrics, orders_key)["value"] or 0
        if label == "江浙沪包邮":
            avg_freight = 0.0
        elif label == "常规地区":
            avg_freight = _m(metrics, "standard_avg_freight")["value"] or 0
        else:
            avg_freight = _m(metrics, "remote_avg_freight")["value"] or 0
        zone_parts.append(_zone_row(940 + index * 66, label, orders, avg_freight, peak))

    missing = _m(metrics, "missing_logistics")
    anomalies = _m(metrics, "freight_anomalies")
    anomaly_text = (
        f"运费规则异常 {anomalies['value'] or 0:,.0f} 单"
        f" · 缺物流单号 {missing['value'] or 0:,.0f} 笔"
    )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        "<defs>",
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">',
        '<stop offset="0" stop-color="#04121A"/>',
        '<stop offset="0.55" stop-color="#0A1E26"/>',
        '<stop offset="1" stop-color="#102C38"/>',
        "</linearGradient>",
        '<linearGradient id="acc" x1="0" y1="0" x2="1" y2="0">',
        '<stop offset="0" stop-color="#7CF2D4"/>',
        '<stop offset="1" stop-color="#2FA8FF"/>',
        "</linearGradient>",
        '<linearGradient id="acc2" x1="0" y1="0" x2="1" y2="0">',
        '<stop offset="0" stop-color="#2FA8FF"/>',
        '<stop offset="1" stop-color="#5FE3C0"/>',
        "</linearGradient>",
        '<radialGradient id="glow" cx="0.82" cy="0.16" r="0.55">',
        '<stop offset="0" stop-color="#2FA8FF" stop-opacity="0.20"/>',
        '<stop offset="1" stop-color="#2FA8FF" stop-opacity="0"/>',
        "</radialGradient>",
        "</defs>",
        k.rect(0, 0, W, H, "url(#bg)"),
        k.rect(0, 0, W, H, "url(#glow)"),
        # 页眉
        k.text(PAD, 76, "数映 · 运费与履约战报", 24, TEAL, 600, letter=3),
        k.text(W - PAD, 76, f"{window['start']} — {window['end']}", 24, DIM, 400, "end"),
        k.rect(PAD, 102, W - 2 * PAD, 2, "rgba(255,255,255,0.10)"),
        # 标题
        k.text(PAD, 196, display_city, 72, INK, 700),
        k.text(PAD, 252, subtitle, 28, DIM, 400),
        # 主指标：包邮订单占比
        k.text(PAD, 330, "江浙沪包邮订单占比", 28, DIM, 400, letter=2),
        k.text(PAD, 470, hero_value.replace("%", ""), 150, "url(#acc)", 700),
        k.text(PAD + k.tw(hero_value.replace("%", ""), 150) + 16, 462, "%", 46, TEAL, 600),
        k.text(PAD, 534, delta_label, 34, hero_color, 600),
        k.text(PAD, 584, detail, 25, DIM, 400),
        # 三张指标卡
        _card(PAD, 636, _m(metrics, "free_order_cnt")),
        _card(PAD + 326, 636, _m(metrics, "remote_order_cnt")),
        _card(PAD + 652, 636, _m(metrics, "remote_avg_freight")),
        # 运费区分布
        k.text(PAD, 890, "运费区分布（按收货省份）", 26, DIM, 500, letter=1),
        k.text(
            W - PAD,
            888,
            f"运费收入 {k.num(_m(metrics, 'freight_income')['value'], '元')}",
            22,
            DIM,
            400,
            "end",
        ),
        *zone_parts,
        # 履约异常
        k.rect(PAD, 1116, W - 2 * PAD, 62, CARD, rx=14, stroke=STROKE),
        k.text(PAD + 24, 1154, "履约异常", 21, TEAL, 600, letter=1),
        k.text(PAD + 160, 1154, anomaly_text, 23, INK, 500),
        k.text(W - PAD - 24, 1154, "已取消订单未发货不计异常", 18, DIM, 400, "end"),
    ]

    if facts["top_freight_cities"]:
        rank = " · ".join(
            f"{item['name']} {item['freight'] / 1e4:.1f}万" for item in facts["top_freight_cities"]
        )
        parts.append(k.text(PAD, 1226, f"运费收入 TOP 城市　{rank}", 23, "rgba(230,246,244,0.82)", 400))

    source = facts["source"]
    parts += [
        k.rect(PAD, 1276, W - 2 * PAD, 1.5, "rgba(255,255,255,0.08)"),
        k.text(PAD, 1310, "规则：江浙沪（上海 / 江苏 / 浙江）包邮、运费恒为 0；偏远地区首重 18 元起", 19, DIM, 400),
        k.text(
            PAD,
            1344,
            f"数据来源：商城实物日表 ads_goods_city_day · metrics.json v{source['metrics_registry_version']}"
            f" · 生成于 {meta['generated_at']}",
            19,
            DIM,
            400,
        ),
        k.text(PAD, 1388, "数映 SHUYING", 18, "rgba(230,246,244,0.42)", 500, letter=4),
        k.text(W - PAD, 1388, "ecom-poster-agent", 17, "rgba(230,246,244,0.30)", 400, "end"),
        "</svg>",
    ]
    return "".join(parts)
