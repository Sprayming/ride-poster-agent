"""商城日报模板：深色数据卡，品类结构 + 运费收入一屏看完。"""

from __future__ import annotations

from .. import copy, svgkit as k

W, H = 1080, 1440
PAD = 64
INK = "#E9EEF8"
DIM = "#93A1B8"
AMBER = "#FFC45C"
GOOD = "#3DDC84"
BAD = "#FF6B6B"
CARD = "rgba(255,255,255,0.045)"
STROKE = "rgba(255,255,255,0.09)"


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


def _card(x: float, y: float, metric: dict) -> str:
    main, suffix = k.compact(metric["value"], metric["unit"])
    color = _delta_color(metric)
    parts = [
        k.rect(x, y, 300, 186, CARD, rx=20, stroke=STROKE),
        k.text(x + 30, y + 50, metric["name"], 23, DIM, 400),
        k.text(x + 30, y + 118, main, 48, INK, 700),
    ]
    suffix_x = x + 30 + k.tw(main, 48) + 8
    parts.append(k.text(suffix_x, y + 114, suffix, 24, AMBER, 600))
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


def _strip_item(x: float, metric: dict) -> str:
    main, suffix = k.compact(metric["value"], metric["unit"])
    color = _delta_color(metric)
    label = k.text(x, 900, metric["name"], 23, DIM, 400)
    value = k.text(x, 938, f"{main}{suffix}", 34, INK, 600)
    delta = k.text(
        x + 190,
        936,
        f"{k.arrow(metric['delta'])} {k.delta_text(metric['kind'], metric['delta'])}",
        21,
        color,
        500,
    )
    return label + value + delta


def _chart(daily: list[dict]) -> str:
    if not daily:
        return ""
    top, base = 1016, 1128
    chart_w = W - 2 * PAD
    count = len(daily)
    gap = 18 if count <= 10 else (6 if count <= 31 else 3)
    bar_w = min(84, (chart_w - gap * (count - 1)) / count)
    total = bar_w * count + gap * (count - 1)
    x0 = PAD + (chart_w - total) / 2
    peak = max(item["gmv"] for item in daily) or 1
    label_step = max(1, round(count / 8))

    parts = []
    for index, item in enumerate(daily):
        height = max(6, (base - top - 8) * item["gmv"] / peak)
        x = x0 + index * (bar_w + gap)
        y = base - height
        fill = "url(#acc)" if item["gmv"] >= peak else "#2E3C58"
        parts.append(k.rect(x, y, bar_w, height, fill, rx=6))
        if count <= 10:
            label, _ = k.compact(item["gmv"], "元")
            parts.append(k.text(x + bar_w / 2, y - 10, label, 19, INK, 400, "middle", 0.72))
        if count <= 10 or index % label_step == 0:
            parts.append(k.text(x + bar_w / 2, 1160, item["dt"][5:], 18, DIM, 400, "middle"))
    return "".join(parts)


def render(facts: dict, meta: dict) -> str:
    metrics = facts["metrics"]
    hero = _m(metrics, "mall_gmv")
    window = facts["window"]
    display_city = facts["display_city"]

    hero_num, hero_unit = k.compact(hero["value"], hero["unit"])
    hero_color = _delta_color(hero)

    suffix = f" · 覆盖 {metrics['active_cities']['value']} 城" if facts["city"] == "all" else ""
    prev_line = f"上期 {hero['prev']:,.0f} {hero['unit']}" if hero["prev"] else ""
    detail = f"精确 {hero['value']:,.0f} {hero['unit']}"
    if prev_line:
        detail += f" · {prev_line}"
    detail += suffix

    covered = window.get("covered_days", window["days"])
    if covered < window["days"]:
        subtitle = f"近 {window['days']} 日 · 数据实际覆盖 {covered} 天"
    else:
        tagline = copy.pick(copy.MALL_TAGLINES, display_city + window["end"])
        subtitle = f"近 {window['days']} 日商城日报 · {tagline}"

    if hero["delta"] is None:
        delta_label, hero_color = "上期无可比数据", DIM
    else:
        delta_label = f"{k.arrow(hero['delta'])} {k.delta_text(hero['kind'], hero['delta'])}  环比上期"

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        "<defs>",
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">',
        '<stop offset="0" stop-color="#070D18"/>',
        '<stop offset="0.55" stop-color="#0E1728"/>',
        '<stop offset="1" stop-color="#151F33"/>',
        "</linearGradient>",
        '<linearGradient id="acc" x1="0" y1="0" x2="1" y2="0">',
        '<stop offset="0" stop-color="#FFD07A"/>',
        '<stop offset="1" stop-color="#FF7A2F"/>',
        "</linearGradient>",
        '<radialGradient id="glow" cx="0.82" cy="0.16" r="0.55">',
        '<stop offset="0" stop-color="#FF9F45" stop-opacity="0.20"/>',
        '<stop offset="1" stop-color="#FF9F45" stop-opacity="0"/>',
        "</radialGradient>",
        "</defs>",
        k.rect(0, 0, W, H, "url(#bg)"),
        k.rect(0, 0, W, H, "url(#glow)"),
        # 页眉
        k.text(PAD, 76, "数映 · 商城日报", 24, AMBER, 600, letter=3),
        k.text(W - PAD, 76, f"{window['start']} — {window['end']}", 24, DIM, 400, "end"),
        k.rect(PAD, 102, W - 2 * PAD, 2, "rgba(255,255,255,0.10)"),
        # 标题
        k.text(PAD, 196, display_city, 72, INK, 700),
        k.text(PAD, 252, subtitle, 28, DIM, 400),
        # 主指标
        k.text(PAD, 330, "商城 GMV", 28, DIM, 400, letter=2),
        k.text(PAD, 470, hero_num, 150, "url(#acc)", 700),
        k.text(PAD + k.tw(hero_num, 150) + 16, 462, hero_unit, 46, AMBER, 600),
        k.text(PAD, 534, delta_label, 34, hero_color, 600),
        k.text(PAD, 584, detail, 25, DIM, 400),
        # 三张指标卡
        _card(PAD, 636, _m(metrics, "mall_orders")),
        _card(PAD + 326, 636, _m(metrics, "mall_avg_order")),
        _card(PAD + 652, 636, _m(metrics, "physical_share")),
        # 品类与运费
        _strip_item(PAD, _m(metrics, "physical_gmv")),
        _strip_item(PAD + 326, _m(metrics, "virtual_gmv")),
        _strip_item(PAD + 652, _m(metrics, "freight_income")),
        # 每日趋势
        k.text(PAD, 986, "每日商城 GMV", 26, DIM, 500, letter=1),
        k.text(
            W - PAD,
            984,
            f"峰值 {k.num(max((d['gmv'] for d in facts['daily']), default=0), '元')}",
            22,
            DIM,
            400,
            "end",
        ),
        _chart(facts["daily"]),
    ]

    if facts["top_cities"]:
        rank = " · ".join(
            f"{item['name']} {item['gmv'] / 1e4:.1f}万" for item in facts["top_cities"]
        )
        parts.append(k.text(PAD, 1200, f"GMV TOP 城市　{rank}", 24, "rgba(233,238,248,0.82)", 400))
    else:
        parts.append(
            k.text(
                PAD,
                1200,
                f"统计窗口 {window['start']} → {window['end']}，共 {window['days']} 天",
                24,
                "rgba(233,238,248,0.72)",
                400,
            )
        )

    source = facts["source"]
    parts += [
        k.rect(PAD, 1236, W - 2 * PAD, 1.5, "rgba(255,255,255,0.08)"),
        k.text(PAD, 1276, "数据来源：数据中台商城宽表（品类日表 / 实物日表 / 权益卡退款日表）", 19, DIM, 400),
        k.text(
            PAD,
            1310,
            f"口径：实物GMV=商品金额+运费；权益卡无物流、核销后不可退 · metrics.json v{source['metrics_registry_version']}",
            19,
            DIM,
            400,
        ),
        k.text(PAD, 1352, "数映 SHUYING", 18, "rgba(233,238,248,0.42)", 500, letter=4),
        k.text(
            W - PAD,
            1352,
            f"ecom-poster-agent · {meta['generated_at']}",
            17,
            "rgba(233,238,248,0.30)",
            400,
            "end",
        ),
        "</svg>",
    ]
    return "".join(parts)
