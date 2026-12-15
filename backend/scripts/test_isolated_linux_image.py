"""Run the CI image smoke checks against owned, disposable Docker resources."""

import argparse
import ipaddress
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path(__file__).resolve().parent
LABEL = "nutriplan.testing.run"
DOCKER_UNAVAILABLE = 83
DOCKER_NOT_LOCAL_LINUX = 84


def docker(*arguments, env=None, source=None, timeout=60):
    return (
        subprocess.run(
            ["docker", *arguments],
            cwd=ROOT,
            env=env,
            input=source,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=timeout,
        )
        .stdout.decode("utf-8", errors="replace")
        .strip()
    )


def docker_requirement():
    if not shutil.which("docker"):
        return DOCKER_UNAVAILABLE
    try:
        host = docker(
            "context", "inspect", "--format", "{{.Endpoints.docker.Host}}", timeout=5
        )
        host = os.environ.get("DOCKER_HOST") or host
        if not host.startswith(("unix://", "npipe://")):
            return DOCKER_NOT_LOCAL_LINUX
        if docker("info", "--format", "{{.OSType}}", timeout=8) != "linux":
            return DOCKER_NOT_LOCAL_LINUX
    except (subprocess.SubprocessError, OSError):
        return DOCKER_UNAVAILABLE
    return 0


def clean(resources, run_id):
    for kind, name in resources:
        labels = ".Labels" if kind == "network" else ".Config.Labels"
        try:
            owner = docker(
                kind,
                "inspect",
                "--format",
                "{{index " + labels + ' "' + LABEL + '"}}',
                name,
                timeout=5,
            )
            if owner != run_id:
                continue
            remove = ("rm", "--force", "--volumes") if kind == "container" else ("rm",)
            docker(kind, *remove, name, timeout=15)
        except (subprocess.SubprocessError, OSError):
            continue


def mark(directory, phase):
    (directory / "linux-image-step").write_text(phase, encoding="ascii")


def wait_for_mysql(database):
    deadline = time.monotonic() + 115
    while time.monotonic() < deadline:
        state = docker(
            "inspect", "--format", "{{.State.Health.Status}}", database, timeout=5
        )
        if state == "healthy":
            return
        if state == "unhealthy":
            break
        time.sleep(0.5)
    raise RuntimeError("Temporary MySQL did not become ready")


def verify(image, database, api, network, run_id, directory):
    mark(directory, "build")
    label = f"{LABEL}={run_id}"
    docker(
        "build",
        "--label",
        label,
        "-f",
        "backend/Dockerfile",
        "-t",
        image,
        ".",
        timeout=600,
    )

    mark(directory, "mysql")
    password = secrets.token_urlsafe(24)
    token = secrets.token_urlsafe(48)
    child = os.environ | {
        "MYSQL_DATABASE": "nutriplan",
        "MYSQL_USER": "ci_app",
        "MYSQL_PASSWORD": password,
        "MYSQL_ROOT_PASSWORD": secrets.token_urlsafe(24),
        "DATABASE_URL": f"mysql://ci_app:{password}@mysql:3306/nutriplan",
        "CORS_ORIGINS": '["https://app.example.invalid"]',
        "ENVIRONMENT": "production",
        "VISION_PROVIDER": "unavailable",
        "STAGING_ACCESS_TOKEN": token,
        "NUTRIPLAN_CI_STAGING_TOKEN": token,
    }
    docker("network", "create", "--label", label, network)
    docker(
        "run",
        "-d",
        "--name",
        database,
        "--label",
        label,
        "--network",
        network,
        "--network-alias",
        "mysql",
        "--tmpfs",
        "/var/lib/mysql",
        "-e",
        "MYSQL_DATABASE",
        "-e",
        "MYSQL_USER",
        "-e",
        "MYSQL_PASSWORD",
        "-e",
        "MYSQL_ROOT_PASSWORD",
        "--health-cmd",
        "mysqladmin ping -h 127.0.0.1",
        "--health-interval",
        "1s",
        "--health-timeout",
        "3s",
        "--health-retries",
        "90",
        "mysql:8.4",
        "--skip-log-bin",
        "--innodb-flush-log-at-trx-commit=0",
        "--innodb-doublewrite=0",
        "--performance-schema=OFF",
        env=child,
        timeout=180,
    )
    wait_for_mysql(database)

    mark(directory, "schema")
    variables = tuple(
        argument
        for name in ("DATABASE_URL", "CORS_ORIGINS", "ENVIRONMENT", "VISION_PROVIDER")
        for argument in ("-e", name)
    )
    for flag in ("--apply", "--apply", "--check"):
        docker(
            "run",
            "--rm",
            "--network",
            network,
            *variables,
            image,
            "python",
            "-m",
            "app.db.schema_admin",
            flag,
            env=child,
        )

    mark(directory, "image")
    port_inside = "8765"
    # Keep the disposable DB name resolvable after docker stop. The final probe
    # measures readiness with the DB unreachable, without a Docker DNS retry.
    database_ip = ipaddress.ip_address(
        docker(
            "inspect",
            "--format",
            "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
            database,
        )
    )
    docker(
        "run",
        "-d",
        "--name",
        api,
        "--label",
        label,
        "--network",
        network,
        "--add-host",
        f"mysql:{database_ip}",
        "-p",
        f"127.0.0.1::{port_inside}",
        *variables,
        "-e",
        f"PORT={port_inside}",
        "-e",
        "DATABASE_CONNECT_TIMEOUT_SECONDS=1",
        "-e",
        "STAGING_ACCESS_ENABLED=true",
        "-e",
        "STAGING_ACCESS_TOKEN",
        image,
        env=child,
    )
    address = docker("port", api, f"{port_inside}/tcp")
    if not re.fullmatch(r"127\.0\.0\.1:[0-9]+", address):
        raise RuntimeError("Unexpected preview port")
    smoke = [
        sys.executable,
        str(SCRIPTS / "smoke_ci_image.py"),
        "--staging-gate",
        "--base-url",
        "http://" + address,
    ]
    subprocess.run([*smoke, "--database", "up"], env=child, timeout=65, check=True)
    if docker("exec", api, "id", "-u") != "10001":
        raise RuntimeError("Unexpected API container user")
    docker("exec", api, "python", "-m", "pip", "check")
    for script, flags in (
        ("check_ci_database.py", ()),
        ("check_ci_image_assets.py", ()),
        (
            "capture_ci_environment.py",
            ("--expect-linux-py312", "--output-dir", "/tmp/nutriplan-evidence"),
        ),
    ):
        docker(
            "exec",
            "-i",
            "-e",
            "NUTRIPLAN_CI_DATABASE=1",
            api,
            "python",
            "-",
            *flags,
            source=(SCRIPTS / script).read_bytes(),
        )

    mark(directory, "readiness")
    docker("stop", database, timeout=25)
    subprocess.run([*smoke, "--database", "down"], env=child, timeout=65, check=True)


def docker_resource_name(run_id):
    return run_id.replace("_", "0")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--cleanup-only", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"nutriplan-console-[a-z0-9_]{8}", args.run_id):
        parser.error("Expected a dedicated Testing Console run id")
    if requirement := docker_requirement():
        return requirement
    resource_id = docker_resource_name(args.run_id)
    image = f"{resource_id}:qa"
    database = f"{resource_id}-mysql"
    api = f"{resource_id}-api"
    network = resource_id
    resources = (
        ("container", api),
        ("container", database),
        ("network", network),
        ("image", image),
    )
    try:
        if not args.cleanup_only:
            verify(image, database, api, network, args.run_id, Path.cwd())
    except (subprocess.SubprocessError, OSError, RuntimeError):
        return 1
    finally:
        clean(resources, args.run_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
