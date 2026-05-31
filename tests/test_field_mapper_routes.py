"""
字段映射管理 API 测试
"""

import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI

from src.field_mapper.routes import router
from src.field_mapper.models import MappingTableConfig, FieldMappingConfig, DataType
from src.field_mapper.loader import FieldMappingYAMLLoader


def create_test_app():
    """创建测试 FastAPI 应用"""
    application = FastAPI()
    application.include_router(router)
    return application


def get_client():
    """创建测试客户端"""
    return TestClient(create_test_app())


def get_sample_mapping_table():
    """创建样例映射表"""
    return MappingTableConfig(
        table_id="TEST_TABLE",
        table_name="测试映射表",
        version="1.0",
        effective_date=__import__("datetime").date(2024, 1, 1),
        field_mappings=[
            FieldMappingConfig(
                his_field_name="field_a",
                caliber_field_name="caliber_a",
                his_data_type=DataType.STRING,
                caliber_data_type=DataType.STRING,
            ),
            FieldMappingConfig(
                his_field_name="field_b",
                caliber_field_name="caliber_b",
                his_data_type=DataType.DECIMAL,
                caliber_data_type=DataType.DECIMAL,
                default_value=0,
            ),
        ],
    )


class TestListMappings:
    """测试 GET /api/v1/mappings"""

    def test_list_mappings_empty(self):
        """测试空列表"""
        client = get_client()
        response = client.get("/api/v1/mappings")
        assert response.status_code == 200
        data = response.json()
        assert "mappings" in data
        assert "total" in data

    def test_list_mappings_with_data(self):
        """测试有数据时返回正确格式"""
        from src.field_mapper.routes import _mapping_loader
        _mapping_loader.load_mapping_table(get_sample_mapping_table())

        client = get_client()
        response = client.get("/api/v1/mappings")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1
        assert len(data["mappings"]) >= 1


class TestGetMappingByVersion:
    """测试 GET /api/v1/mappings/{version}"""

    def test_get_mapping_invalid_format(self):
        """测试无效版本格式"""
        client = get_client()
        response = client.get("/api/v1/mappings/invalid_format")
        assert response.status_code == 400
        assert "格式" in response.json()["detail"]

    def test_get_mapping_not_found(self):
        """测试映射表不存在"""
        client = get_client()
        response = client.get("/api/v1/mappings/NONEXISTENT:1.0")
        assert response.status_code == 404

    def test_get_mapping_success(self):
        """测试成功获取映射表"""
        from src.field_mapper.routes import _mapping_loader
        _mapping_loader.load_mapping_table(get_sample_mapping_table())

        client = get_client()
        response = client.get("/api/v1/mappings/TEST_TABLE:1.0")
        assert response.status_code == 200
        data = response.json()
        assert data["table_id"] == "TEST_TABLE"
        assert data["version"] == "1.0"
        assert "mappings" in data
        assert len(data["mappings"]) == 2


class TestImportMapping:
    """测试 POST /api/v1/mappings"""

    def test_import_invalid_file_type(self):
        """测试无效文件类型"""
        client = get_client()
        response = client.post(
            "/api/v1/mappings",
            files={"file": ("test.txt", b"content", "text/plain")},
        )
        assert response.status_code == 400
        assert "yaml" in response.json()["detail"].lower()

    def test_import_invalid_yaml(self):
        """测试无效 YAML 内容"""
        client = get_client()
        response = client.post(
            "/api/v1/mappings",
            files={"file": ("test.yaml", b"invalid: yaml: content: [", "text/plain")},
        )
        assert response.status_code in [400, 500]

    def test_import_success(self):
        """测试成功导入"""
        yaml_content = """
table_id: "IMPORT_TEST"
table_name: "导入测试"
version: "1.0"
effective_date: 2024-01-01
field_mappings:
  - his_field_name: "import_field"
    caliber_field_name: "imported_caliber"
    his_data_type: "string"
    caliber_data_type: "string"
"""
        client = get_client()
        response = client.post(
            "/api/v1/mappings",
            files={"file": ("mapping.yaml", yaml_content.encode("utf-8"), "text/yaml")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "imported_tables" in data


class TestActivateMapping:
    """测试 PUT /api/v1/mappings/{version}/activate"""

    def test_activate_invalid_format(self):
        """测试无效版本格式"""
        client = get_client()
        response = client.put("/api/v1/mappings/invalid_format/activate")
        assert response.status_code == 400

    def test_activate_not_found(self):
        """测试映射表不存在"""
        client = get_client()
        response = client.put("/api/v1/mappings/NONEXISTENT:1.0/activate")
        assert response.status_code == 404

    def test_activate_success(self):
        """测试成功激活"""
        from src.field_mapper.routes import _mapping_loader
        _mapping_loader.load_mapping_table(get_sample_mapping_table())

        client = get_client()
        response = client.put("/api/v1/mappings/TEST_TABLE:1.0/activate")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["table_id"] == "TEST_TABLE"
        assert data["version"] == "1.0"
