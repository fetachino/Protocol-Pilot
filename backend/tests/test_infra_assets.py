"""Check that the infrastructure reference files are present and valid."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[2]


def test_aws_json_files_are_valid_json():
    aws_dir = REPO_DIR / "infra" / "aws"
    names = ["iam-task-role-policy.json", "ecs-task-definition.json", "s3-bucket-policy.json"]
    for name in names:
        data = json.loads((aws_dir / name).read_text(encoding="utf-8"))
        assert isinstance(data, dict), name
    task = json.loads((aws_dir / "ecs-task-definition.json").read_text(encoding="utf-8"))
    container_names = {item["name"] for item in task["containerDefinitions"]}
    assert container_names == {"api", "worker"}
    policy = json.loads((aws_dir / "iam-task-role-policy.json").read_text(encoding="utf-8"))
    assert policy["Version"] == "2012-10-17"
    actions = {action for statement in policy["Statement"] for action in statement["Action"]}
    assert "s3:GetObject" in actions and "logs:PutLogEvents" in actions


def test_lambda_event_worker_logs_events(caplog):
    path = REPO_DIR / "infra" / "aws" / "lambda_event_worker.py"
    spec = importlib.util.spec_from_file_location("lambda_event_worker", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    event = {
        "Records": [
            {"body": json.dumps({"type": "audit_event", "action": "protocol_uploaded"})},
            {"body": "not json"},
        ]
    }
    with caplog.at_level("INFO", logger="protocolpilot.lambda"):
        result = module.handler(event, None)
    assert result == {"handled": 2}
    messages = "\n".join(record.getMessage() for record in caplog.records)
    assert "protocol_uploaded" in messages
    assert "unparsed_event" in messages


def test_yaml_manifests_parse():
    import yaml

    compose = yaml.safe_load((REPO_DIR / "docker-compose.yml").read_text(encoding="utf-8"))
    assert {"api", "worker", "postgres", "redis", "frontend"} <= set(compose["services"])

    render = yaml.safe_load((REPO_DIR / "render.yaml").read_text(encoding="utf-8"))
    names = {service["name"] for service in render["services"]}
    assert {"protocolpilot-api", "protocolpilot-redis"} <= names
    assert "databases" not in render
    api = next(service for service in render["services"] if service["name"] == "protocolpilot-api")
    db_env = next(item for item in api["envVars"] if item["key"] == "DATABASE_URL")
    assert db_env.get("sync") is False
    assert "value" not in db_env and "fromDatabase" not in db_env

    docs = list(yaml.safe_load_all((REPO_DIR / "infra" / "k8s" / "protocolpilot.yaml").read_text(encoding="utf-8")))
    kinds = {doc["kind"] for doc in docs if doc}
    assert {"Namespace", "ConfigMap", "Deployment", "Service", "Ingress"} <= kinds
    alarms_text = (REPO_DIR / "infra" / "aws" / "cloudwatch-alarms.yml").read_text(encoding="utf-8")
    assert "AWS::CloudWatch::Alarm" in alarms_text and "!Ref" in alarms_text


def test_postgres_url_uses_psycopg_driver():
    from app.db import normalize_database_url

    assert normalize_database_url("postgresql://u:p@host/db?sslmode=require") == "postgresql+psycopg://u:p@host/db?sslmode=require"
    assert normalize_database_url("postgres://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("postgresql+psycopg://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("sqlite:///./storage/demo.db") == "sqlite:///./storage/demo.db"


def test_infra_files_exist():
    expected = [
        REPO_DIR / "docker-compose.yml",
        REPO_DIR / "render.yaml",
        REPO_DIR / "infra" / "k8s" / "protocolpilot.yaml",
        REPO_DIR / "infra" / "aws" / "cloudwatch-alarms.yml",
        REPO_DIR / "infra" / "databricks" / "load_unity_catalog.py",
        REPO_DIR / "infra" / "aws" / "lambda_event_worker.py",
    ]
    for path in expected:
        assert path.exists(), str(path)
        assert path.stat().st_size > 50, str(path)
