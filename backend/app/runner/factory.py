from app.config import get_settings
from app.runner.base import RunnerService
from app.runner.docker_runner import DockerRunner
from app.runner.subprocess_runner import SubprocessRunner


def get_runner() -> RunnerService:
    settings = get_settings()
    if settings.runner == "docker":
        return DockerRunner(
            image=settings.runner_docker_image,
            timeout_seconds=settings.runner_timeout_seconds,
        )
    return SubprocessRunner(timeout_seconds=settings.runner_timeout_seconds)
