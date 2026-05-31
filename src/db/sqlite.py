"""数据库层 - SQLite 审计日志模块

记录所有比对操作（timestamp/operator/caliber_version/HIS_version/deviation_count），
支持事后溯源与飞检举证。
"""

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any


# 审计日志数据类
@dataclass
class AuditLog:
    """审计日志数据类"""
    id: Optional[int] = None
    batch_id: str = ""
    timestamp: str = ""
    operator: str = ""
    caliber_version: str = ""
    his_version: str = ""
    deviation_count: int = 0


class SQLiteAuditLogger:
    """SQLite 审计日志记录器"""

    def __init__(self, db_path: str = "data/audit.db"):
        """初始化审计日志记录器

        Args:
            db_path: SQLite 数据库路径
        """
        self.db_path = db_path
        self._ensure_db_dir()

    def _ensure_db_dir(self):
        """确保数据库目录存在"""
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def _get_connection(self):
        """获取数据库连接的上下文管理器"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def init_db(self) -> None:
        """初始化 SQLite 表结构

        创建 comparison_audit 表及索引优化。
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 创建审计日志表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS comparison_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    operator TEXT NOT NULL,
                    caliber_version TEXT NOT NULL,
                    his_version TEXT NOT NULL,
                    deviation_count INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # 创建索引优化查询性能
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON comparison_audit(timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_operator ON comparison_audit(operator)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_batch_id ON comparison_audit(batch_id)")

            conn.commit()

    def create_audit_log(
        self,
        batch_id: str,
        operator: str,
        caliber_version: str,
        his_version: str,
        deviation_count: int,
        timestamp: Optional[str] = None,
    ) -> int:
        """记录比对审计日志

        Args:
            batch_id: 批次ID
            operator: 操作员
            caliber_version: 口径规则版本
            his_version: HIS系统版本
            deviation_count: 偏差数量
            timestamp: 可选时间戳（默认当前时间）

        Returns:
            插入记录的ID
        """
        if timestamp is None:
            timestamp = datetime.now().isoformat()

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO comparison_audit
                (batch_id, timestamp, operator, caliber_version, his_version, deviation_count)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (batch_id, timestamp, operator, caliber_version, his_version, deviation_count))

            record_id = cursor.lastrowid
            conn.commit()
            return record_id

    def query_audit_log(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        operator: Optional[str] = None,
        batch_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        """查询审计日志

        Args:
            start_time: 开始时间（ISO格式）
            end_time: 结束时间（ISO格式）
            operator: 操作员
            batch_id: 批次ID
            page: 页码（从1开始）
            page_size: 每页记录数

        Returns:
            包含 records 和 total 的字典
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 构建查询条件
            conditions = []
            params = []

            if start_time:
                conditions.append("timestamp >= ?")
                params.append(start_time)

            if end_time:
                conditions.append("timestamp <= ?")
                params.append(end_time)

            if operator:
                conditions.append("operator = ?")
                params.append(operator)

            if batch_id:
                conditions.append("batch_id = ?")
                params.append(batch_id)

            where_clause = " AND ".join(conditions) if conditions else "1=1"

            # 查询总数
            count_query = f"SELECT COUNT(*) as total FROM comparison_audit WHERE {where_clause}"
            cursor.execute(count_query, params)
            total = cursor.fetchone()["total"]

            # 查询分页数据
            offset = (page - 1) * page_size
            data_query = f"""
                SELECT * FROM comparison_audit
                WHERE {where_clause}
                ORDER BY timestamp DESC
                LIMIT ? OFFSET ?
            """
            cursor.execute(data_query, params + [page_size, offset])
            rows = cursor.fetchall()

            records = []
            for row in rows:
                records.append({
                    "id": row["id"],
                    "batch_id": row["batch_id"],
                    "timestamp": row["timestamp"],
                    "operator": row["operator"],
                    "caliber_version": row["caliber_version"],
                    "his_version": row["his_version"],
                    "deviation_count": row["deviation_count"],
                    "created_at": row["created_at"],
                })

            return {
                "records": records,
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": (total + page_size - 1) // page_size if total > 0 else 0,
            }

    def get_audit_log_by_id(self, log_id: int) -> Optional[Dict[str, Any]]:
        """根据ID获取审计日志

        Args:
            log_id: 审计日志ID

        Returns:
            审计日志字典或None
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM comparison_audit WHERE id = ?", (log_id,))
            row = cursor.fetchone()

            if row is None:
                return None

            return {
                "id": row["id"],
                "batch_id": row["batch_id"],
                "timestamp": row["timestamp"],
                "operator": row["operator"],
                "caliber_version": row["caliber_version"],
                "his_version": row["his_version"],
                "deviation_count": row["deviation_count"],
                "created_at": row["created_at"],
            }

    def delete_audit_log(self, log_id: int) -> bool:
        """删除审计日志

        Args:
            log_id: 审计日志ID

        Returns:
            是否删除成功
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM comparison_audit WHERE id = ?", (log_id,))
            deleted = cursor.rowcount > 0
            conn.commit()
            return deleted