# 医保口径偏差检测器

## 项目简介

医保口径偏差检测器（Medical Insurance Caliber Detector）用于对比 HIS 医保结算数据与官方口径文档，自动标注偏差，生成对账说明与申诉材料草稿，实现「数据口径自主解释」。

## 目标用户

- **医保办**：月度对账、申诉材料准备
- **信息科**：配置字段映射、维护口径规则
- **医务部**：飞检举证材料准备

## 核心功能

### M1: 口径规则解析器
- 支持 JSON/YAML 格式的官方口径规则文件解析
- 五级分类体系（字段级/记录级/聚合级/跨表级/版本级）
- 规则版本管理与冲突检测

### M2: 字段映射引擎
- HIS 私有字段到标准口径字段的映射配置
- 数据类型转换与默认值填充
- 映射表版本管理 REST API

### M3: 比对执行引擎
- 偏差检测（定义域超限、计算公式差异、缺失值）
- 偏差类型分类与严重程度评分
- 批量比对与聚合分析
- 降级策略与边界处理

### M4: 报告生成器
- JSON 差异清单（结构化输出）
- HTML 对账说明（Jinja2 模板）
- 申诉材料草稿（Markdown 格式）
- 定时报告任务

### M5: REST API
- 口径规则管理 API
- 字段映射管理 API
- 批量比对 API
- 报告下载 API

### M6: CLI
- `typer compare` 批量比对命令
- `typer export` 历史导出命令
- `typer mapping` 映射表管理命令

## 技术栈

- Python 3.11+
- FastAPI（Web 框架）
- Typer（CLI 框架）
- SQLite（审计日志）
- Pydantic（数据验证）
- Jinja2（模板引擎）
- Docker（容器化部署）

## 目录结构

```
medical-insurance-caliber-detector/
├── buymeacoffee.png       # 打赏图片
├── .gitignore
├── README.md
├── requirements.txt
├── config.yaml
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── data/                  # 数据目录
│   ├── sample_his_settlement.json
│   ├── sample_caliber_rules.json
│   └── sample_field_mapping.yaml
├── templates/             # 模板目录
│   └── deviation_report.html.j2
└── src/                   # 源代码
    ├── caliber_parser/    # M1: 口径规则解析器
    ├── field_mapper/      # M2: 字段映射引擎
    ├── comparison_engine/ # M3: 比对执行引擎
    ├── report_generator/  # M4: 报告生成器
    ├── api/               # M5: REST API
    ├── cli/               # M6: CLI
    └── db/                # 数据库层
```

## 安装

### Docker 部署（推荐）

```bash
# 拉取镜像并启动
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f
```

### pip 安装

```bash
# 克隆项目
git clone <repository-url>
cd medical-insurance-caliber-detector

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

## 配置

### 环境变量

复制 `.env.example` 为 `.env` 并根据实际情况修改：

```bash
cp .env.example .env
```

主要配置项说明：

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `CALIBER_RULES_PATH` | 口径规则文件路径 | `data/sample_caliber_rules.json` |
| `FIELD_MAPPING_PATH` | 字段映射配置文件路径 | `data/sample_field_mapping.yaml` |
| `SQLITE_PATH` | SQLite 数据库路径 | `data/caliber_detector.db` |
| `API_PORT` | API 服务端口 | `8000` |

### config.yaml 配置

```yaml
# 口径规则配置
caliber_rules:
  path: "data/sample_caliber_rules.json"
  default_version: "v1.0"

# 字段映射配置
field_mapping:
  path: "data/sample_field_mapping.yaml"
  default_version: "v1"

# 数据库配置
database:
  sqlite_path: "data/caliber_detector.db"

# API 配置
api:
  host: "0.0.0.0"
  port: 8000
  reload: false
```

## 数据摄入

### 口径规则格式

口径规则采用 JSON 格式，支持五级分类体系：

```json
{
  "version": "v1.0",
  "effective_date": "2024-01-01",
  "fields": [
    {
      "field_name": "total_amount",
      "field_type": "number",
      "domain": {"min": 0, "max": 1000000},
      "formula": "SUM(item_amount)",
      "default_value": 0,
      "metadata": {"unit": "元", "description": "总费用"}
    }
  ]
}
```

### HIS 数据格式

HIS 结算数据采用 JSON 格式：

```json
{
  "his_version": "v2.1",
  "settlement_date": "2024-01-15",
  "records": [
    {
      "record_id": "SETTLE001",
      "patient_id": "P12345",
      "total_amount": 15236.50,
      "item_amount": 14500.00,
      "adjust_amount": 736.50,
      "settlement_type": "医保",
      "department": "内科"
    }
  ]
}
```

### 字段映射配置

字段映射采用 YAML 格式：

```yaml
version: "v1"
his_fields:
  - his_field: "total_amount"
    standard_field: "total_amount"
    data_type: "number"
    default_value: 0
  - his_field: "item_amount"
    standard_field: "item_amount"
    data_type: "number"
    default_value: 0
```

### 样例数据

项目自带脱敏样例数据，位于 `data/` 目录：

- `sample_his_settlement.json` - 10 条模拟 HIS 结算数据
- `sample_caliber_rules.json` - 3 个字段的规则定义
- `sample_field_mapping.yaml` - 字段映射配置

## API 文档

启动服务后，访问交互式 API 文档：http://localhost:8000/docs

### 健康检查

```bash
# 健康检查
curl -sS http://localhost:8000/health

# 服务就绪检查
curl -sS http://localhost:8000/ready
```

### 口径规则管理

```bash
# 上传口径规则
curl -sS -X POST http://localhost:8000/api/v1/caliber/rules \
  -H "Content-Type: application/json" \
  -d @data/sample_caliber_rules.json

# 获取规则列表
curl -sS http://localhost:8000/api/v1/caliber/rules

# 获取指定版本规则
curl -sS http://localhost:8000/api/v1/caliber/rules/v1.0
```

### 字段映射管理

```bash
# 获取映射表列表
curl -sS http://localhost:8000/api/v1/mappings

# 获取指定版本映射表
curl -sS http://localhost:8000/api/v1/mappings/v1

# 导入新映射表
curl -sS -X POST http://localhost:8000/api/v1/mappings \
  -H "Content-Type: application/yaml" \
  --data-binary @data/sample_field_mapping.yaml
```

### 批量比对

```bash
# 单笔比对
curl -sS -X POST http://localhost:8000/api/v1/compare \
  -H "Content-Type: application/json" \
  -d '{
    "his_data": {"total_amount": 15236.50},
    "caliber_version": "v1.0"
  }'

# 批量比对（限制最大1000条）
curl -sS -X POST http://localhost:8000/api/v1/batch \
  -H "Content-Type: application/json" \
  -d @data/sample_his_settlement.json

# 查询比对结果
curl -sS http://localhost:8000/api/v1/comparison/{batch_id}

# 获取偏差明细
curl -sS http://localhost:8000/api/v1/comparison/{batch_id}/deviations

# 获取聚合摘要
curl -sS http://localhost:8000/api/v1/comparison/{batch_id}/summary
```

### 报告下载

```bash
# 获取报告列表
curl -sS http://localhost:8000/api/v1/report/{batch_id}

# 下载 JSON 报告
curl -sS http://localhost:8000/api/v1/report/{batch_id}/json -o report.json

# 下载 HTML 对账说明
curl -sS http://localhost:8000/api/v1/report/{batch_id}/html -o report.html

# 下载申诉材料草稿
curl -sS http://localhost:8000/api/v1/report/{batch_id}/appeal -o appeal.md
```

## CLI 使用

### 安装 CLI

CLI 在安装依赖后直接可用：

```bash
typer --help
```

### 批量比对命令

```bash
typer compare data/sample_his_settlement.json data/sample_caliber_rules.json --output report.html
```

参数说明：
- 第一个参数：HIS 结算数据文件路径
- 第二个参数：口径规则文件路径
- `--output`：输出报告路径
- `--format`：输出格式（json/html），默认根据文件扩展名自动判断

### 历史导出命令

```bash
# 按批次号导出
typer export --batch-id <BATCH_ID> --format jsonl --output export.jsonl

# 按时间范围导出
typer export --start-date 2024-01-01 --end-date 2024-12-31 --format html --output export.html

# 按操作员导出
typer export --operator <OPERATOR_NAME> --format json --output export.json
```

### 映射表管理命令

```bash
# 列出所有映射表版本
typer mapping list

# 导入新映射表
typer mapping import data/sample_field_mapping.yaml

# 激活指定版本映射表
typer mapping activate v2
```

## 验收测试

### 1. 服务启动验证

```bash
# 使用 Docker 启动
docker-compose up -d
docker-compose ps

# 或直接启动
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

### 2. 健康检查

```bash
curl -sS -D - http://localhost:8000/health
# 预期：HTTP/1.1 200 OK，body 包含 {"status": "ok", "timestamp": "..."}
```

### 3. 样例数据比对

```bash
# 使用 CLI 进行比对
typer compare data/sample_his_settlement.json data/sample_caliber_rules.json --output data/test_report.html

# 验证报告生成
ls -la data/test_report.html
```

### 4. API 端到端验证

```bash
# 1. 健康检查
curl -sS http://localhost:8000/health

# 2. 上传口径规则
curl -sS -X POST http://localhost:8000/api/v1/caliber/rules \
  -H "Content-Type: application/json" \
  -d @data/sample_caliber_rules.json

# 3. 单笔比对
curl -sS -X POST http://localhost:8000/api/v1/compare \
  -H "Content-Type: application/json" \
  -d '{"his_data": {"total_amount": 15236.50}, "caliber_version": "v1.0"}'

# 4. 下载 HTML 报告（从比对响应中获取 batch_id）
curl -sS http://localhost:8000/api/v1/report/{batch_id}/html -o verify_report.html
```

### 5. 运行单元测试

```bash
# 运行所有测试
pytest -v

# 运行特定测试文件
pytest tests/test_api_integration.py -v

# 生成覆盖率报告
pytest --cov=src --cov-report=html
```

## 常见问题

### Q1: 服务启动失败，端口被占用

```bash
# 检查端口占用
netstat -ano | findstr :8000  # Windows
# 或 lsof -i :8000  # Linux/Mac

# 更改端口
# 修改 .env 中的 API_PORT 或 docker-compose.yml 中的端口映射
```

### Q2: 比对结果为空

可能原因：
1. 口径规则未上传 - 先调用 `POST /api/v1/caliber/rules` 上传规则
2. 字段映射未配置 - 检查 `data/sample_field_mapping.yaml` 是否存在
3. HIS 数据字段与映射表不匹配 - 检查字段名称是否一致

### Q3: 报告生成失败

可能原因：
1. 模板文件缺失 - 检查 `templates/deviation_report.html.j2` 是否存在
2. Jinja2 模板语法错误 - 检查模板文件内容

### Q4: Docker 容器内无法访问数据

确保数据卷挂载正确：

```yaml
# docker-compose.yml
volumes:
  - ./data:/app/data
```

### Q5: 如何自定义偏差检测规则？

在 `data/sample_caliber_rules.json` 中添加或修改字段规则定义：

```json
{
  "field_name": "custom_field",
  "domain": {"min": 0, "max": 100},
  "formula": "custom_formula",
  "default_value": 0
}
```

### Q6: API 访问返回 401 未授权

当前为鉴权 stub 实现，如需启用鉴权：

1. 修改 `src/api/middleware.py` 中的鉴权逻辑
2. 在请求头中添加 `X-API-Key: your-api-key`
3. 或添加 `Authorization: Bearer <jwt-token>`

## 开发

```bash
# 安装依赖
pip install -r requirements.txt

# 运行测试
pytest

# 启动开发服务器
uvicorn src.main:app --reload
```

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |