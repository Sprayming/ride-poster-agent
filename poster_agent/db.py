"""数据中台只读访问。

默认复用兄弟仓库 ride-data-platform 的 MySQL 配置（读它的 .env），
本仓库自己的 .env 优先级更高。只做 SELECT，不写任何表。
"""

from __future__ import annotations

import os
from pathlib import Path

import pymysql
from pymysql.cursors import DictCursor

ROOT = Path(__file__).resolve().parent.parent
PLATFORM_DIR = Path(
    os.environ.get("RIDE_PLATFORM_DIR", str(ROOT.parent / "ride-data-platform"))
).expanduser()


def _load_env(path: Path) -> None:
    """读取 KEY=VALUE 形式的 .env，不覆盖已存在的环境变量。"""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_env() -> None:
    """优先级：已存在的环境变量 > 本仓库 .env > 数据中台 .env。"""
    _load_env(ROOT / ".env")
    _load_env(PLATFORM_DIR / ".env")


def connect() -> pymysql.connections.Connection:
    load_env()
    return pymysql.connect(
        host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        user=os.environ.get("MYSQL_USER", "root"),
        password=os.environ.get("MYSQL_PASSWORD", ""),
        database=os.environ.get("MYSQL_DATABASE", "ride_platform"),
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
    )


def query(conn, sql: str, params=()) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())
