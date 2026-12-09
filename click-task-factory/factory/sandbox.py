"""Run generated code in a disposable, offline Linux filesystem sandbox."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


class SandboxUnavailable(RuntimeError):
    """A safe execution environment could not be started."""


def run(command: list[str], *, cwd: Path, env: dict[str, str], timeout: int,
        readonly: tuple[Path, ...] = (), workspace: Path | None = None) -> subprocess.CompletedProcess:
    """Run with only the temporary workspace and Python runtime visible; fail closed.

    `cwd` must be a disposable directory. No parent environment, home directory,
    host network, or host filesystem is passed through to generated code.
    """
    bwrap = shutil.which("bwrap")
    if not bwrap:
        raise SandboxUnavailable("bubblewrap is required to run generated code safely")
    cwd = Path(cwd).resolve()
    workspace = Path(workspace or cwd).resolve()
    if not cwd.is_relative_to(workspace):
        raise ValueError("cwd must be inside the temporary workspace")
    args = [bwrap, "--die-with-parent", "--new-session", "--unshare-all", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--tmpfs", "/tmp", "--dev", "/dev"]
    for path in ("/bin", "/lib", "/lib64"):
        if Path(path).exists():
            args += ["--ro-bind", path, path]
    # A venv or its base interpreter may live outside /usr. Expose only their
    # installation directories, never an entire home directory or filesystem.
    prefixes = {Path(sys.prefix).resolve(), Path(sys.base_prefix).resolve()}
    for prefix in sorted(prefixes):
        if prefix in {Path("/"), Path.home().resolve()}:
            raise SandboxUnavailable("Python runtime is too broad to expose safely")
        if not prefix.is_relative_to(Path("/usr")) and not prefix.is_relative_to(workspace):
            args += ["--ro-bind", str(prefix), str(prefix)]
    for path in readonly:
        path = Path(path).resolve()
        if not path.is_relative_to(workspace):
            args += ["--ro-bind", str(path), str(path)]
    args += ["--bind", str(workspace), str(workspace), "--chdir", str(cwd)]
    safe_env = {"PATH": "/usr/bin:/bin", "HOME": str(cwd), "TMPDIR": "/tmp",
                "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    for key in ("PYTHONPATH", "PYTHONHASHSEED", "MUT_TRACE_FILES", "MUT_TRACE_OUT"):
        if key in env:
            safe_env[key] = env[key]
    for key, value in safe_env.items():
        args += ["--setenv", key, value]
    try:
        result = subprocess.run([*args, "--", *command], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except OSError as exc:
        raise SandboxUnavailable(f"could not start bubblewrap: {exc}") from exc
    if result.returncode and result.stderr.startswith("bwrap:"):
        raise SandboxUnavailable(f"could not start bubblewrap: {result.stderr.strip()}")
    return result
