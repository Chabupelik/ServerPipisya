from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict

from agent.core.messages import (
    DEFAULT_ERROR_PREFIX,
    DESKRIFT_ERROR_PREFIX,
    DESKRIFT_SUCCESS_TEXT,
    RESTART3_SUCCESS_TEXT,
    SHUTDOWN_ERROR_PREFIX,
    SHUTDOWN_SUCCESS_TEXT,
    SLEEP_SUCCESS_TEXT,
)

MONITOR_CMD_RE = re.compile(r"^monitors:(?P<target>[1-3]|all):(?P<state>[01])$")
MONITOR_MASK_RE = re.compile(r"^[01]{3}$")
MONITORS_STATUS_ACTION = "monitors:status"
DEFAULT_MONITOR_MASK = "111"


class SshCommandSpec(BaseModel):
    model_config = ConfigDict(frozen=True)

    command: str
    success_message: str
    error_prefix: str = DEFAULT_ERROR_PREFIX


SSH_COMMANDS: dict[str, SshCommandSpec] = {
    "sleep": SshCommandSpec(
        command="schtasks /run /tn SleepPC",
        success_message=SLEEP_SUCCESS_TEXT,
    ),
    "shutdown": SshCommandSpec(
        command="shutdown /s /t 1",
        success_message=SHUTDOWN_SUCCESS_TEXT,
        error_prefix=SHUTDOWN_ERROR_PREFIX,
    ),
    "restart3": SshCommandSpec(
        command="schtasks /run /tn RestartDisplay3",
        success_message=RESTART3_SUCCESS_TEXT,
    ),
    "deskrift": SshCommandSpec(
        command="schtasks /run /tn RunDeskrift",
        success_message=DESKRIFT_SUCCESS_TEXT,
        error_prefix=DESKRIFT_ERROR_PREFIX,
    ),
}

ACTION_ALIASES: dict[str, str] = {
    "wake": "wake",
    "вкл": "wake",
    "sleep": "sleep",
    "сон": "sleep",
    "shutdown": "shutdown",
    "выкл": "shutdown",
    "restart3": "restart3",
    "рестарт 3": "restart3",
    "deskrift": "deskrift",
    "дескрифт": "deskrift",
    "server": "server",
    "сервер": "server",
    "ping": "ping",
    "пинг": "ping",
}


def build_monitors_status_cmd(state_path: str) -> str:
    return (
        f'cmd /c "if exist {state_path} '
        f"(type {state_path}) else (echo {DEFAULT_MONITOR_MASK})"
        f'"'
    )


def build_monitors_set_cmd(
    queue_path: str,
    task_name: str,
    target: str,
    state: str,
) -> str:
    return (
        f'cmd /c "echo {target}:{state}>>{queue_path} & schtasks /run /tn {task_name}"'
    )
