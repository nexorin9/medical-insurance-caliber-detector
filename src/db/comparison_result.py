"""比对结果存储模块 - M3 比对执行引擎的比对结果存储

将偏差检测结果写入 SQLite 审计日志，支持历史查询与飞检举证。
"""

import json
import sqlite3
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class ComparisonResult:
    """比对结果数据类"""
    batch_id: str
    timestamp: str
    operator: str
    his_version: str
    caliber_version: str
    deviation_count: int
    deviation_detail: str  # JSON serialized list of deviations


class ComparisonResultStore:
    """比对结果存储器 - 将偏差检测结果写入 SQLite 审计日志"""

    def __init__(self, db_path: str = "data/comparison_results.db"):
        """初始化存储器

        Args:
            db_path: SQLite 数据库路径
        """
        self.db_path = db_path
        self._ensure_db_dir()
        self._init_db()

    def _ensure_db_dir(self):
        """确保数据库目录存在"""
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)

    def _init_db(self):
        """初始化数据库表结构"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS comparison_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                operator TEXT NOT NULL,
                his_version TEXT NOT NULL,
                caliber_version TEXT NOT NULL,
                deviation_count INTEGER NOT NULL DEFAULT 0,
                deviation_detail TEXT NOT NULL DEFAULT '[]',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 创建索引优化查询性能
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_batch_id ON comparison_results(batch_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON comparison_results(timestamp)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_operator ON comparison_results(operator)")

        conn.commit()
        conn.close()

    def store_comparison_result(
        self,
        batch_id: str,
        operator: str,
        his_version: str,
        caliber_version: str,
        deviation_count: int,
        deviation_detail: list,
    ) -> int:
        """存储比对结果

        Args:
            batch_id: 批次ID
            operator: 操作员
            his_version: HIS系统版本
            caliber_version: 口径规则版本
            deviation_count: 偏差数量
            deviation_detail: 偏差明细列表

        Returns:
            插入记录的ID
        """
        timestamp = datetime.now().isoformat()
        deviation_detail_json = json.dumps(deviation_detail, ensure_ascii=False)

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO comparison_results
            (batch_id, timestamp, operator, his_version, caliber_version, deviation_count, deviation_detail)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (batch_id, timestamp, operator, his_version, caliber_version, deviation_count, deviation_detail_json))

        record_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return record_id

    def query_comparison_history(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        operator: Optional[str] = None,
        batch_id: Optional[str] = None,
        limit: int = 100,
    ) -> list:
        """查询比对历史

        Args:
            start_time: 开始时间（ISO格式）
            end_time: 结束时间（ISO格式）
            operator: 操作员
            batch_id: 批次ID
            limit: 返回记录数限制

        Returns:
            比对结果列表
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        query = "SELECT * FROM comparison_results WHERE 1=1"
        params = []

        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)

        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)

        if operator:
            query += " AND operator = ?"
            params.append(operator)

        if batch_id:
            query += " AND batch_id = ?"
            params.append(batch_id)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        results = []
        for row in rows:
            results.append({
                "id": row[0],
                "batch_id": row[1],
                "timestamp": row[2],
                "operator": row[3],
                "his_version": row[4],
                "caliber_version": row[5],
                "deviation_count": row[6],
                "deviation_detail": json.loads(row[7]),
                "created_at": row[8],
            })

        return results

    def export_comparison_result_as_jsonl(self, output_path: str, batch_id: Optional[str] = None) -> int:
        """导出比对结果为 JSONL 格式

        Args:
            output_path: 输出文件路径
            batch_id: 可选，按批次ID筛选

        Returns:
            导出的记录数
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        if batch_id:
            cursor.execute(
                "SELECT * FROM comparison_results WHERE batch_id = ? ORDER BY timestamp DESC",
                (batch_id,)
            )
        else:
            cursor.execute("SELECT * FROM comparison_results ORDER BY timestamp DESC")

        rows = cursor.fetchall()
        conn.close()

        count = 0
        with open(output_path, "w", encoding="utf-8") as f:
            for row in rows:
                record = {
                    "id": row[0],
                    "batch_id": row[1],
                    "timestamp": row[2],
                    "operator": row[3],
                    "his_version": row[4],
                    "caliber_version": row[5],
                    "deviation_count": row[6],
                    "deviation_detail": json.loads(row[7]),
                    "created_at": row[8],
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                count += 1

        return count

    def get_result_by_batch_id(self, batch_id: str) -> Optional[dict]:
        """根据批次ID获取比对结果

        Args:
            batch_id: 批次ID

        Returns:
            比对结果字典或None
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM comparison_results WHERE batch_id = ? ORDER BY timestamp DESC LIMIT 1",
            (batch_id,)
        )
        row = cursor.fetchone()
        conn.close()

        if row is None:
            return None

        return {
            "id": row[0],
            "batch_id": row[1],
            "timestamp": row[2],
            "operator": row[3],
            "his_version": row[4],
            "caliber_version": row[5],
            "deviation_count": row[6],
            "deviation_detail": json.loads(row[7]),
            "created_at": row[8],
        }