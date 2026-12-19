"""指标计算：把商城 ADS 层明细聚合成海报需要的口径与环比。

口径不另写一份——指标名与单位优先从数据中台的 conf/metrics.json 读取，
本文件只负责「怎么取数、怎么比」。

三张宽表：
- ads_mall_category_day   品牌 × 城市 × 品类（实物 / 权益卡）× 日，mall_gmv 是城市日全品类合计
- ads_goods_city_day      实物商品 × 子类 × 运费区（free / standard / remote）× 日
- ads_card_refund_city_day 权益卡退款申请 × 品牌 × 城市 × 日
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
    "category": "ads_mall_category_day",
    "goods": "ads_goods_city_day",
    "refund": "ads_card_refund_city_day",
}

# 履约异常只看一张明细表：实物订单必须发货，已取消订单未发货不算异常
ORDERS_TABLE = "dwd_goods_order"


def shift(dt: str, days: int) -> str:
    return (date.fromisoformat(dt) + timedelta(days=days)).isoformat()


def latest_dt(conn) -> str:
    row = query(conn, f"SELECT MAX(dt) AS dt FROM `{TABLES['category']}`")[0]
    return row["dt"]


def fetch(conn, table: str, start: str, end: str, city: str) -> list[dict]:
    sql = f"SELECT * FROM `{table}` WHERE dt BETWEEN %s AND %s"
    params: list = [start, end]
    if city and city != "all":
        sql += " AND city_name = %s"
        params.append(city)
    return query(conn, sql, params)


def _accumulate(bucket: dict, row: dict, skip: tuple[str, ...] = ()) -> None:
    for key, value in row.items():
        if key in skip or isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        bucket[key] = bucket.get(key, 0.0) + float(value)


def _sum(rows: list[dict], skip: tuple[str, ...] = ()) -> dict:
    total: dict = {}
    for row in rows:
        _accumulate(total, row, skip)
    return total


def _get(bucket: dict, key: str) -> float:
    return float(bucket.get(key) or 0.0)


def _ratio(numerator, denominator):
    return None if not denominator else numerator / denominator


def _split_category(rows: list[dict]) -> tuple[dict, dict, float]:
    """按品类拆分，同时把「城市日全品类合计」的 mall_gmv 去重后求和。

    mall_gmv 在同一 (dt, brand, city) 的各品类行上重复出现，直接 SUM 会翻倍。
    """
    total: dict = {}
    by_category: dict = {}
    mall: dict = {}
    for row in rows:
        category = row.get("category") or "unknown"
        bucket = by_category.setdefault(category, {})
        for target in (total, bucket):
            _accumulate(target, row, skip=("mall_gmv",))
        key = (row["dt"], row.get("brand"), row.get("city_name"))
        mall[key] = max(mall.get(key, 0.0), float(row.get("mall_gmv") or 0.0))
    return total, by_category, sum(mall.values())


def _by_zone(rows: list[dict]) -> dict:
    zones: dict = {}
    for row in rows:
        bucket = zones.setdefault(row.get("freight_zone") or "unknown", {})
        _accumulate(bucket, row)
    return zones


def _quality(conn, start: str, end: str, city: str, goods_rows: list[dict]) -> dict:
    """履约异常：运费规则违例 + 缺物流单号（已取消订单未发货不计）。"""
    anomalies = 0.0
    for row in goods_rows:
        orders = float(row.get("order_cnt") or 0)
        freight = float(row.get("freight_amount") or 0)
        zone = row.get("freight_zone")
        if zone == "free" and freight > 0:
            anomalies += orders
        elif zone == "remote" and freight <= 0:
            anomalies += orders

    sql = (
        f"SELECT COUNT(*) AS n FROM `{ORDERS_TABLE}` "
        "WHERE dt BETWEEN %s AND %s "
        "AND (logistics_no IS NULL OR logistics_no = '') "
        "AND order_status <> 'cancelled'"
    )
    params: list = [start, end]
    if city and city != "all":
        sql += " AND city_name = %s"
        params.append(city)
    missing = query(conn, sql, params)[0]["n"]
    return {"freight_anomalies": anomalies, "missing_logistics": float(missing or 0)}


@dataclass
class Agg:
    category: dict = field(default_factory=dict)
    by_category: dict = field(default_factory=dict)
    mall_gmv: float = 0.0
    zones: dict = field(default_factory=dict)
    goods: dict = field(default_factory=dict)
    refund: dict = field(default_factory=dict)
    quality: dict = field(default_factory=dict)
    cities: set = field(default_factory=set)

    def cat(self, name: str) -> dict:
        return self.by_category.get(name, {})

    def zone(self, name: str) -> dict:
        return self.zones.get(name, {})


@dataclass(frozen=True)
class MetricDef:
    id: str
    kind: str
    higher_is_better: bool
    fn: Callable[[Agg], float | None]
    name: str | None = None
    unit: str | None = None


def _zone(a: Agg, zone: str, key: str) -> float:
    return _get(a.zone(zone), key)


METRICS: list[MetricDef] = [
    # 商城大盘
    MetricDef("mall_gmv", "sum", True, lambda a: a.mall_gmv, name="商城GMV", unit="元"),
    MetricDef(
        "mall_orders",
        "sum",
        True,
        lambda a: _get(a.category, "order_cnt"),
        name="商城订单量",
        unit="单",
    ),
    MetricDef(
        "mall_avg_order",
        "sum",
        True,
        lambda a: _ratio(a.mall_gmv, _get(a.category, "order_cnt")),
        name="客单价",
        unit="元",
    ),
    MetricDef(
        "physical_gmv", "sum", True, lambda a: _get(a.cat("physical"), "gmv"), name="实物商品GMV", unit="元"
    ),
    MetricDef(
        "physical_share",
        "ratio",
        True,
        lambda a: _ratio(_get(a.cat("physical"), "gmv"), a.mall_gmv),
        name="实物GMV占比",
        unit="ratio",
    ),
    MetricDef(
        "virtual_gmv", "sum", True, lambda a: _get(a.cat("virtual"), "gmv"), name="权益卡GMV", unit="元"
    ),
    MetricDef(
        "virtual_share",
        "ratio",
        True,
        lambda a: _ratio(_get(a.cat("virtual"), "gmv"), a.mall_gmv),
        name="权益卡GMV占比",
        unit="ratio",
    ),
    MetricDef(
        "physical_order_cnt",
        "sum",
        True,
        lambda a: _get(a.cat("physical"), "order_cnt"),
        name="实物商品订单数",
        unit="单",
    ),
    MetricDef(
        "virtual_order_cnt",
        "sum",
        True,
        lambda a: _get(a.cat("virtual"), "order_cnt"),
        name="权益卡订单数",
        unit="单",
    ),
    MetricDef(
        "mall_refund_rate",
        "ratio",
        False,
        lambda a: _ratio(_get(a.category, "refund_orders"), _get(a.category, "order_cnt")),
        name="商城退款率",
        unit="ratio",
    ),
    MetricDef(
        "physical_refund_amount",
        "sum",
        False,
        lambda a: _get(a.cat("physical"), "refund_amount"),
        name="实物退款金额",
        unit="元",
    ),
    MetricDef(
        "goods_amount",
        "sum",
        True,
        lambda a: _get(a.goods, "goods_amount"),
        name="实物商品金额",
        unit="元",
    ),
    # 运费与履约
    MetricDef(
        "freight_income",
        "sum",
        True,
        lambda a: _get(a.goods, "freight_amount"),
        name="运费收入",
        unit="元",
    ),
    MetricDef(
        "avg_freight_fee",
        "sum",
        False,
        lambda a: _ratio(_get(a.goods, "freight_amount"), _get(a.goods, "order_cnt")),
        name="单均运费",
        unit="元",
    ),
    MetricDef(
        "freight_ratio",
        "ratio",
        False,
        lambda a: _ratio(_get(a.goods, "freight_amount"), _get(a.goods, "gmv")),
        name="运费占实物GMV",
        unit="ratio",
    ),
    MetricDef(
        "free_order_cnt", "sum", True, lambda a: _zone(a, "free", "order_cnt"), name="江浙沪包邮订单", unit="单"
    ),
    MetricDef(
        "free_order_share",
        "ratio",
        True,
        lambda a: _ratio(_zone(a, "free", "order_cnt"), _get(a.goods, "order_cnt")),
        name="包邮订单占比",
        unit="ratio",
    ),
    MetricDef(
        "free_freight", "sum", False, lambda a: _zone(a, "free", "freight_amount"), name="包邮区运费", unit="元"
    ),
    MetricDef(
        "standard_order_cnt",
        "sum",
        True,
        lambda a: _zone(a, "standard", "order_cnt"),
        name="常规地区订单",
        unit="单",
    ),
    MetricDef(
        "remote_order_cnt", "sum", True, lambda a: _zone(a, "remote", "order_cnt"), name="偏远地区订单", unit="单"
    ),
    MetricDef(
        "standard_avg_freight",
        "sum",
        False,
        lambda a: _ratio(_zone(a, "standard", "freight_amount"), _zone(a, "standard", "order_cnt")),
        name="常规单均运费",
        unit="元",
    ),
    MetricDef(
        "remote_avg_freight",
        "sum",
        False,
        lambda a: _ratio(_zone(a, "remote", "freight_amount"), _zone(a, "remote", "order_cnt")),
        name="偏远单均运费",
        unit="元",
    ),
    MetricDef(
        "missing_logistics",
        "sum",
        False,
        lambda a: _get(a.quality, "missing_logistics"),
        name="缺物流单号",
        unit="笔",
    ),
    MetricDef(
        "freight_anomalies",
        "sum",
        False,
        lambda a: _get(a.quality, "freight_anomalies"),
        name="运费规则异常",
        unit="单",
    ),
    # 权益卡退款
    MetricDef(
        "card_refund_applies",
        "sum",
        False,
        lambda a: _get(a.refund, "apply_cnt"),
        name="权益卡退款申请量",
        unit="笔",
    ),
    MetricDef(
        "card_refund_orders",
        "sum",
        True,
        lambda a: _get(a.refund, "approved_cnt"),
        name="权益卡退款通过量",
        unit="笔",
    ),
    MetricDef(
        "card_refund_rate",
        "ratio",
        True,
        lambda a: _ratio(_get(a.refund, "approved_cnt"), _get(a.refund, "apply_cnt")),
        name="权益卡退款通过率",
    ),
    MetricDef(
        "card_redeem_reject_cnt",
        "sum",
        False,
        lambda a: _get(a.refund, "rejected_redeem_cnt"),
        name="核销后拒退笔数",
        unit="笔",
    ),
    MetricDef(
        "redeem_reject_share",
        "ratio",
        False,
        lambda a: _ratio(_get(a.refund, "rejected_redeem_cnt"), _get(a.refund, "apply_cnt")),
        name="核销后拒退占比",
        unit="ratio",
    ),
    MetricDef(
        "card_refund_amount",
        "sum",
        False,
        lambda a: _get(a.refund, "refund_amount"),
        name="权益卡退款金额",
        unit="元",
    ),
    MetricDef(
        "card_refund_apply_amount",
        "sum",
        False,
        lambda a: _get(a.refund, "apply_amount"),
        name="权益卡申请退款金额",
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
    category_rows = fetch(conn, TABLES["category"], start, end, city)
    goods_rows = fetch(conn, TABLES["goods"], start, end, city)
    refund_rows = fetch(conn, TABLES["refund"], start, end, city)

    total, by_category, mall_gmv = _split_category(category_rows)
    return Agg(
        category=total,
        by_category=by_category,
        mall_gmv=mall_gmv,
        zones=_by_zone(goods_rows),
        goods=_sum(goods_rows),
        refund=_sum(refund_rows),
        quality=_quality(conn, start, end, city, goods_rows),
        cities={r["city_name"] for r in category_rows if (r.get("order_cnt") or 0) > 0},
    )


def _delta(kind: str, current, previous):
    if current is None or previous is None or previous == 0:
        return None
    if kind == "ratio":
        return current - previous
    return (current - previous) / abs(previous)


def _daily(category_rows, goods_rows, refund_rows) -> list[dict]:
    daily_map: dict = {}

    def item(dt: str) -> dict:
        return daily_map.setdefault(
            dt,
            {"dt": dt, "gmv": 0.0, "orders": 0.0, "freight": 0.0, "applies": 0.0, "rejected_redeem": 0.0},
        )

    for row in category_rows:
        bucket = item(row["dt"])
        bucket["gmv"] += float(row.get("gmv") or 0)
        bucket["orders"] += float(row.get("order_cnt") or 0)
    for row in goods_rows:
        item(row["dt"])["freight"] += float(row.get("freight_amount") or 0)
    for row in refund_rows:
        bucket = item(row["dt"])
        bucket["applies"] += float(row.get("apply_cnt") or 0)
        bucket["rejected_redeem"] += float(row.get("rejected_redeem_cnt") or 0)
    return [daily_map[key] for key in sorted(daily_map)]


def _rank(rows: list[dict], key: str, amount: str, limit: int = 3) -> list[dict]:
    by_city: dict = {}
    for row in rows:
        name = row.get("city_name")
        if not name or name == "#N/A":
            continue
        bucket = by_city.setdefault(name, {"name": name, key: 0.0})
        bucket[key] += float(row.get(amount) or 0)
    return sorted(by_city.values(), key=lambda x: -x[key])[:limit]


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

    category_rows = fetch(conn, TABLES["category"], start, end, city)
    goods_rows = fetch(conn, TABLES["goods"], start, end, city)
    refund_rows = fetch(conn, TABLES["refund"], start, end, city)
    if not category_rows:
        raise ValueError(f"城市「{city}」在 {start} ~ {end} 没有商城数据")

    daily = _daily(category_rows, goods_rows, refund_rows)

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
        "top_cities": _rank(category_rows, "gmv", "gmv") if city == "all" else [],
        "top_freight_cities": _rank(goods_rows, "freight", "freight_amount") if city == "all" else [],
        "top_refund_cities": _rank(refund_rows, "applies", "apply_cnt") if city == "all" else [],
        "source": {
            "database": os.environ.get("MYSQL_DATABASE", "ecom_platform"),
            "tables": list(TABLES.values()),
            "metrics_registry_version": registry_version,
        },
    }
