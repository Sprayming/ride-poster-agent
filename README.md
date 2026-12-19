# 数映 · ecom-poster-agent

用数据中台 ADS 层的商城指标生成运营海报/战报。四个模板共用一条链路
（取数 → 算指标 → 环比 → 文案 → 排版 → 出图 → 留痕），只在「模板 + 文案策略」上分叉。

```bash
.venv/bin/python -m poster_agent.cli gen --mode mall        --city all --days 7
.venv/bin/python -m poster_agent.cli gen --mode freight     --city all --days 7
.venv/bin/python -m poster_agent.cli gen --mode card_refund --city all --days 7
.venv/bin/python -m poster_agent.cli gen --mode brand       --city 福州市 --days 7
```

## 四种产出

| 模式 | 产物 | 典型场景 | 主指标 |
|---|---|---|---|
| `mall` | 深色商城日报：商城 GMV + 环比、订单量 / 客单价 / 实物占比、实物与权益卡 GMV、运费收入、每日 GMV、GMV TOP 城市 | 商城日报 / 周报、大促复盘 | 商城 GMV |
| `freight` | 深色运费与履约战报：江浙沪包邮订单占比、三个运费区的订单量与单均运费、运费收入、履约异常提示 | 运费规则复盘、履约巡检 | 包邮订单占比 |
| `card_refund` | 深紫权益卡退款战报：申请量、通过率、核销后拒退笔数、退款金额，两条业务规则前置 | 售后 / 退款专项复盘 | 退款申请量 |
| `brand` | 浅色暖调品牌海报：一句 slogan + 一个商城高光数字 + 三个数据胶囊 | 开城、节日、大促 | 商城 GMV |

海报固定 1080×1440，同时输出 SVG（矢量、可改字）和 PNG（直接用）。

## 快速开始

前置：Python ≥ 3.9、可访问数据中台 MySQL（库名 `ecom_platform`）、本机有 Chrome（只为导出 PNG）。

```bash
cd ecom-poster-agent
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

cp .env.example .env        # 示例默认全部注释，复制后不改变任何连接参数
.venv/bin/python -m poster_agent.cli metrics
```

`metrics` 会列出当前可用的指标、单位和方向（越高越好 / 越低越好），不连库也能跑。

## 命令行

```
poster gen     生成海报
poster metrics 列出可用指标
```

`gen` 的参数：

| 参数 | 默认 | 说明 |
|---|---|---|
| `--mode` | `mall` | `mall` 商城日报 / `freight` 运费与履约 / `card_refund` 权益卡退款 / `brand` 品牌海报 |
| `--city` | `all` | 城市全名（如 `福州市`，要和 ADS 表里的 `city_name` 一致）；`all` 为全平台 |
| `--date` | 最新分区 | 窗口结束日 `YYYY-MM-DD` |
| `--days` | `7` | 窗口天数；比较期是紧邻其前、等长的窗口 |
| `--out` | `out` | 输出目录 |
| `--no-png` | 关 | 只出 SVG，不调 Chrome |

示例：

```bash
# 全平台近 7 日商城日报（默认取最新分区）
.venv/bin/python -m poster_agent.cli gen --mode mall --city all --days 7

# 全平台全周期运费与履约战报
.venv/bin/python -m poster_agent.cli gen --mode freight --city all --date 2026-10-08 --days 69

# 单城市权益卡退款战报
.venv/bin/python -m poster_agent.cli gen --mode card_refund --city 福州市 --days 7

# 单城市品牌海报
.venv/bin/python -m poster_agent.cli gen --mode brand --city 福州市 --days 7

# 只出矢量图
.venv/bin/python -m poster_agent.cli gen --mode mall --no-png
```

## 产出与留痕

每次生成在 `out/` 下落三个同名文件：

```
out/mall-all-2026-10-08.svg    矢量海报，可直接改字改色
out/mall-all-2026-10-08.png    1080×1440 位图
out/mall-all-2026-10-08.json   本次运行的 manifest
```

manifest 记录窗口、比较期、数据源和每个指标的 `value / prev / delta`，海报上的
每个数字都能逐项回溯：

```json
{
  "mode": "mall",
  "city": "all",
  "window":   { "start": "2026-08-01", "end": "2026-10-08", "days": 69, "covered_days": 69 },
  "previous": { "start": "2026-05-24", "end": "2026-07-31" },
  "source": {
    "database": "ecom_platform",
    "tables": ["ads_mall_category_day", "ads_goods_city_day", "ads_card_refund_city_day"],
    "metrics_registry_version": "2.2.0"
  },
  "metrics": {
    "mall_gmv": { "value": 2748025.89, "prev": 0.0, "delta": null }
  }
}
```

## 数据从哪来

只读数据中台商城 ADS 层，不写任何表：

| 指标族 | ADS 表 | 口径要点 |
|---|---|---|
| 品类 GMV、实物 / 权益卡结构、退款率 | `ads_mall_category_day` | 按品牌 × 城市 × 品类 × 日；`mall_gmv` 是城市日全品类合计，取数时按 `(dt, brand, city)` 去重后再求和，避免翻倍 |
| 实物订单、运费区、单均运费、运费率 | `ads_goods_city_day` | 按运费区 `free` / `standard` / `remote` 拆分，运费区按收货省份判定 |
| 权益卡退款申请、通过率、核销后拒退 | `ads_card_refund_city_day` | 申请、通过、被拒、因核销被拒、退款金额逐日汇总 |
| 缺物流单号 | `dwd_goods_order` | 只统计非取消订单（取消单未发货，不算异常），仅取一个 COUNT |

两条业务规则直接写进指标和文案：

1. **江浙沪包邮**：上海 / 江苏 / 浙江按收货省份判定包邮，运费恒为 0；
   偏远地区（新疆 / 西藏 / 青海 / 内蒙古 / 宁夏 / 甘肃 / 海南）首重 18 元起收运费。
   海报上「包邮区运费」应恒为 0 元，运费规则异常应恒为 0 单。
2. **权益卡核销后不可退**：权益卡是虚拟商品、无物流，已核销的退款申请一律被拒，
   计入 `rejected_redeem_cnt`；实物退款只退商品金额，不退运费。

口径不另写一份：指标名与单位优先从 `../ecom-data-platform/conf/metrics.json` 读取，
`poster_agent/facts.py` 只定义「怎么取数、怎么算」。比值类指标（占比、通过率等）
的环比用百分点（pp），其余用百分比；涨跌颜色由 `higher_is_better` 决定，
所以「运费规则异常上升」显示为红色。

## 目录

```
poster_agent/
  __init__.py       产品名与版本
  cli.py            命令行、PNG 导出、manifest
  db.py             MySQL 只读连接（复用中台 .env）
  facts.py          窗口计算、指标定义、环比、明细聚合
  copy.py           确定性文案模板
  svgkit.py         转义、文本宽度估算、数字格式化
  templates/
    mall.py         商城日报模板
    freight.py      运费与履约战报模板
    card_refund.py  权益卡退款战报模板
    brand.py        品牌模板
out/                产出（已 gitignore）
```

## 怎么扩展

**加一个指标**

1. 在 `facts.METRICS` 里加一条 `MetricDef`，`id` 尽量对齐 `metrics.json`，名称和单位会自动带出；
2. 在模板里用 `_m(metrics, "your_id")` 取；
3. `poster metrics` 确认单位和方向。

**加一类海报**

1. 新建 `templates/xxx.py`，实现 `render(facts, meta) -> str`，返回完整 SVG；
2. 在 `templates/__init__.py` 的 `RENDERERS` 注册，并在 `cli.py` 的 `MODE_TITLES` / `MODE_HEROES` 补一条；
3. `--mode xxx` 立即可用。

尺寸常量目前各模板各写一份（都是 1080×1440），新增模板请保持一致。

**换文案**

`copy.py` 是确定性模板：同一城市 + 同一日期永远得到同一句，方便审稿和复现。
要接 LLM，替换 `brand_slogan()` 即可，建议保留模板作为兜底和离线默认。

## 行为与边界

- `--date` 不传时取 `ads_mall_category_day` 的最新分区；写这份文档时库内数据截至 2026-10-08。
- 窗口内数据不足（例如起始日之前没有分区）时，`covered_days` 会小于 `days`，
  海报副标题改成「数据实际覆盖 N 天」，CLI 同时打印提示，不会谎报「近 7 日」。
- 比较期无数据时环比显示「上期无可比」，不硬凑百分比。
- 城市名不存在或窗口内无数据时直接报错并以退出码 1 结束，不生成空海报。
- PNG 依赖本机 Chrome（macOS 默认路径，其次 `google-chrome` / `chromium`，可用
  `CHROME_BIN` 指定）；找不到时只出 SVG 并提示。
- 只读、单机、无 Web 服务、无并发调度；除本地 MySQL 外不访问网络。
- 文案目前不是 LLM 生成，数字与结论完全来自中台，没有「编」的成分。
