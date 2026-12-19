"""权益卡退款战报模板：申请量、通过率、核销后拒退，两条业务规则前置。"""

from __future__ import annotations

from .. import copy, svgkit as k

W, H = 1080, 1440
PAD = 64
INK = "#F3EAF7"
DIM = "#A99BB8"
ROSE = "#FF8FA8"
GOOD = "#3DDC84"
BAD = "#FF6B6B"
CARD = "rgba(255,255,255,0.05)"
STROKE = "rgba(255,255,255,0.10)"

RULES = [
    "核销后不可退：{reject} 笔已核销的退款申请被拒，占全部申请 {share}",
    "江浙沪包邮：实物订单运费恒为 0 元，退款只退商品金额、不退运费",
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
    parts.append(k.text(suffix_x, y + 114, suffix, 24, ROSE, 600))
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


def _rule_row(y: float, index: int, content: str) -> str:
    return "".join(
        [
            k.rect(PAD, y, W - 2 * PAD, 52, CARD, rx=12, stroke=STROKE),
            k.text(PAD + 22, y + 34, f"规则 {index:02d}", 19, ROSE, 600, letter=1),
            k.text(PAD + 126, y + 34, content, 22, INK, 400),
        ]
    )


def _chart(daily: list[dict]) -> str:
    if not daily:
        return ""
    top, base = 1050, 1160
    chart_w = W - 2 * PAD
    count = len(daily)
    gap = 18 if count <= 10 else (6 if count <= 31 else 3)
    bar_w = min(84, (chart_w - gap * (count - 1)) / count)
    total = bar_w * count + gap * (count - 1)
    x0 = PAD + (chart_w - total) / 2
    peak = max(item["applies"] for item in daily) or 1
    label_step = max(1, round(count / 8))

    parts = []
    for index, item in enumerate(daily):
        height = max(6, (base - top - 8) * item["applies"] / peak)
        x = x0 + index * (bar_w + gap)
        y = base - height
        fill = "url(#acc)" if item["applies"] >= peak else "#372B47"
        parts.append(k.rect(x, y, bar_w, height, fill, rx=6))
        if count <= 10:
            parts.append(
                k.text(x + bar_w / 2, y - 10, f"{item['applies']:,.0f}", 19, INK, 400, "middle", 0.72)
            )
        if count <= 10 or index % label_step == 0:
            parts.append(k.text(x + bar_w / 2, 1190, item["dt"][5:], 18, DIM, 400, "middle"))
    return "".join(parts)


def render(facts: dict, meta: dict) -> str:
    metrics = facts["metrics"]
    hero = _m(metrics, "card_refund_applies")
    window = facts["window"]
    display_city = facts["display_city"]

    hero_num, hero_unit = k.compact(hero["value"], hero["unit"])
    hero_color = _delta_color(hero)

    approved = _m(metrics, "card_refund_orders")["value"] or 0
    refund_amount = _m(metrics, "card_refund_amount")["value"] or 0
    reject = _m(metrics, "card_redeem_reject_cnt")["value"] or 0
    reject_share = _m(metrics, "redeem_reject_share")["value"]

    detail = f"通过 {approved:,.0f} 笔 · 退款 {refund_amount:,.0f} 元"
    if hero["prev"]:
        detail += f" · 上期申请 {hero['prev']:,.0f} 笔"

    covered = window.get("covered_days", window["days"])
    if covered < window["days"]:
        subtitle = f"近 {window['days']} 日 · 数据实际覆盖 {covered} 天"
    else:
        tagline = copy.pick(copy.REFUND_TAGLINES, display_city + window["end"])
        subtitle = f"近 {window['days']} 日权益卡退款战报 · {tagline}"

    if hero["delta"] is None:
        delta_label, hero_color = "上期无可比数据", DIM
    else:
        delta_label = f"{k.arrow(hero['delta'])} {k.delta_text(hero['kind'], hero['delta'])}  环比上期"

    rules = [
        RULES[0].format(reject=f"{reject:,.0f}", share=_pct(reject_share)),
        RULES[1],
    ]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        "<defs>",
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">',
        '<stop offset="0" stop-color="#0B0A18"/>',
        '<stop offset="0.55" stop-color="#151029"/>',
        '<stop offset="1" stop-color="#211538"/>',
        "</linearGradient>",
        '<linearGradient id="acc" x1="0" y1="0" x2="1" y2="0">',
        '<stop offset="0" stop-color="#FFB3C4"/>',
        '<stop offset="1" stop-color="#B07CFF"/>',
        "</linearGradient>",
        '<radialGradient id="glow" cx="0.82" cy="0.16" r="0.55">',
        '<stop offset="0" stop-color="#B07CFF" stop-opacity="0.22"/>',
        '<stop offset="1" stop-color="#B07CFF" stop-opacity="0"/>',
        "</radialGradient>",
        "</defs>",
        k.rect(0, 0, W, H, "url(#bg)"),
        k.rect(0, 0, W, H, "url(#glow)"),
        # 页眉
        k.text(PAD, 76, "数映 · 权益卡退款战报", 24, ROSE, 600, letter=3),
        k.text(W - PAD, 76, f"{window['start']} — {window['end']}", 24, DIM, 400, "end"),
        k.rect(PAD, 102, W - 2 * PAD, 2, "rgba(255,255,255,0.10)"),
        # 标题
        k.text(PAD, 196, display_city, 72, INK, 700),
        k.text(PAD, 252, subtitle, 28, DIM, 400),
        # 主指标
        k.text(PAD, 330, "权益卡退款申请量", 28, DIM, 400, letter=2),
        k.text(PAD, 470, hero_num, 150, "url(#acc)", 700),
        k.text(PAD + k.tw(hero_num, 150) + 16, 462, hero_unit, 46, ROSE, 600),
        k.text(PAD, 534, delta_label, 34, hero_color, 600),
        k.text(PAD, 584, detail, 25, DIM, 400),
        # 三张指标卡
        _card(PAD, 636, _m(metrics, "card_refund_rate")),
        _card(PAD + 326, 636, _m(metrics, "card_redeem_reject_cnt")),
        _card(PAD + 652, 636, _m(metrics, "card_refund_amount")),
        # 两条业务规则
        _rule_row(852, 1, rules[0]),
        _rule_row(916, 2, rules[1]),
        # 每日申请量
        k.text(PAD, 1010, "每日退款申请量", 26, DIM, 500, letter=1),
        k.text(
            W - PAD,
            1008,
            f"峰值 {max((d['applies'] for d in facts['daily']), default=0):,.0f} 笔",
            22,
            DIM,
            400,
            "end",
        ),
        _chart(facts["daily"]),
    ]

    if facts["top_refund_cities"]:
        rank = " · ".join(
            f"{item['name']} {item['applies']:,.0f}笔" for item in facts["top_refund_cities"]
        )
        parts.append(k.text(PAD, 1232, f"申请量 TOP 城市　{rank}", 23, "rgba(243,234,247,0.82)", 400))
    else:
        parts.append(
            k.text(
                PAD,
                1232,
                f"统计窗口 {window['start']} → {window['end']}，共 {window['days']} 天",
                23,
                "rgba(243,234,247,0.72)",
                400,
            )
        )

    source = facts["source"]
    parts += [
        k.rect(PAD, 1258, W - 2 * PAD, 1.5, "rgba(255,255,255,0.08)"),
        k.text(PAD, 1292, "权益卡为虚拟商品：无物流，核销后不可退（被拒申请计入核销后拒退）", 19, DIM, 400),
        k.text(
            PAD,
            1326,
            f"数据来源：ads_card_refund_city_day · ads_mall_category_day · metrics.json v{source['metrics_registry_version']}",
            19,
            DIM,
            400,
        ),
        k.text(PAD, 1374, "数映 SHUYING", 18, "rgba(243,234,247,0.42)", 500, letter=4),
        k.text(
            W - PAD,
            1374,
            f"ecom-poster-agent · {meta['generated_at']}",
            17,
            "rgba(243,234,247,0.30)",
            400,
            "end",
        ),
        "</svg>",
    ]
    return "".join(parts)
