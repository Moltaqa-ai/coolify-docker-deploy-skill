"""Behavior tests for Coolify deploy validator (no mocks of internal helpers)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from validate_deploy import (  # noqa: E402
    build_report,
    load_deploy_config,
    validate_compose,
    validate_directory,
    validate_dockerfile,
    validate_dockerignore,
)

SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_COMPOSE = SKILL_ROOT / "assets" / "docker-compose.template.yml"
BROKEN_COMPOSE = SKILL_ROOT / "evals" / "files" / "broken-compose.yml"
EXAMPLES_ROOT = SKILL_ROOT / "assets" / "examples"


def test_team_compose_template_passes_validation() -> None:
    errors, warnings = validate_compose(TEMPLATE_COMPOSE)
    assert errors == []
    assert warnings == []


def test_broken_compose_reports_anchor_and_downstream_errors_in_one_pass() -> None:
    """Regression: missing '*' used to abort before service-level checks ran."""
    errors, warnings = validate_compose(BROKEN_COMPOSE)
    joined = "\n".join(errors)

    assert any("without '*' anchor reference" in e for e in errors)
    assert "my-api:latest" in joined
    assert any("Missing 'cpus' limit" in e for e in errors)
    assert any("Missing 'healthcheck' block" in e for e in errors)
    assert any("restart: \"no\"" in e for e in errors)
    assert any("exclude_from_hc: true" in e for e in errors)
    assert any("MYSQL_*" in e for e in errors)
    assert any("/var/lib/mysql" in e for e in errors)
    assert any("MYSQL_PASSWORD" in w for w in warnings)
    assert len(errors) > 1


@pytest.mark.parametrize(
    ("compose_body", "expected_fragment"),
    [
        (
            """
services:
  app:
    image: api:1.0.0
    cpus: 1.0
    mem_limit: 1g
    logging:
      driver: json-file
      options: {max-size: "10m", max-file: "3"}
    healthcheck:
      test: ["CMD", "true"]
""",
            None,
        ),
        (
            """
services:
  app:
    image: api:latest
    cpus: 1.0
    mem_limit: 1g
    logging:
      driver: json-file
      options: {max-size: "10m", max-file: "3"}
    healthcheck:
      test: ["CMD", "true"]
""",
            ":latest",
        ),
        (
            """
services:
  migrate:
    image: api:1.0.0
    cpus: 0.5
    mem_limit: 512m
    logging:
      driver: json-file
      options: {max-size: "10m", max-file: "3"}
""",
            'restart: "no"',
        ),
        (
            """
services:
  redis:
    image: redis:7.4-alpine
    cpus: 0.25
    mem_limit: 256m
    logging:
      driver: json-file
      options: {max-size: "10m", max-file: "3"}
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
""",
            "--maxmemory",
        ),
    ],
)
def test_compose_rule_outcomes(
    tmp_path: Path,
    compose_body: str,
    expected_fragment: str | None,
) -> None:
    compose_path = tmp_path / "docker-compose.yml"
    compose_path.write_text(compose_body, encoding="utf-8")
    errors, _warnings = validate_compose(compose_path)
    if expected_fragment is None:
        assert errors == []
    else:
        assert any(expected_fragment in error for error in errors)


def test_production_flag_skips_dev_ceiling_but_still_requires_limits(tmp_path: Path) -> None:
    compose_path = tmp_path / "docker-compose.yml"
    compose_path.write_text(
        """
services:
  app:
    image: api:1.0.0
    cpus: 8.0
    mem_limit: 16g
    logging:
      driver: json-file
      options: {max-size: "10m", max-file: "3"}
    healthcheck:
      test: ["CMD", "true"]
""",
        encoding="utf-8",
    )
    dev_errors, _ = validate_compose(compose_path, production=False)
    prod_errors, _ = validate_compose(compose_path, production=True)
    assert any("exceeds Dev ceiling" in e for e in dev_errors)
    assert prod_errors == []


def test_published_ports_warn_without_failing(tmp_path: Path) -> None:
    compose_path = tmp_path / "docker-compose.yml"
    compose_path.write_text(
        """
services:
  app:
    image: api:1.0.0
    cpus: 1.0
    mem_limit: 1g
    ports: ["3000:3000"]
    logging:
      driver: json-file
      options: {max-size: "10m", max-file: "3"}
    healthcheck:
      test: ["CMD", "true"]
""",
        encoding="utf-8",
    )
    errors, warnings = validate_compose(compose_path)
    assert errors == []
    assert any("ports:" in w for w in warnings)


def test_single_stage_dockerfile_fails_multi_stage_rule(tmp_path: Path) -> None:
    dockerfile = tmp_path / "Dockerfile"
    dockerfile.write_text(
        "FROM python:3.12-slim-bookworm\nUSER appuser\nCMD [\"true\"]\n",
        encoding="utf-8",
    )
    errors, _ = validate_dockerfile(dockerfile)
    assert any("multi-stage" in e for e in errors)


def test_dockerfile_localhost_bind_fails_traefik_rule(tmp_path: Path) -> None:
    dockerfile = tmp_path / "Dockerfile"
    dockerfile.write_text(
        """
FROM python:3.12-slim-bookworm AS builder
FROM python:3.12-slim-bookworm AS runtime
USER appuser
CMD ["uvicorn", "app:app", "--host", "127.0.0.1", "--port", "8000"]
""",
        encoding="utf-8",
    )
    errors, _ = validate_dockerfile(dockerfile)
    assert any("127.0.0.1" in e for e in errors)


def test_dockerignore_requires_git_and_env_exclusions(tmp_path: Path) -> None:
    (tmp_path / ".dockerignore").write_text("node_modules\n", encoding="utf-8")
    errors, _ = validate_dockerignore(tmp_path)
    assert any(".git" in e for e in errors)
    assert any(".env" in e for e in errors)


@pytest.mark.parametrize(
    "example_name",
    sorted(p.name for p in EXAMPLES_ROOT.iterdir() if p.is_dir())
    if EXAMPLES_ROOT.is_dir()
    else [],
)
def test_golden_example_directory_passes_validation(example_name: str) -> None:
    errors, warnings, status = validate_directory(EXAMPLES_ROOT / example_name, False)
    assert status == 0
    assert errors == []
    assert warnings == []


def test_json_report_groups_service_blockers_and_warns() -> None:
    errors, warnings = validate_compose(BROKEN_COMPOSE)
    report = build_report(BROKEN_COMPOSE, errors, warnings, status=0)
    assert report["ok"] is False
    assert report["summary"]["blockers"] == len(errors)
    assert report["by_service"]["app"]
    assert report["by_service"]["migrate"]
    assert report["by_service"]["db"]


def test_standalone_dockerfile_report_includes_coolify_ui_info(tmp_path: Path) -> None:
    (tmp_path / "Dockerfile").write_text(
        """
FROM python:3.12-slim-bookworm AS builder
FROM python:3.12-slim-bookworm AS runtime
USER appuser
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
""",
        encoding="utf-8",
    )
    (tmp_path / ".dockerignore").write_text(".git\n.env\n", encoding="utf-8")
    errors, warnings, status = validate_directory(tmp_path, False)
    report = build_report(tmp_path, errors, warnings, status)
    assert report["ok"] is True
    assert any(f["code"] == "coolify_ui_limits" for f in report["findings"])


def test_multiline_healthcheck_127_is_not_flagged_as_cmd(tmp_path: Path) -> None:
    df = tmp_path / "Dockerfile"
    df.write_text(
        "# syntax=docker/dockerfile:1.7\n"
        "FROM python:3.12-slim-bookworm AS builder\n"
        "FROM python:3.12-slim-bookworm AS runtime\n"
        "USER appuser\n"
        "HEALTHCHECK --interval=30s --timeout=5s --retries=3 \\\n"
        "  CMD python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')\"\n"
        "CMD [\"uvicorn\", \"app.main:app\", \"--host\", \"0.0.0.0\", \"--port\", \"8000\"]\n",
        encoding="utf-8",
    )
    errors, warnings = validate_dockerfile(df)
    assert errors == []
    assert warnings == []


def test_multiline_cmd_binding_127_is_still_caught(tmp_path: Path) -> None:
    df = tmp_path / "Dockerfile"
    df.write_text(
        "FROM python:3.12-slim-bookworm AS builder\n"
        "FROM python:3.12-slim-bookworm AS runtime\n"
        "USER appuser\n"
        "CMD [\"uvicorn\", \"app.main:app\", \\\n"
        "  \"--host\", \"127.0.0.1\", \"--port\", \"8000\"]\n",
        encoding="utf-8",
    )
    errors, _ = validate_dockerfile(df)
    assert any("127.0.0.1" in e for e in errors)


def test_coolify_deploy_yml_per_service_override_keeps_other_dev_caps(tmp_path: Path) -> None:
    (tmp_path / ".coolify-deploy.yml").write_text(
        "profile: dev\n"
        "one_off_services:\n"
        "  - backfill-embeddings\n"
        "allow_host_ports:\n"
        "  - ceph-api\n"
        "overrides:\n"
        "  ceph-api:\n"
        "    cpus: 2.0\n"
        "    mem_limit: 2g\n"
        "    reason: \"ONNX inference\"\n",
        encoding="utf-8",
    )
    (tmp_path / "docker-compose.yml").write_text(
        "x-defaults: &defaults\n"
        "  restart: unless-stopped\n"
        "  logging:\n"
        "    driver: json-file\n"
        "    options:\n"
        "      max-size: \"10m\"\n"
        "      max-file: \"3\"\n"
        "\n"
        "services:\n"
        "  ceph-api:\n"
        "    <<: *defaults\n"
        "    image: myorg/ceph-api:1.0.0\n"
        "    cpus: 2.0\n"
        "    mem_limit: 2g\n"
        "    ports:\n"
        "      - \"8000:8000\"\n"
        "    healthcheck:\n"
        "      test: [\"CMD\", \"python\", \"-c\", \"print(1)\"]\n"
        "\n"
        "  backfill-embeddings:\n"
        "    <<: *defaults\n"
        "    image: myorg/ceph-api:1.0.0\n"
        "    restart: \"no\"\n"
        "    exclude_from_hc: true\n"
        "    cpus: 0.5\n"
        "    mem_limit: 512m\n"
        "\n"
        "  redis:\n"
        "    <<: *defaults\n"
        "    image: redis:7.4-alpine\n"
        "    cpus: 0.5\n"
        "    mem_limit: 256m\n"
        "    command: [\"redis-server\", \"--maxmemory\", \"160mb\", \"--maxmemory-policy\", \"allkeys-lru\"]\n"
        "    healthcheck:\n"
        "      test: [\"CMD\", \"redis-cli\", \"ping\"]\n",
        encoding="utf-8",
    )
    errors, warnings, status = validate_directory(tmp_path, False)
    assert status == 0
    assert warnings == []
    assert len(errors) == 1
    assert "redis" in errors[0].lower() and "exceeds dev ceiling" in errors[0].lower()


def test_compose_discovers_nested_service_dockerfiles(tmp_path: Path) -> None:
    backend_dir = tmp_path / "backend"
    backend_dir.mkdir()
    (backend_dir / "Dockerfile").write_text(
        "FROM python:3.12-slim-bookworm\nCMD ['python', 'app.py']\n",
        encoding="utf-8",
    )
    (tmp_path / ".dockerignore").write_text(".git\n.env\n", encoding="utf-8")
    (tmp_path / "docker-compose.yml").write_text(
        "x-defaults: &defaults\n"
        "  restart: unless-stopped\n"
        "  logging:\n"
        "    driver: json-file\n"
        "    options:\n"
        "      max-size: \"10m\"\n"
        "      max-file: \"3\"\n"
        "\n"
        "services:\n"
        "  api:\n"
        "    <<: *defaults\n"
        "    build:\n"
        "      context: ./backend\n"
        "      dockerfile: Dockerfile\n"
        "    cpus: 1.0\n"
        "    mem_limit: 1g\n"
        "    healthcheck:\n"
        "      test: [\"CMD\", \"python\", \"-c\", \"print(1)\"]\n",
        encoding="utf-8",
    )
    errors, _, status = validate_directory(tmp_path, False)
    assert status == 0
    assert any("backend/Dockerfile" in e and "multi-stage" in e for e in errors)


def test_override_rejects_bool_non_positive_and_nan_values(tmp_path: Path) -> None:
    (tmp_path / ".coolify-deploy.yml").write_text(
        "overrides:\n"
        "  bad-bool:\n"
        "    cpus: true\n"
        "  bad-zero:\n"
        "    cpus: 0\n"
        "    mem_limit: 0m\n"
        "  bad-nan:\n"
        "    cpus: .nan\n",
        encoding="utf-8",
    )
    _, errors = load_deploy_config(tmp_path)
    assert len(errors) == 4
    assert any("bad-bool.cpus" in e for e in errors)
    assert any("bad-zero.cpus" in e for e in errors)
    assert any("bad-zero.mem_limit" in e for e in errors)
    assert any("bad-nan.cpus" in e for e in errors)


def test_compose_reports_missing_local_dockerfile_as_error(tmp_path: Path) -> None:
    (tmp_path / "docker-compose.yml").write_text(
        "x-defaults: &defaults\n"
        "  restart: unless-stopped\n"
        "  logging:\n"
        "    driver: json-file\n"
        "    options:\n"
        "      max-size: \"10m\"\n"
        "      max-file: \"3\"\n"
        "\n"
        "services:\n"
        "  api:\n"
        "    <<: *defaults\n"
        "    build:\n"
        "      context: ./backend\n"
        "      dockerfile: Dockerfile.typo\n"
        "    cpus: 1.0\n"
        "    mem_limit: 1g\n"
        "    healthcheck:\n"
        "      test: [\"CMD\", \"python\", \"-c\", \"print(1)\"]\n",
        encoding="utf-8",
    )
    errors, _, status = validate_directory(tmp_path, False)
    assert status == 0
    assert any("Dockerfile.typo" in e and "not found" in e for e in errors)
