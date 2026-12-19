"""命令行入口：poster gen / poster metrics。"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from . import PRODUCT, __version__, db
from . import facts as facts_mod
from .templates import RENDERERS

W, H = 1080, 1440

MODE_TITLES = {
    "mall": "商城日报",
    "freight": "运费与履约战报",
    "card_refund": "权益卡退款战报",
    "brand": "品牌海报",
}

# 每个模板的主指标：CLI 用它打印一句话结论
MODE_HEROES = {
    "mall": "mall_gmv",
    "freight": "free_order_share",
    "card_refund": "card_refund_applies",
    "brand": "mall_gmv",
}


def _find_chrome() -> str | None:
    candidates = [
        os.environ.get("CHROME_BIN"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    for path in candidates:
        if path and Path(path).exists():
            return path
    return None


def export_png(svg: str, png_path: Path) -> tuple[bool, str]:
    """用无头 Chrome 把 SVG 截成 1080x1440 的 PNG。"""
    chrome = _find_chrome()
    if not chrome:
        return False, "未找到 Chrome，已跳过 PNG（SVG 可用浏览器打开）"
    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp) / "poster.html"
        html.write_text(
            "<!doctype html><meta charset=\"utf-8\">"
            "<style>html,body{margin:0;padding:0;background:#fff}svg{display:block}</style>"
            + svg,
            encoding="utf-8",
        )
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--window-size={W},{H}",
            f"--user-data-dir={tmp}/profile",
            f"--screenshot={png_path.resolve()}",
            f"file://{html}",
        ]
        proc = subprocess.run(cmd, capture_output=True, timeout=120)
        if proc.returncode != 0 or not png_path.exists():
            detail = proc.stderr.decode("utf-8", "ignore").strip() or "未知错误"
            return False, f"PNG 导出失败：{detail[:300]}"
    return True, ""


def _list_metrics() -> int:
    registry, version = facts_mod.load_registry()
    print(f"{PRODUCT} · 可用指标（口径注册表 v{version}）")
    print(f"{'id':24s}{'名称':12s}{'单位':6s}{'方向':6s}")
    for defn in facts_mod.METRICS:
        reg = registry.get(defn.id, {})
        name = defn.name or reg.get("name") or defn.id
        unit = defn.unit or reg.get("unit") or ""
        direction = "越高越好" if defn.higher_is_better else "越低越好"
        print(f"{defn.id:24s}{name:12s}{unit:6s}{direction}")
    return 0


def _generate(args) -> int:
    if args.days < 1:
        raise SystemExit("--days 必须 >= 1")

    conn = db.connect()
    try:
        try:
            data = facts_mod.build(conn, city=args.city, end=args.date, days=args.days)
        except ValueError as exc:
            raise SystemExit(f"生成失败：{exc}")
    finally:
        conn.close()

    meta = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
    svg = RENDERERS[args.mode](data, meta)

    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    stem = f"{args.mode}-{data['city']}-{data['window']['end']}"
    svg_path = outdir / f"{stem}.svg"
    svg_path.write_text(svg, encoding="utf-8")

    png_path = outdir / f"{stem}.png"
    png_ok, png_msg = (False, "已跳过")
    if not args.no_png:
        png_ok, png_msg = export_png(svg, png_path)

    manifest = {
        "product": PRODUCT,
        "repo": "ecom-poster-agent",
        "mode": args.mode,
        "city": data["city"],
        "window": data["window"],
        "previous": data["previous"],
        "source": data["source"],
        "metrics": data["metrics"],
        "generated_at": meta["generated_at"],
        "outputs": {"svg": str(svg_path), "png": str(png_path) if png_ok else None},
    }
    manifest_path = outdir / f"{stem}.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    hero = data["metrics"][MODE_HEROES[args.mode]]
    if hero["value"] is None:
        hero_value = "—"
    elif hero["kind"] == "ratio":
        hero_value = f"{hero['value'] * 100:,.1f}%"
    else:
        hero_value = f"{hero['value']:,.0f} {hero['unit']}".strip()
    print(f"{PRODUCT} · {MODE_TITLES[args.mode]}")
    print(f"  城市    {data['display_city']}")
    print(f"  窗口    {data['window']['start']} → {data['window']['end']}（近 {data['window']['days']} 天）")
    covered = data["window"].get("covered_days", data["window"]["days"])
    if covered < data["window"]["days"]:
        print(f"  提示    窗口内只有 {covered} 天有数据，海报已按实际覆盖标注")
    print(
        f"  {hero['name']}  {hero_value}"
        f"（{_arrow(hero['delta'])} {_delta(hero['delta'])} 环比）"
    )
    print(f"  SVG     {svg_path}")
    if png_ok:
        print(f"  PNG     {png_path}")
    else:
        print(f"  PNG     {png_msg}")
    print(f"  留痕    {manifest_path}")
    return 0


def _arrow(delta) -> str:
    if delta is None or abs(delta) < 1e-12:
        return "—"
    return "▲" if delta > 0 else "▼"


def _delta(delta) -> str:
    return "无可比" if delta is None else f"{delta * 100:+.1f}%"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="poster", description=f"{PRODUCT} · 用数据中台商城指标生成运营海报"
    )
    parser.add_argument("--version", action="version", version=f"{PRODUCT} {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("gen", help="生成海报")
    gen.add_argument(
        "--mode",
        choices=sorted(RENDERERS),
        default="mall",
        help="mall 商城日报 / freight 运费与履约 / card_refund 权益卡退款 / brand 品牌海报",
    )
    gen.add_argument("--city", default="all", help="城市全名（如 福州市）；all 表示全平台")
    gen.add_argument("--date", help="窗口结束日 YYYY-MM-DD，默认取最新分区")
    gen.add_argument("--days", type=int, default=7, help="窗口天数，比较期为紧邻其前的等长窗口")
    gen.add_argument("--out", default="out", help="输出目录")
    gen.add_argument("--no-png", action="store_true", help="只出 SVG，不调 Chrome")

    sub.add_parser("metrics", help="列出可用指标与口径方向")

    args = parser.parse_args(argv)
    if args.command == "metrics":
        return _list_metrics()
    return _generate(args)


if __name__ == "__main__":
    raise SystemExit(main())
