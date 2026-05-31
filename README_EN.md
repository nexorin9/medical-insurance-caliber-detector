# Medical Insurance Caliber Detector

## Project Overview

The Medical Insurance Caliber Detector compares HIS (Hospital Information System) medical insurance settlement data against official caliber documents, automatically annotates deviations, generates reconciliation explanations and appeal material drafts,实现「数据口径自主解释」.

## Target Users

- **Medical Insurance Office**: Monthly reconciliation, appeal material preparation
- **Information Technology Department**: Field mapping configuration, caliber rule maintenance
- **Medical Affairs Department**: Flight inspection evidence material preparation

## Core Features

### M1: Caliber Rule Parser
- Supports JSON/YAML format official caliber rule file parsing
- Five-level classification system (field-level/record-level/aggregate-level/cross-table-level/version-level)
- Rule version management and conflict detection

### M2: Field Mapping Engine
- HIS proprietary field to standard caliber field mapping configuration
- Data type conversion and default value filling
- Mapping table version management REST API

### M3: Comparison Execution Engine
- Deviation detection (domain overflow, calculation formula differences, missing values)
- Deviation type classification and severity scoring
- Batch comparison and aggregate analysis
- Degradation strategy and boundary handling

### M4: Report Generator
- JSON deviation list (structured output)
- HTML reconciliation explanation (Jinja2 templates)
- Appeal material drafts (Markdown format)
- Scheduled report tasks

### M5: REST API
- Caliber rule management API
- Field mapping management API
- Batch comparison API
- Report download API

### M6: CLI
- `typer compare` batch comparison command
- `typer export` history export command
- `typer mapping` mapping table management command

## Tech Stack

- Python 3.11+
- FastAPI (Web framework)
- Typer (CLI framework)
- SQLite (audit logs)
- Pydantic (data validation)
- Jinja2 (template engine)
- Docker (containerized deployment)

## Directory Structure

```
medical-insurance-caliber-detector/
├── buymeacoffee.png       # Donation image
├── .gitignore
├── README.md
├── requirements.txt
├── config.yaml
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── data/                  # Data directory
│   ├── sample_his_settlement.json
│   ├── sample_caliber_rules.json
│   └── sample_field_mapping.yaml
├── templates/             # Template directory
│   └── deviation_report.html.j2
└── src/                   # Source code
    ├── caliber_parser/    # M1: Caliber Rule Parser
    ├── field_mapper/      # M2: Field Mapping Engine
    ├── comparison_engine/ # M3: Comparison Execution Engine
    ├── report_generator/  # M4: Report Generator
    ├── api/               # M5: REST API
    ├── cli/               # M6: CLI
    └── db/                # Database layer
```

## Installation

### Docker Deployment (Recommended)

```bash
# Pull image and start
docker-compose up -d

# Check service status
docker-compose ps

# View logs
docker-compose logs -f
```

### pip Installation

```bash
# Clone project
git clone <repository-url>
cd medical-insurance-caliber-detector

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

## Configuration

### Environment Variables

Copy `.env.example` to `.env` and modify according to your environment:

```bash
cp .env.example .env
```

Main configuration items:

| Config Item | Description | Default Value |
|-------------|-------------|---------------|
| `CALIBER_RULES_PATH` | Caliber rule file path | `data/sample_caliber_rules.json` |
| `FIELD_MAPPING_PATH` | Field mapping configuration file path | `data/sample_field_mapping.yaml` |
| `SQLITE_PATH` | SQLite database path | `data/caliber_detector.db` |
| `API_PORT` | API service port | `8000` |

### config.yaml Configuration

```yaml
# Caliber rules configuration
caliber_rules:
  path: "data/sample_caliber_rules.json"
  default_version: "v1.0"

# Field mapping configuration
field_mapping:
  path: "data/sample_field_mapping.yaml"
  default_version: "v1"

# Database configuration
database:
  sqlite_path: "data/caliber_detector.db"

# API configuration
api:
  host: "0.0.0.0"
  port: 8000
  reload: false
```

## Data Ingestion

### Caliber Rule Format

Caliber rules use JSON format, supporting a five-level classification system:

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
      "metadata": {"unit": "CNY", "description": "Total amount"}
    }
  ]
}
```

### HIS Data Format

HIS settlement data uses JSON format:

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
      "settlement_type": "Insurance",
      "department": "Internal Medicine"
    }
  ]
}
```

### Field Mapping Configuration

Field mapping uses YAML format:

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

### Sample Data

The project includes desensitized sample data in the `data/` directory:

- `sample_his_settlement.json` - 10 simulated HIS settlement records
- `sample_caliber_rules.json` - Rule definitions for 3 fields
- `sample_field_mapping.yaml` - Field mapping configuration

## API Documentation

After starting the service, access interactive API documentation at: http://localhost:8000/docs

### Health Check

```bash
# Health check
curl -sS http://localhost:8000/health

# Service readiness check
curl -sS http://localhost:8000/ready
```

### Caliber Rule Management

```bash
# Upload caliber rules
curl -sS -X POST http://localhost:8000/api/v1/caliber/rules \
  -H "Content-Type: application/json" \
  -d @data/sample_caliber_rules.json

# Get rule list
curl -sS http://localhost:8000/api/v1/caliber/rules

# Get specific version rules
curl -sS http://localhost:8000/api/v1/caliber/rules/v1.0
```

### Field Mapping Management

```bash
# Get mapping table list
curl -sS http://localhost:8000/api/v1/mappings

# Get specific version mapping table
curl -sS http://localhost:8000/api/v1/mappings/v1

# Import new mapping table
curl -sS -X POST http://localhost:8000/api/v1/mappings \
  -H "Content-Type: application/yaml" \
  --data-binary @data/sample_field_mapping.yaml
```

### Batch Comparison

```bash
# Single record comparison
curl -sS -X POST http://localhost:8000/api/v1/compare \
  -H "Content-Type: application/json" \
  -d '{
    "his_data": {"total_amount": 15236.50},
    "caliber_version": "v1.0"
  }'

# Batch comparison (max 1000 records)
curl -sS -X POST http://localhost:8000/api/v1/batch \
  -H "Content-Type: application/json" \
  -d @data/sample_his_settlement.json

# Query comparison results
curl -sS http://localhost:8000/api/v1/comparison/{batch_id}

# Get deviation details
curl -sS http://localhost:8000/api/v1/comparison/{batch_id}/deviations

# Get aggregate summary
curl -sS http://localhost:8000/api/v1/comparison/{batch_id}/summary
```

### Report Download

```bash
# Get report list
curl -sS http://localhost:8000/api/v1/report/{batch_id}

# Download JSON report
curl -sS http://localhost:8000/api/v1/report/{batch_id}/json -o report.json

# Download HTML reconciliation explanation
curl -sS http://localhost:8000/api/v1/report/{batch_id}/html -o report.html

# Download appeal material draft
curl -sS http://localhost:8000/api/v1/report/{batch_id}/appeal -o appeal.md
```

## CLI Usage

### CLI Installation

CLI is available directly after installing dependencies:

```bash
typer --help
```

### Batch Comparison Command

```bash
typer compare data/sample_his_settlement.json data/sample_caliber_rules.json --output report.html
```

Parameters:
- First argument: HIS settlement data file path
- Second argument: Caliber rule file path
- `--output`: Output report path
- `--format`: Output format (json/html), auto-detected from file extension by default

### History Export Command

```bash
# Export by batch ID
typer export --batch-id <BATCH_ID> --format jsonl --output export.jsonl

# Export by date range
typer export --start-date 2024-01-01 --end-date 2024-12-31 --format html --output export.html

# Export by operator
typer export --operator <OPERATOR_NAME> --format json --output export.json
```

### Mapping Table Management Command

```bash
# List all mapping table versions
typer mapping list

# Import new mapping table
typer mapping import data/sample_field_mapping.yaml

# Activate specified version mapping table
typer mapping activate v2
```

## Acceptance Testing

### 1. Service Startup Verification

```bash
# Start using Docker
docker-compose up -d
docker-compose ps

# Or start directly
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

### 2. Health Check

```bash
curl -sS -D - http://localhost:8000/health
# Expected: HTTP/1.1 200 OK, body contains {"status": "ok", "timestamp": "..."}
```

### 3. Sample Data Comparison

```bash
# Compare using CLI
typer compare data/sample_his_settlement.json data/sample_caliber_rules.json --output data/test_report.html

# Verify report generation
ls -la data/test_report.html
```

### 4. API End-to-End Verification

```bash
# 1. Health check
curl -sS http://localhost:8000/health

# 2. Upload caliber rules
curl -sS -X POST http://localhost:8000/api/v1/caliber/rules \
  -H "Content-Type: application/json" \
  -d @data/sample_caliber_rules.json

# 3. Single record comparison
curl -sS -X POST http://localhost:8000/api/v1/compare \
  -H "Content-Type: application/json" \
  -d '{"his_data": {"total_amount": 15236.50}, "caliber_version": "v1.0"}'

# 4. Download HTML report (get batch_id from comparison response)
curl -sS http://localhost:8000/api/v1/report/{batch_id}/html -o verify_report.html
```

### 5. Run Unit Tests

```bash
# Run all tests
pytest -v

# Run specific test file
pytest tests/test_api_integration.py -v

# Generate coverage report
pytest --cov=src --cov-report=html
```

## FAQ

### Q1: Service fails to start, port is occupied

```bash
# Check port occupancy
netstat -ano | findstr :8000  # Windows
# or lsof -i :8000  # Linux/Mac

# Change port
# Modify API_PORT in .env or port mapping in docker-compose.yml
```

### Q2: Comparison results are empty

Possible reasons:
1. Caliber rules not uploaded - Call `POST /api/v1/caliber/rules` first
2. Field mapping not configured - Check if `data/sample_field_mapping.yaml` exists
3. HIS data fields don't match mapping table - Check if field names are consistent

### Q3: Report generation failed

Possible reasons:
1. Template file missing - Check if `templates/deviation_report.html.j2` exists
2. Jinja2 template syntax error - Check template file content

### Q4: Cannot access data inside Docker container

Ensure data volume mount is correct:

```yaml
# docker-compose.yml
volumes:
  - ./data:/app/data
```

### Q5: How to customize deviation detection rules?

Add or modify field rule definitions in `data/sample_caliber_rules.json`:

```json
{
  "field_name": "custom_field",
  "domain": {"min": 0, "max": 100},
  "formula": "custom_formula",
  "default_value": 0
}
```

### Q6: API returns 401 Unauthorized

Currently this is a stub authentication implementation. To enable authentication:

1. Modify authentication logic in `src/api/middleware.py`
2. Add `X-API-Key: your-api-key` in request header
3. Or add `Authorization: Bearer <jwt-token>`

## Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run tests
pytest

# Start development server
uvicorn src.main:app --reload
```