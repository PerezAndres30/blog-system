import subprocess

from app.core.exceptions import PipelineError


def run_command(command: str, *, cwd: str, timeout: int, env: dict | None = None, label: str) -> str:
    """Ejecuta un comando de consola (el texto viene de la configuración, nunca del usuario)."""
    try:
        result = subprocess.run(
            command, cwd=cwd, shell=True, capture_output=True, text=True, timeout=timeout, env=env
        )
    except subprocess.TimeoutExpired as exc:
        raise PipelineError(f"{label}: tiempo agotado ({timeout} s)") from exc
    except OSError as exc:
        raise PipelineError(f"{label}: no se pudo ejecutar ({exc})") from exc
    output = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0:
        tail = "\n".join(output.strip().splitlines()[-20:])
        raise PipelineError(f"{label} falló (código {result.returncode}):\n{tail}")
    return output
