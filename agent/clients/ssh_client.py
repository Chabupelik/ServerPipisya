from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

from agent.schemas.messages import SshCommandResult


def decode_output(raw_bytes: bytes) -> str:
    for enc in ("utf-8", "cp866", "cp1251"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


class SshClient:
    def __init__(
        self,
        host: str,
        user: str,
        key_path: str,
        ssh_timeout: int = 8,
        ping_timeout: int = 5,
    ) -> None:
        self._host = host
        self._user = user
        self._key_path = key_path
        self._ssh_timeout = ssh_timeout
        self._ping_timeout = ping_timeout

    def run_sync(self, command: str) -> SshCommandResult:
        if not Path(self._key_path).exists():
            return SshCommandResult(
                ok=False,
                output=f"Ошибка: ключ {self._key_path} не найден!",
            )

        ssh_cmd = [
            "ssh",
            "-q",
            "-i",
            self._key_path,
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=5",
            "-o",
            "ServerAliveInterval=2",
            "-o",
            "ServerAliveCountMax=1",
            "-o",
            "StrictHostKeyChecking=no",
            "-o",
            "UserKnownHostsFile=/dev/null",
            f"{self._user}@{self._host}",
            command,
        ]
        try:
            res = subprocess.run(
                ssh_cmd,
                capture_output=True,
                timeout=self._ssh_timeout,
            )
            raw = res.stdout if res.stdout else res.stderr
            out = decode_output(raw).strip()
            if res.returncode != 0:
                return SshCommandResult(
                    ok=False,
                    output=out or f"Ошибка SSH (код {res.returncode})",
                )
            return SshCommandResult(ok=True, output=out or "Успешно")
        except subprocess.TimeoutExpired:
            return SshCommandResult(ok=False, output="Таймаут подключения по SSH")
        except Exception as exc:
            return SshCommandResult(ok=False, output=f"Ошибка: {exc}")

    async def run(self, command: str) -> SshCommandResult:
        return await asyncio.to_thread(self.run_sync, command)

    def ping_sync(self) -> bool | None:
        try:
            res = subprocess.run(
                ["ping", "-c", "2", "-W", "1", self._host],
                stdout=subprocess.PIPE,
                timeout=self._ping_timeout,
            )
            return res.returncode == 0
        except subprocess.TimeoutExpired:
            return None

    async def ping(self) -> bool | None:
        return await asyncio.to_thread(self.ping_sync)
