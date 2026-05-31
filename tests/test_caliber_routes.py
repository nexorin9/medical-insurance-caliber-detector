"""
口径规则管理 API 集成测试
"""

import json
import pytest
from datetime import date
from fastapi.testclient import TestClient

from src.api.caliber_routes import router, _rules_storage
from fastapi import FastAPI


@pytest.fixture
def app_client():
    """创建测试用 FastAPI 应用"""
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    # 清空存储
    _rules_storage.clear()
    yield client
    _rules_storage.clear()


@pytest.fixture
def sample_caliber_rules():
    """样例口径规则数据"""
    return {
        "document_id": "DOC-2024-001",
        "document_name": "医保基金结算口径规范",
        "publisher": "国家医疗保障局",
        "publish_date": "2024-01-01",
        "rules": [
            {
                "rule_id": "RULE-FIELD-001",
                "rule_level": "field",
                "rule_name": "费用类型字段规则",
                "description": "定义费用类型字段的取值范围",
                "version": "2024.01",
                "effective_date": "2024-01-01",
                "field_schemas": [
                    {
                        "field_name": "fee_type",
                        "field_type": "string",
                        "domain": ["诊察费", "检查费", "手术费", "药品费", "材料费"],
                        "description": "费用类型",
                    },
                    {
                        "field_name": "amount",
                        "field_type": "decimal",
                        "domain_min": 0.0,
                        "domain_max": 1000000.0,
                        "unit": "元",
                        "description": "费用金额",
                    },
                ],
            },
            {
                "rule_id": "RULE-AGG-001",
                "rule_level": "aggregation",
                "rule_name": "月度结算汇总规则",
                "description": "月度结算金额汇总口径",
                "version": "2024.01",
                "effective_date": "2024-01-01",
                "aggregation_rules": {
                    "sum_field": "amount",
                    "group_by": ["dept_code", "fee_type"],
                    "description": "按科室和费用类型汇总",
                },
            },
        ],
    }


class TestUploadCaliberRules:
    """测试上传口径规则"""

    def test_upload_json_rules_success(self, app_client, sample_caliber_rules):
        """成功上传 JSON 格式规则"""
        response = app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.json", json.dumps(sample_caliber_rules), "application/json")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["version"] == "2024.01"
        assert data["rule_count"] == 2

    def test_upload_yaml_rules_success(self, app_client, sample_caliber_rules):
        """成功上传 YAML 格式规则"""
        import yaml

        yaml_content = yaml.dump(sample_caliber_rules)
        response = app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.yaml", yaml_content, "application/x-yaml")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["version"] == "2024.01"

    def test_upload_invalid_format(self, app_client):
        """上传不支持的格式"""
        response = app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.txt", "some content", "text/plain")},
        )
        assert response.status_code == 400
        assert "JSON 或 YAML" in response.json()["detail"]

    def test_upload_invalid_json(self, app_client):
        """上传无效 JSON"""
        response = app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.json", "not valid json", "application/json")},
        )
        assert response.status_code == 400

    def test_upload_duplicate_version(self, app_client, sample_caliber_rules):
        """上传重复版本规则"""
        # 第一次上传
        response1 = app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.json", json.dumps(sample_caliber_rules), "application/json")},
        )
        assert response1.status_code == 200

        # 第二次上传同一版本
        response2 = app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.json", json.dumps(sample_caliber_rules), "application/json")},
        )
        assert response2.status_code == 409
        assert "已存在" in response2.json()["detail"]


class TestListCaliberRules:
    """测试获取规则列表"""

    def test_list_rules_empty(self, app_client):
        """空存储时返回空列表"""
        response = app_client.get("/api/v1/caliber/rules")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["rules"] == []

    def test_list_rules_with_data(self, app_client, sample_caliber_rules):
        """获取规则列表"""
        # 先上传
        app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.json", json.dumps(sample_caliber_rules), "application/json")},
        )

        response = app_client.get("/api/v1/caliber/rules")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2  # 2 rules in document

    def test_list_rules_filter_by_version(self, app_client, sample_caliber_rules):
        """按版本过滤规则"""
        # 先上传
        app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.json", json.dumps(sample_caliber_rules), "application/json")},
        )

        response = app_client.get("/api/v1/caliber/rules?version=2024.01")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert all(r["version"] == "2024.01" for r in data["rules"])

    def test_list_rules_pagination(self, app_client, sample_caliber_rules):
        """分页测试"""
        # 先上传
        app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.json", json.dumps(sample_caliber_rules), "application/json")},
        )

        response = app_client.get("/api/v1/caliber/rules?page=1&page_size=1")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["rules"]) == 1


class TestGetCaliberRulesByVersion:
    """测试获取指定版本规则"""

    def test_get_rules_by_version_success(self, app_client, sample_caliber_rules):
        """成功获取指定版本规则"""
        # 先上传
        app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.json", json.dumps(sample_caliber_rules), "application/json")},
        )

        response = app_client.get("/api/v1/caliber/rules/2024.01")
        assert response.status_code == 200
        data = response.json()
        assert data["version"] == "2024.01"
        assert data["document_name"] == "医保基金结算口径规范"
        assert len(data["rules"]) == 2

    def test_get_rules_by_version_not_found(self, app_client):
        """获取不存在的版本"""
        response = app_client.get("/api/v1/caliber/rules/nonexistent")
        assert response.status_code == 404
        assert "不存在" in response.json()["detail"]


class TestDeleteCaliberRules:
    """测试删除规则"""

    def test_delete_rules_success(self, app_client, sample_caliber_rules):
        """成功删除规则"""
        # 先上传
        app_client.post(
            "/api/v1/caliber/rules",
            files={"file": ("rules.json", json.dumps(sample_caliber_rules), "application/json")},
        )

        # 删除
        response = app_client.delete("/api/v1/caliber/rules/2024.01")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["deleted_version"] == "2024.01"

        # 确认已删除
        response2 = app_client.get("/api/v1/caliber/rules/2024.01")
        assert response2.status_code == 404

    def test_delete_rules_not_found(self, app_client):
        """删除不存在的规则"""
        response = app_client.delete("/api/v1/caliber/rules/nonexistent")
        assert response.status_code == 404
        assert "不存在" in response.json()["detail"]
