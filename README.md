# 数映 · ride-poster-agent

用数据中台 ADS 层的指标生成宣传海报。战报和品牌海报共用一条链路
（取数 → 算指标 → 环比 → 文案 → 排版 → 出图 → 留痕），只在「模板 + 文案策略」上分叉。

```bash
.venv/bin/python -m poster_agent.cli gen --mode battle --city all --days 7
.venv/bin/python -m poster_agent.cli gen --mode brand  --city 福州市 --days 7
```

## 两种产出

| 模式 | 产物 | 典型场景 | 数字怎么用 |
|---|---|---|---|
| `battle` | 深色战报卡：主指标 + 环比、三张指标卡、质量条、每日柱状图、TOP3 城市 | 周报 / 月报、里程碑、活动复盘 | 数字前置，精确值可回溯 |
| `brand` | 浅色暖调海报：一句 slogan + 一个高光数字 + 三个数据胶囊 | 开城、节日、大促、司机节 | 数字做点缀，弱化口径 |

海报固定 1080×1440，同时输出 SVG（矢量、可改字）和 PNG（直接用）。

## 快速开始

前置：Python ≥ 3.9、可访问数据中台 MySQL、本机有 Chrome（只为导出 PNG）。

```bash
cd ride-poster-agent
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
| `--mode` | `battle` | `battle` 战报 / `brand` 品牌 |
| `--city` | `all` | 城市全名（如 `福州市`，要和 ADS 表里的 `city_name` 一致）；`all` 为全平台 |
| `--date` | 最新分区 | 窗口结束日 `YYYY-MM-DD` |
| `--days` | `7` | 窗口天数；比较期是紧邻其前、等长的窗口 |
| `--out` | `out` | 输出目录 |
| `--no-png` | 关 | 只出 SVG，不调 Chrome |

示例：

```bash
# 全平台近 7 日战报（默认取最新分区）
.venv/bin/python -m poster_agent.cli gen --mode battle --city all --days 7

# 单城市品牌海报
.venv/bin/python -m poster_agent.cli gen --mode brand --city 福州市 --days 7

# 全平台近 30 日品牌海报，并指定结束日
.venv/bin/python -m poster_agent.cli gen --mode brand --city all --days 30 --date 2026-10-08

# 只出矢量图
.venv/bin/python -m poster_agent.cli gen --mode battle --no-png
```

## 产出与留痕

每次生成在 `out/` 下落三个同名文件：

```
out/battle-all-2026-10-08.svg    矢量海报，可直接改字改色
out/battle-all-2026-10-08.png    1080×1440 位图
out/battle-all-2026-10-08.json   本次运行的 manifest
```

manifest 记录窗口、比较期、数据源和每个指标的 `value / prev / delta`，海报上的
每个数字都能逐项回溯：

```json
{
  "mode": "battle",
  "city": "all",
  "window":   { "start": "2026-10-02", "end": "2026-10-08", "days": 7, "covered_days": 7 },
  "previous": { "start": "2026-09-25", "end": "2026-10-01" },
  "source": {
    "database": "ride_platform",
    "tables": ["ads_city_day", "ads_order_funnel_day", "ads_marketing_city_day",
               "ads_card_revenue_city_day", "ads_bill_city_day"],
    "metrics_registry_version": "2.0.0"
  },
  "metrics": {
    "completed_orders": { "value": 305063.0, "prev": 312980.0, "delta": -0.0253 }
  }
}
```

## 数据从哪来

只读数据中台 ADS 层，不写任何表：

| 指标族 | ADS 表 |
|---|---|
| 完单量、GMV、客单价、司机、券核销 | `ads_city_day` |
| 发单 / 应答 / 成交 / 取消 / 完单率 | `ads_order_funnel_day` |
| 营销奖励、补贴率 | `ads_marketing_city_day` |
| 卖卡收入、净利率 | `ads_card_revenue_city_day` |
| 账单口径收入 | `ads_bill_city_day` |

口径不另写一份：指标名与单位优先从 `../ride-data-platform/conf/metrics.json` 读取，
`poster_agent/facts.py` 只定义「怎么取数、怎么算」。比值类指标（取消率、完单率等）
的环比用百分点（pp），其余用百分比；涨跌颜色由 `higher_is_better` 决定，
所以「取消率下降」显示为绿色而不是红色。

## 目录

```
poster_agent/
  cli.py            命令行、PNG 导出、manifest
  db.py             MySQL 只读连接（复用中台 .env）
  facts.py          窗口计算、指标定义、环比
  copy.py           确定性文案模板
  svgkit.py         转义、文本宽度估算、数字格式化
  templates/
    battle.py       战报模板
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
2. 在 `templates/__init__.py` 的 `RENDERERS` 注册；
3. `--mode xxx` 立即可用。

尺寸常量目前各模板各写一份（都是 1080×1440），新增模板请保持一致。

**换文案**

`copy.py` 是确定性模板：同一城市 + 同一日期永远得到同一句，方便审稿和复现。
要接 LLM，替换 `brand_slogan()` 即可，建议保留模板作为兜底和离线默认。

## 行为与边界

- `--date` 不传时取 `ads_city_day` 的最新分区；写这份文档时库内数据截至 2026-10-08。
- 窗口内数据不足（例如起始日之前没有分区）时，`covered_days` 会小于 `days`，
  海报副标题改成「数据实际覆盖 N 天」，CLI 同时打印提示，不会谎报「近 7 日」。
- 城市名不存在或窗口内无数据时直接报错并以退出码 1 结束，不生成空海报。
- PNG 依赖本机 Chrome（macOS 默认路径，其次 `google-chrome` / `chromium`，可用
  `CHROME_BIN` 指定）；找不到时只出 SVG 并提示。
- 只读、单机、无 Web 服务、无并发调度；除本地 MySQL 外不访问网络。
- 文案目前不是 LLM 生成，数字与结论完全来自中台，没有「编」的成分。
