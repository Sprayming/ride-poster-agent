"""SVG 基础工具：转义、文本宽度估算、数字格式化。"""

from __future__ import annotations

import html

FONT = '"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif'


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def tw(text_value, size: float) -> float:
    """粗略估算文本宽度：CJK 按 1em，ASCII 按 0.56em。用于避免文字压边。"""
    total = 0.0
    for ch in str(text_value):
        total += 1.0 if ord(ch) > 0x2E80 else 0.56
    return total * size


def text(
    x,
    y,
    value,
    size=24,
    fill="#ffffff",
    weight=400,
    anchor="start",
    opacity=None,
    letter=0,
    family=FONT,
) -> str:
    attrs = [
        f'x="{x}"',
        f'y="{y}"',
        f'font-size="{size}"',
        f'fill="{fill}"',
        f'font-weight="{weight}"',
        f'text-anchor="{anchor}"',
        f'font-family={esc(family)}',
    ]
    if opacity is not None:
        attrs.append(f'opacity="{opacity}"')
    if letter:
        attrs.append(f'letter-spacing="{letter}"')
    return f"<text {' '.join(attrs)}>{esc(value)}</text>"


def rect(x, y, w, h, fill="none", rx=0, stroke=None, sw=1, opacity=None) -> str:
    attrs = [
        f'x="{x}"',
        f'y="{y}"',
        f'width="{w}"',
        f'height="{h}"',
        f'rx="{rx}"',
        f'fill="{fill}"',
    ]
    if stroke:
        attrs += [f'stroke="{stroke}"', f'stroke-width="{sw}"']
    if opacity is not None:
        attrs.append(f'opacity="{opacity}"')
    return f"<rect {' '.join(attrs)}/>"


def compact(value, unit: str):
    """把数值拆成「主数字 + 单位」，主数字用大字，单位用小字。"""
    if value is None:
        return "—", ""
    if unit == "ratio":
        return f"{value * 100:.1f}", "%"
    if abs(value) >= 1e8:
        return f"{value / 1e8:.2f}", "亿" + unit
    if abs(value) >= 1e4:
        return f"{value / 1e4:.1f}", "万" + unit
    if unit == "元":
        return f"{value:,.1f}", unit
    return f"{value:,.0f}", unit


def num(value, unit: str) -> str:
    main, suffix = compact(value, unit)
    return f"{main}{suffix}"


def delta_text(kind: str, delta) -> str:
    if delta is None:
        return "无可比"
    if kind == "ratio":
        return f"{delta * 100:+.2f}pp"
    return f"{delta * 100:+.1f}%"


def arrow(delta) -> str:
    if delta is None or abs(delta) < 1e-12:
        return "—"
    return "▲" if delta > 0 else "▼"


PUNCT = "，。、；：！？,.;:!?·"


def wrap_cn(value: str, limit: int) -> list[str]:
    """按字符数换行，优先在标点处断开，避免把句子切得太生硬。"""
    rest = str(value)
    lines: list[str] = []
    while len(rest) > limit:
        cut = limit
        for i in range(limit, max(0, limit - 5), -1):
            if rest[i - 1] in PUNCT:
                cut = i
                break
        lines.append(rest[:cut])
        rest = rest[cut:]
    if rest:
        lines.append(rest)
    return lines or [""]
