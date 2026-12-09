#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["pyyaml>=6.0"]
# ///
"""
Coolify Docker Deployment Validator
Author: Eng. Ahmed Assem AI Engineer

Validates docker-compose.yml (or compose.yaml), Dockerfile, and .dockerignore
against team Coolify Dev Server deployment standards.

Usage:
    python3 validate_deploy.py <project_dir_or_compose_file> [--production] [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    print(
        "[ERROR] PyYAML is required to run validate_deploy.py. Install with: pip install pyyaml",
        file=sys.stderr,
    )
    sys.exit(2)


MEMORY_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([kmg]i?b?)?\s*$", re.IGNORECASE)
# Matches YAML merge keys missing the required '*' (e.g. "<<: defaults").
MISSING_ANCHOR_RE = re.compile(
    r"^(\s*<<\s*:\s*)([a-zA-Z_][a-zA-Z0-9_-]*)\s*$",
    re.MULTILINE,
)
ONE_OFF_NAMES = ("migrate", "migration", "seed", "seeder", "init", "setup")
WEAK_SECRETS = frozenset({"secret", "password", "123456", "admin", "changeme", "root"})
COMPOSE_FILENAMES = (
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
)
SERVICE_PREFIX_RE = re.compile(r"^Service '([^']+)':\s*(.*)$")
REPORT_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Finding:
    severity: str  # blocker | warn | info
    message: str
    service: str | None = None
    file: str | None = None
    code: str = "rule"


def parse_memory_mb(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value) / (1024 * 1024)
    match = MEMORY_RE.match(str(value))
    if not match:
        return None
    amount = float(match.group(1))
    unit = (match.group(2) or "b").lower()
    if unit.startswith("g"):
        return amount * 1024.0
    if unit.startswith("m"):
        return amount
    if unit.startswith("k"):
        return amount / 1024.0
    return amount / (1024.0 * 1024.0)


def infer_service_limits(name: str, svc: dict[str, Any]) -> tuple[str, float, float]:
    """Return (category_label, max_cpu, max_ram_mb) for Dev server baseline."""
    lower_name = name.lower()
    image = str(svc.get("image", "")).lower()

    if "redis" in lower_name or "redis" in image:
        return ("Redis", 0.25, 256.0)
    if any(k in lower_name or k in image for k in ("postgres", "mysql", "mariadb", "db")):
        return ("Database", 1.0, 2048.0)
    if any(k in lower_name or k in image for k in ("nginx", "static", "flutter", "dashboard")):
        return ("Static Frontend / Nginx", 0.25, 128.0)
    if any(k in lower_name for k in ("worker", "celery", "queue", "horizon", "cron")):
        return ("Background Worker", 0.5, 512.0)
    if any(k in lower_name for k in ("next", "web", "frontend")):
        return ("Next.js / Frontend", 1.0, 1024.0)
    return ("Backend / App", 1.0, 1024.0)


def is_one_off_service(name: str) -> bool:
    lower = name.lower()
    return any(token in lower for token in ONE_OFF_NAMES)


def repair_missing_anchor_refs(raw_text: str) -> tuple[str, list[str]]:
    """Report and rewrite '<<: name' to '<<: *name' so later checks still run."""
    errors: list[str] = []

    def _replace(match: re.Match[str]) -> str:
        anchor = match.group(2)
        errors.append(
            f"Found '<<: {anchor}' without '*' anchor reference. Use '<<: *{anchor}'."
        )
        return f"{match.group(1)}*{anchor}"

    return MISSING_ANCHOR_RE.sub(_replace, raw_text), errors


def environment_keys(env_raw: Any) -> list[str]:
    if isinstance(env_raw, dict):
        return list(env_raw.keys())
    if isinstance(env_raw, list):
        return [str(item).split("=", 1)[0] for item in env_raw]
    return []


def command_as_text(command: Any) -> str:
    if isinstance(command, list):
        return " ".join(str(part) for part in command)
    return str(command or "")


def check_image_pin(svc_name: str, image: str) -> list[str]:
    if not image:
        return []
    if image.endswith(":latest") or (":" not in image and "$" not in image):
        return [
            f"Service '{svc_name}': Image '{image}' must pin an explicit version tag "
            "(never ':latest')."
        ]
    return []


def check_cpu_ceiling(svc_name: str, svc: dict[str, Any], cpus: Any) -> list[str]:
    category, max_cpu, _ = infer_service_limits(svc_name, svc)
    try:
        cpu_val = float(cpus)
    except (ValueError, TypeError):
        return [f"Service '{svc_name}': Invalid 'cpus' value '{cpus}'."]
    if cpu_val > max_cpu:
        return [
            f"Service '{svc_name}' ({category}): cpus={cpu_val} exceeds Dev ceiling {max_cpu}."
        ]
    return []


def check_mem_ceiling(svc_name: str, svc: dict[str, Any], mem_limit: Any) -> list[str]:
    category, _, max_ram_mb = infer_service_limits(svc_name, svc)
    ram_mb = parse_memory_mb(mem_limit)
    if ram_mb is None:
        return [f"Service '{svc_name}': Invalid 'mem_limit' value '{mem_limit}'."]
    if ram_mb > max_ram_mb:
        return [
            f"Service '{svc_name}' ({category}): mem_limit={mem_limit} exceeds "
            f"Dev ceiling {int(max_ram_mb)}m."
        ]
    return []


def check_resource_limits(
    svc_name: str,
    svc: dict[str, Any],
    production: bool,
) -> list[str]:
    errors: list[str] = []
    cpus = svc.get("cpus")
    mem_limit = svc.get("mem_limit")
    if cpus is None:
        errors.append(f"Service '{svc_name}': Missing 'cpus' limit.")
    if mem_limit is None:
        errors.append(f"Service '{svc_name}': Missing 'mem_limit'.")
    if production:
        return errors
    if cpus is not None:
        errors.extend(check_cpu_ceiling(svc_name, svc, cpus))
    if mem_limit is not None:
        errors.extend(check_mem_ceiling(svc_name, svc, mem_limit))
    return errors


def check_logging(svc_name: str, svc: dict[str, Any]) -> list[str]:
    logging_cfg = svc.get("logging")
    if not isinstance(logging_cfg, dict):
        return [
            f"Service '{svc_name}': Missing 'logging' rotation config "
            "(inherit via '<<: *defaults')."
        ]
    opts = logging_cfg.get("options") or {}
    if not isinstance(opts, dict) or not opts.get("max-size") or not opts.get("max-file"):
        return [
            f"Service '{svc_name}': 'logging.options' must define both "
            "'max-size' and 'max-file'."
        ]
    return []


def check_one_off_job(svc_name: str, svc: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if str(svc.get("restart", "")).lower() != "no":
        errors.append(
            f"Service '{svc_name}': One-off job must set restart: \"no\" "
            "(Coolify defaults to unless-stopped)."
        )
    if svc.get("exclude_from_hc") is not True:
        errors.append(
            f"Service '{svc_name}': One-off job must set exclude_from_hc: true for Coolify."
        )
    return errors


def check_health_or_one_off(svc_name: str, svc: dict[str, Any]) -> list[str]:
    if is_one_off_service(svc_name):
        return check_one_off_job(svc_name, svc)
    if "healthcheck" not in svc:
        return [f"Service '{svc_name}': Missing 'healthcheck' block."]
    return []


def check_postgres_mismatch(svc_name: str, env_keys: list[str], vols: list[str]) -> list[str]:
    errors: list[str] = []
    if any(k.startswith("MYSQL_") for k in env_keys):
        errors.append(
            f"Service '{svc_name}': PostgreSQL image uses MYSQL_* env vars. "
            "Replace with POSTGRES_*."
        )
    if any("/var/lib/mysql" in v for v in vols):
        errors.append(
            f"Service '{svc_name}': PostgreSQL image mounts /var/lib/mysql. "
            "Use /var/lib/postgresql/data."
        )
    return errors


def check_mysql_mismatch(svc_name: str, env_keys: list[str], vols: list[str]) -> list[str]:
    errors: list[str] = []
    if any(k.startswith("POSTGRES_") for k in env_keys):
        errors.append(
            f"Service '{svc_name}': MySQL/MariaDB image uses POSTGRES_* env vars. "
            "Replace with MYSQL_*."
        )
    if any("/var/lib/postgresql" in v for v in vols):
        errors.append(
            f"Service '{svc_name}': MySQL/MariaDB image mounts /var/lib/postgresql. "
            "Use /var/lib/mysql."
        )
    return errors


def check_database_mismatch(svc_name: str, image: str, svc: dict[str, Any]) -> list[str]:
    env_keys = environment_keys(svc.get("environment", {}))
    vols = [str(v) for v in (svc.get("volumes") or [])]
    image_lower = image.lower()
    if "postgres" in image_lower or "pgvector" in image_lower:
        return check_postgres_mismatch(svc_name, env_keys, vols)
    if "mysql" in image_lower or "mariadb" in image_lower:
        return check_mysql_mismatch(svc_name, env_keys, vols)
    return []


def check_redis_maxmemory(svc_name: str, image: str, svc: dict[str, Any]) -> list[str]:
    if "redis" not in image.lower():
        return []
    if "--maxmemory" not in command_as_text(svc.get("command")):
        return [
            f"Service '{svc_name}': Redis command must include "
            "'--maxmemory 160mb --maxmemory-policy allkeys-lru'."
        ]
    return []


def warn_weak_secrets(svc_name: str, env_raw: dict[str, Any]) -> list[str]:
    warnings: list[str] = []
    for key, value in env_raw.items():
        if not any(tok in str(key).upper() for tok in ("PASS", "SECRET", "TOKEN", "KEY")):
            continue
        if str(value).strip().lower() in WEAK_SECRETS:
            warnings.append(
                f"Service '{svc_name}': Environment variable '{key}' uses a "
                f"hardcoded placeholder value. Use '${{{key}:?Set {key}}}' or a "
                "Coolify SERVICE_PASSWORD_* magic variable."
            )
    return warnings


def collect_service_warnings(svc_name: str, svc: dict[str, Any]) -> list[str]:
    warnings: list[str] = []
    if svc.get("ports"):
        warnings.append(
            f"Service '{svc_name}': Publishes host 'ports:'. On Coolify, remove 'ports:' "
            "and use 'expose:' or SERVICE_URL_<NAME>_<PORT> so Traefik routes traffic "
            "without Dev port collisions."
        )
    env_raw = svc.get("environment", {})
    if isinstance(env_raw, dict):
        warnings.extend(warn_weak_secrets(svc_name, env_raw))
    if "env_file" in svc:
        warnings.append(
            f"Service '{svc_name}': 'env_file' is ignored by Coolify if the file is "
            "gitignored. Prefer '${VAR:?}' in 'environment:'."
        )
    return warnings


def validate_service(
    svc_name: str,
    svc: dict[str, Any],
    production: bool,
) -> tuple[list[str], list[str]]:
    if not isinstance(svc, dict):
        return [f"Service '{svc_name}': Must be a YAML mapping."], []

    image = str(svc.get("image", ""))
    errors: list[str] = []
    errors.extend(check_image_pin(svc_name, image))
    errors.extend(check_resource_limits(svc_name, svc, production))
    errors.extend(check_logging(svc_name, svc))
    errors.extend(check_health_or_one_off(svc_name, svc))
    errors.extend(check_database_mismatch(svc_name, image, svc))
    errors.extend(check_redis_maxmemory(svc_name, image, svc))
    return errors, collect_service_warnings(svc_name, svc)


def load_compose_services(compose_path: Path, repaired_text: str) -> tuple[dict[str, Any] | None, str | None]:
    try:
        data = yaml.safe_load(repaired_text)
    except yaml.YAMLError as exc:
        return None, f"{compose_path.name}: Invalid YAML syntax: {exc}"
    if not isinstance(data, dict) or not isinstance(data.get("services"), dict):
        return None, f"{compose_path.name}: Missing top-level 'services' mapping."
    return data["services"], None


def validate_compose(compose_path: Path, production: bool = False) -> tuple[list[str], list[str]]:
    raw_text = compose_path.read_text(encoding="utf-8")
    repaired_text, anchor_errors = repair_missing_anchor_refs(raw_text)
    errors = [f"{compose_path.name}: {msg}" for msg in anchor_errors]
    services, load_error = load_compose_services(compose_path, repaired_text)
    if load_error:
        return errors + [load_error], []

    warnings: list[str] = []
    for svc_name, svc in services.items():
        svc_errors, svc_warnings = validate_service(svc_name, svc, production)
        errors.extend(svc_errors)
        warnings.extend(svc_warnings)
    return errors, warnings


def check_dockerfile_from_pins(dockerfile_name: str, from_lines: list[str]) -> list[str]:
    errors: list[str] = []
    if len(from_lines) < 2:
        errors.append(
            f"{dockerfile_name}: Must use a multi-stage build (at least 2 FROM instructions)."
        )
    for from_line in from_lines:
        parts = from_line.split()
        if len(parts) < 2:
            continue
        img = parts[1]
        if img.endswith(":latest") or (
            ":" not in img and "$" not in img and img.lower() != "scratch"
        ):
            errors.append(
                f"{dockerfile_name}: Base image '{img}' must pin a specific "
                "version tag (no ':latest')."
            )
    return errors


def check_dockerfile_user(dockerfile_name: str, from_lines: list[str], user_lines: list[str]) -> list[str]:
    if not user_lines:
        if any("nginx-unprivileged" in line.lower() for line in from_lines[-1:]):
            return []
        return [
            f"{dockerfile_name}: Missing non-root 'USER' instruction in final stage."
        ]
    last_user = user_lines[-1].split()[1].lower()
    if last_user in ("root", "0", "0:0"):
        return [f"{dockerfile_name}: Final 'USER' cannot be root ({last_user})."]
    return []


def check_dockerfile_bind_address(dockerfile_name: str, lines: list[str]) -> list[str]:
    errors: list[str] = []
    for line in lines:
        if re.match(r"^\s*(CMD|ENTRYPOINT)\s+", line, re.IGNORECASE) and "127.0.0.1" in line:
            errors.append(
                f"{dockerfile_name}: CMD/ENTRYPOINT binds to 127.0.0.1. "
                "Bind to 0.0.0.0 so Coolify Traefik can route traffic."
            )
    return errors


def validate_dockerfile(dockerfile_path: Path) -> tuple[list[str], list[str]]:
    lines = dockerfile_path.read_text(encoding="utf-8").splitlines()
    from_lines = [line.strip() for line in lines if re.match(r"^\s*FROM\s+", line, re.IGNORECASE)]
    user_lines = [line.strip() for line in lines if re.match(r"^\s*USER\s+", line, re.IGNORECASE)]
    name = dockerfile_path.name
    errors = check_dockerfile_from_pins(name, from_lines)
    errors.extend(check_dockerfile_user(name, from_lines, user_lines))
    errors.extend(check_dockerfile_bind_address(name, lines))
    return errors, []


def validate_dockerignore(project_dir: Path) -> tuple[list[str], list[str]]:
    ignore_path = project_dir / ".dockerignore"
    if not ignore_path.exists():
        return ["Missing '.dockerignore' file in project root."], []

    text = ignore_path.read_text(encoding="utf-8", errors="replace")
    entries = {
        line.strip().rstrip("/")
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    errors: list[str] = []
    if ".git" not in entries:
        errors.append(".dockerignore: Must exclude '.git'.")
    if not any(entry.startswith(".env") for entry in entries):
        errors.append(".dockerignore: Must exclude '.env' (and '.env.*').")
    return errors, []


def resolve_dir_targets(project_dir: Path) -> tuple[Path | None, Path | None]:
    compose_file = next(
        (project_dir / name for name in COMPOSE_FILENAMES if (project_dir / name).exists()),
        None,
    )
    dockerfile = project_dir / "Dockerfile"
    return compose_file, dockerfile if dockerfile.exists() else None


def append_dockerfile_checks(
    project_dir: Path,
    dockerfile: Path,
    errors: list[str],
    warnings: list[str],
) -> None:
    errs, warns = validate_dockerfile(dockerfile)
    errors.extend(errs)
    warnings.extend(warns)
    errs, warns = validate_dockerignore(project_dir)
    errors.extend(errs)
    warnings.extend(warns)


def validate_directory(project_dir: Path, production: bool) -> tuple[list[str], list[str], int]:
    compose_file, dockerfile = resolve_dir_targets(project_dir)
    if not compose_file and not dockerfile:
        print(
            f"[ERROR] No docker-compose.yml or Dockerfile found in {project_dir}",
            file=sys.stderr,
        )
        return [], [], 2

    errors: list[str] = []
    warnings: list[str] = []
    if compose_file:
        errs, warns = validate_compose(compose_file, production=production)
        errors.extend(errs)
        warnings.extend(warns)
    if dockerfile:
        append_dockerfile_checks(project_dir, dockerfile, errors, warnings)
    return errors, warnings, 0


def validate_file_target(target: Path, production: bool) -> tuple[list[str], list[str], int]:
    if target.suffix in (".yml", ".yaml"):
        return (*validate_compose(target, production=production), 0)
    if target.name.startswith("Dockerfile"):
        return (*validate_dockerfile(target), 0)
    print(f"[ERROR] Unsupported file target: {target}", file=sys.stderr)
    return [], [], 2


def finding_from_message(severity: str, message: str, file_hint: str | None = None) -> Finding:
    match = SERVICE_PREFIX_RE.match(message)
    if match:
        return Finding(
            severity=severity,
            message=match.group(2),
            service=match.group(1),
            file=file_hint,
            code="service_rule",
        )
    return Finding(severity=severity, message=message, file=file_hint, code="file_rule")


def coolify_ui_checklist(target: Path) -> list[Finding]:
    """Standalone Dockerfile apps need Coolify UI Resource Limits (no Compose)."""
    if not target.is_dir():
        return []
    compose_file, dockerfile = resolve_dir_targets(target)
    if compose_file or not dockerfile:
        return []
    return [
        Finding(
            severity="info",
            code="coolify_ui_limits",
            message=(
                "Standalone Dockerfile deploy: set CPU Limit, Memory Limit, and "
                "Memory Reservation under Coolify Application -> Resource Limits."
            ),
            file=str(dockerfile.name),
        )
    ]


def build_report(
    target: Path,
    errors: list[str],
    warnings: list[str],
    status: int,
) -> dict[str, Any]:
    findings = [finding_from_message("blocker", msg) for msg in errors]
    findings.extend(finding_from_message("warn", msg) for msg in warnings)
    findings.extend(coolify_ui_checklist(target))
    by_service: dict[str, list[dict[str, Any]]] = {}
    for finding in findings:
        key = finding.service or "_global"
        by_service.setdefault(key, []).append(asdict(finding))
    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "ok": status == 0 and not errors,
        "target": str(target),
        "summary": {
            "blockers": len(errors),
            "warns": len(warnings),
            "infos": sum(1 for f in findings if f.severity == "info"),
        },
        "findings": [asdict(f) for f in findings],
        "by_service": by_service,
        "exit_code": 1 if errors else status,
    }


def print_text_report(errors: list[str], warnings: list[str]) -> int:
    for warning in warnings:
        print(f"[WARN]  {warning}")
    for error in errors:
        print(f"[ERROR] {error}")
    if errors:
        print(
            f"\nValidation FAILED with {len(errors)} error(s) "
            f"and {len(warnings)} warning(s)."
        )
        return 1
    print(f"Validation PASSED with 0 errors and {len(warnings)} warning(s).")
    return 0


def print_report(
    target: Path,
    errors: list[str],
    warnings: list[str],
    status: int,
    as_json: bool,
) -> int:
    if status != 0 and not errors:
        return status
    if as_json:
        report = build_report(target, errors, warnings, status)
        print(json.dumps(report, indent=2))
        return int(report["exit_code"])
    return print_text_report(errors, warnings)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate Coolify Docker deployment files.")
    parser.add_argument("target", help="Project directory or path to docker-compose.yml")
    parser.add_argument(
        "--production",
        action="store_true",
        help="Skip Dev server resource ceiling checks (still requires limits to be defined).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit a structured JSON report (blockers/warns/infos, by_service) for CI.",
    )
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()
    target = Path(args.target).resolve()
    if not target.exists():
        if args.json:
            print(
                json.dumps(
                    {
                        "schema_version": REPORT_SCHEMA_VERSION,
                        "ok": False,
                        "target": str(target),
                        "summary": {"blockers": 1, "warns": 0, "infos": 0},
                        "findings": [
                            asdict(
                                Finding(
                                    severity="blocker",
                                    message=f"Path does not exist: {target}",
                                    code="path_missing",
                                )
                            )
                        ],
                        "by_service": {},
                        "exit_code": 2,
                    },
                    indent=2,
                )
            )
        else:
            print(f"[ERROR] Path does not exist: {target}", file=sys.stderr)
        return 2
    if target.is_file():
        errors, warnings, status = validate_file_target(target, args.production)
    else:
        errors, warnings, status = validate_directory(target, args.production)
    return print_report(target, errors, warnings, status, args.json)


if __name__ == "__main__":
    sys.exit(main())
