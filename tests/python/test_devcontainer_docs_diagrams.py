"""draw.io and PlantUML in the docs devcontainer image (TASK-357).

Docker is not available to the test run, so the RUN steps of
``Dockerfile.install.docs`` are executed with ``sh`` against stub tools and a
temporary root. That covers the architecture switch, the checksum gate and the
two wrappers; whether the real packages render a PNG is a host check.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest
from devcontainer_config import REPO_ROOT, load_jsonc

TEMPLATES = REPO_ROOT / "plugins/ralph/skills/ralph-init/templates"
DOCS = TEMPLATES / "devcontainer/lang/Dockerfile.install.docs"
DRAWIO_SHA = {
    "amd64": "906389db3214e431909eff8b882f06cbd28df363fecc77def066b6ce0f4ca8de",
    "arm64": "c0643be40f757f560ad0445c8be56629edbf3103d1d281a9d6505a55cb77eb64",
}
PLANTUML_SHA = "e9bc9e6b2eb715e8c0c929f3dcb5fc1923be13f37599b09c293c66d354e88686"


def run_step(marker: str) -> str:
    """The shell body of the one RUN instruction that contains ``marker``."""
    steps = re.findall(r"^RUN ((?:.*\\\n)*.*)$", DOCS.read_text("utf-8"), re.MULTILINE)
    (step,) = [s for s in steps if marker in s]
    return step


def execute(step: str, root: Path, arch: str = "amd64", sha_exit: int = 0) -> subprocess.CompletedProcess[str]:
    """Run ``step`` with every absolute path it writes moved under ``root``."""
    stubs = root / "stubs"
    stubs.mkdir()
    (root / "usr/local/bin").mkdir(parents=True)
    (root / "tmp").mkdir()
    log = f'echo "${{0##*/}} $*" >> "{root}/log"\n'
    bodies = {
        "dpkg": f"echo {arch}\n",
        "apt-get": log,
        "wget": log + 'while [ "$1" != -O ]; do shift; done; : > "$2"\n',
        "sha256sum": f'cat >> "{root}/sums"; exit {sha_exit}\n',
    }
    for name, body in bodies.items():
        (stubs / name).write_text("#!/bin/sh\n" + body)
        (stubs / name).chmod(0o755)
    local = re.sub(r"(?<![\w.}])/(usr/local/bin|opt/plantuml|tmp|var/lib/apt)/", rf"{root}/\1/", step)
    local = local.replace("mkdir -p /opt/plantuml", f"mkdir -p {root}/opt/plantuml")
    env = {**os.environ, "PATH": f"{stubs}:{os.environ['PATH']}"}
    return subprocess.run(["sh", "-c", local], capture_output=True, text=True, env=env, check=False)


def call_wrapper(root: Path, wrapper: str, program: str) -> list[str]:
    """Arguments ``program`` receives when ``wrapper`` is called with two arguments."""
    stub = root / "stubs" / program
    stub.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\n")
    stub.chmod(0o755)
    env = {**os.environ, "PATH": f"{root / 'stubs'}:{os.environ['PATH']}"}
    path = root / "usr/local/bin" / wrapper
    result = subprocess.run([str(path), "-x", "a b.src"], capture_output=True, text=True, env=env, check=True)
    return result.stdout.splitlines()


@pytest.mark.parametrize("arch", ["amd64", "arm64"])
def test_drawio_is_pinned_per_architecture(tmp_path: Path, arch: str) -> None:
    result = execute(run_step("drawio-desktop"), tmp_path, arch)
    assert result.returncode == 0, result.stderr
    url = f"https://github.com/jgraph/drawio-desktop/releases/download/v33.0.9/drawio-{arch}-33.0.9.deb"
    log = (tmp_path / "log").read_text()
    assert url in log
    assert (tmp_path / "sums").read_text() == f"{DRAWIO_SHA[arch]}  {tmp_path}/tmp/drawio.deb\n"
    install = next(ln for ln in log.splitlines() if " install " in ln)
    assert {f"{tmp_path}/tmp/drawio.deb", "xvfb", "xauth"} <= set(install.split())


def test_drawio_fails_the_build_on_another_architecture(tmp_path: Path) -> None:
    result = execute(run_step("drawio-desktop"), tmp_path, "riscv64")
    assert result.returncode != 0
    assert "unsupported architecture riscv64" in result.stderr
    assert not (tmp_path / "log").exists()


def test_drawio_checksum_mismatch_stops_before_the_install(tmp_path: Path) -> None:
    assert execute(run_step("drawio-desktop"), tmp_path, sha_exit=1).returncode != 0
    assert "install" not in (tmp_path / "log").read_text()


def test_drawio_headless_wraps_drawio_in_xvfb_run(tmp_path: Path) -> None:
    assert execute(run_step("drawio-headless"), tmp_path).returncode == 0
    args = call_wrapper(tmp_path, "drawio-headless", "xvfb-run")
    assert args == ["-a", "drawio", "--no-sandbox", "-x", "a b.src"]


def test_plantuml_is_pinned_and_passes_its_arguments(tmp_path: Path) -> None:
    result = execute(run_step("plantuml.jar"), tmp_path)
    assert result.returncode == 0, result.stderr
    log = (tmp_path / "log").read_text()
    assert "https://github.com/plantuml/plantuml/releases/download/v1.2026.10/plantuml-1.2026.10.jar" in log
    jar = f"{tmp_path}/opt/plantuml/plantuml.jar"
    assert (tmp_path / "sums").read_text() == f"{PLANTUML_SHA}  {jar}\n"
    install = next(ln for ln in log.splitlines() if " install " in ln)
    assert {"default-jre-headless", "graphviz", "fonts-dejavu-core"} <= set(install.split())
    args = call_wrapper(tmp_path, "plantuml", "java")
    assert args[-3:] == [jar, "-x", "a b.src"]


def test_plantuml_checksum_mismatch_fails_the_build(tmp_path: Path) -> None:
    assert execute(run_step("plantuml.jar"), tmp_path, sha_exit=1).returncode != 0
    assert not (tmp_path / "usr/local/bin/plantuml").exists()


@pytest.mark.parametrize("root", [TEMPLATES / "devcontainer", REPO_ROOT / ".devcontainer"], ids=["template", "live"])
def test_shared_memory_is_raised_once(root: Path) -> None:
    path = root / "devcontainer.json"
    assert [a for a in load_jsonc(path)["runArgs"] if "shm-size" in a] == ["--shm-size=1g"]
