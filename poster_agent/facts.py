"""指标计算：把 ADS 层明细聚合成海报需要的口径与环比。

口径不另写一份——指标名与单位优先从数据中台的 conf/metrics.json 读取，
本文件只负责「怎么取数、怎么比」。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from .db import PLATFORM_DIR, query

TABLES = {
    "city": "ads_city_day",
    "funnel": "ads_order_funnel_day",
    "marketing": "ads_marketing_city_day",
    "card": "ads_card_revenue_city_day",
    "bill": "ads_bill_city_day",
}


def shift(dt: str, days: int) -> str:
    return (date.fromisoformat(dt) + timedelta(days=days)).isoformat()


def latest_dt(conn) -> str:
    row = query(conn, f"SELECT MAX(dt) AS dt FROM `{TABLES['city']}`")[0]
    return row["dt"]


def fetch(conn, table: str, start: str, end: str, city: str) -> list[dict]:
    sql = f"SELECT * FROM `{table}` WHERE dt BETWEEN %s AND %s"
    params: list = [start, end]
    if city and city != "all":
        sql += " AND city_name = %s"
        params.append(city)
    return query(conn, sql, params)


def _sum(rows: list[dict]) -> dict:
    total: dict = {}
    for row in rows:
        for key, value in row.items():
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)):
                total[key] = total.get(key, 0.0) + float(value)
    return total


def _get(bucket: dict, key: str) -> float:
    return float(bucket.get(key) or 0.0)


def _ratio(numerator, denominator):
    return None if not denominator else numerator / denominator


@dataclass
class Agg:
    city: dict = field(default_factory=dict)
    funnel: dict = field(default_factory=dict)
    marketing: dict = field(default_factory=dict)
    card: dict = field(default_factory=dict)
    bill: dict = field(default_factory=dict)
    cities: set = field(default_factory=set)


@dataclass(frozen=True)
class MetricDef:
    id: str
    kind: str
    higher_is_better: bool
    fn: Callable[[Agg], float | None]
    name: str | None = None
    unit: str | None = None


METRICS: list[MetricDef] = [
    MetricDef("completed_orders", "sum", True, lambda a: _get(a.city, "completed_orders")),
    MetricDef("gmv", "sum", True, lambda a: _get(a.city, "gmv")),
    MetricDef(
        "avg_price",
        "sum",
        True,
        lambda a: _ratio(_get(a.city, "gmv"), _get(a.city, "completed_orders")),
    ),
    MetricDef("completed_drivers", "sum", True, lambda a: _get(a.city, "completed_drivers")),
    MetricDef(
        "online_hours", "sum", True, lambda a: _get(a.city, "online_hours"), name="在线时长", unit="小时"
    ),
    MetricDef("request_cnt", "sum", True, lambda a: _get(a.funnel, "request_cnt")),
    MetricDef(
        "answer_rate",
        "ratio",
        True,
        lambda a: _ratio(_get(a.funnel, "answered_cnt"), _get(a.funnel, "request_cnt")),
    ),
    MetricDef(
        "deal_rate",
        "ratio",
        True,
        lambda a: _ratio(_get(a.funnel, "completed_cnt"), _get(a.funnel, "request_cnt")),
    ),
    MetricDef(
        "cancel_rate",
        "ratio",
        False,
        lambda a: _ratio(
            _get(a.funnel, "driver_cancel_cnt") + _get(a.funnel, "passenger_cancel_cnt"),
            _get(a.funnel, "completed_cnt")
            + _get(a.funnel, "driver_cancel_cnt")
            + _get(a.funnel, "passenger_cancel_cnt"),
        ),
    ),
    MetricDef(
        "complete_rate",
        "ratio",
        True,
        lambda a: _ratio(_get(a.funnel, "completed_cnt"), _get(a.funnel, "answered_cnt")),
    ),
    MetricDef("coupon_redeem_orders", "sum", True, lambda a: _get(a.city, "coupon_redeem_orders")),
    MetricDef(
        "coupon_redeem_share",
        "ratio",
        True,
        lambda a: _ratio(_get(a.city, "coupon_redeem_gmv"), _get(a.city, "gmv")),
    ),
    MetricDef(
        "marketing_subsidy_rate",
        "ratio",
        False,
        lambda a: _ratio(_get(a.marketing, "reward_amount"), _get(a.marketing, "gmv")),
    ),
    MetricDef("card_sale_revenue", "sum", True, lambda a: _get(a.card, "sale_revenue")),
    MetricDef(
        "card_net_margin",
        "ratio",
        True,
        lambda a: _ratio(_get(a.card, "net_revenue"), _get(a.card, "sale_revenue")),
    ),
    MetricDef(
        "bill_net_revenue",
        "sum",
        True,
        lambda a: _get(a.bill, "net_revenue"),
        name="核心客运收入",
        unit="元",
    ),
    MetricDef("active_cities", "count", True, lambda a: len(a.cities), name="覆盖城市", unit="城"),
]


def load_registry() -> tuple[dict, str | None]:
    path = Path(
        os.environ.get("POSTER_METRICS_JSON") or (PLATFORM_DIR / "conf" / "metrics.json")
    )
    if not path.is_file():
        return {}, None
    data = json.loads(path.read_text(encoding="utf-8"))
    return {m["id"]: m for m in data.get("metrics", [])}, data.get("version")


def _aggregate(conn, start: str, end: str, city: str) -> Agg:
    city_rows = fetch(conn, TABLES["city"], start, end, city)
    return Agg(
        city=_sum(city_rows),
        funnel=_sum(fetch(conn, TABLES["funnel"], start, end, city)),
        marketing=_sum(fetch(conn, TABLES["marketing"], start, end, city)),
        card=_sum(fetch(conn, TABLES["card"], start, end, city)),
        bill=_sum(fetch(conn, TABLES["bill"], start, end, city)),
        cities={r["city_name"] for r in city_rows if (r.get("completed_orders") or 0) > 0},
    )


def _delta(kind: str, current, previous):
    if current is None or previous is None or previous == 0:
        return None
    if kind == "ratio":
        return current - previous
    return (current - previous) / abs(previous)


def build(conn, city: str = "all", end: str | None = None, days: int = 7) -> dict:
    end = end or latest_dt(conn)
    start = shift(end, -(days - 1))
    prev_end = shift(start, -1)
    prev_start = shift(prev_end, -(days - 1))

    current = _aggregate(conn, start, end, city)
    previous = _aggregate(conn, prev_start, prev_end, city)
    registry, registry_version = load_registry()

    metrics = {}
    for defn in METRICS:
        cur = defn.fn(current)
        prev = defn.fn(previous)
        reg = registry.get(defn.id, {})
        metrics[defn.id] = {
            "id": defn.id,
            "name": defn.name or reg.get("name") or defn.id,
            "unit": defn.unit or reg.get("unit") or "",
            "kind": defn.kind,
            "higher_is_better": defn.higher_is_better,
            "value": cur,
            "prev": prev,
            "delta": _delta(defn.kind, cur, prev),
        }

    daily_map: dict = {}
    city_rows = fetch(conn, TABLES["city"], start, end, city)
    for row in city_rows:
        item = daily_map.setdefault(row["dt"], {"dt": row["dt"], "orders": 0.0, "gmv": 0.0})
        item["orders"] += float(row.get("completed_orders") or 0)
        item["gmv"] += float(row.get("gmv") or 0)
    daily = [daily_map[key] for key in sorted(daily_map)]

    top_cities: list[dict] = []
    if city == "all":
        by_city: dict = {}
        for row in city_rows:
            item = by_city.setdefault(row["city_name"], {"name": row["city_name"], "orders": 0.0})
            item["orders"] += float(row.get("completed_orders") or 0)
        top_cities = sorted(by_city.values(), key=lambda x: -x["orders"])[:3]

    if not city_rows:
        raise ValueError(f"城市「{city}」在 {start} ~ {end} 没有数据")

    return {
        "product": "数映",
        "city": city,
        "display_city": "全平台" if city == "all" else city,
        "window": {
            "start": start,
            "end": end,
            "days": days,
            "covered_days": len(daily),
        },
        "previous": {"start": prev_start, "end": prev_end},
        "metrics": metrics,
        "daily": daily,
        "top_cities": top_cities,
        "source": {
            "database": os.environ.get("MYSQL_DATABASE", "ride_platform"),
            "tables": list(TABLES.values()),
            "metrics_registry_version": registry_version,
        },
    }
