from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from agent.clients.ssh_client import SshClient, decode_output
from agent.clients.wol import build_magic_packet, send_wol
from agent.core.config import AgentSettings
from agent.schemas.messages import SshCommandResult
from agent.services.action_service import ActionService
from agent.services.telemetry_service import TelemetryService
from agent.services.ws_runner import AgentWsRunner


class PhoneAgentTests(unittest.IsolatedAsyncioTestCase):
    def test_settings_ws_url_resolution_and_masking(self) -> None:
        settings_plain = AgentSettings(
            vps_ws_url="wss://example.com/ws/agent",
            hub_secret="secret-token",
        )
        self.assertEqual(
            settings_plain.resolved_ws_url,
            "wss://example.com/ws/agent?token=secret-token",
        )
        self.assertEqual(
            settings_plain.masked_ws_url,
            "wss://example.com/ws/agent?token=%2A%2A%2A",
        )

        settings_with_query = AgentSettings(
            vps_ws_url="wss://example.com/ws/agent?token=already",
            hub_secret="ignored",
        )
        self.assertEqual(
            settings_with_query.resolved_ws_url,
            "wss://example.com/ws/agent?token=already",
        )
        self.assertEqual(
            settings_with_query.masked_ws_url,
            "wss://example.com/ws/agent?token=%2A%2A%2A",
        )

    def test_wol_magic_packet_and_broadcast(self) -> None:
        packet = build_magic_packet("aa:bb:cc:dd:ee:ff")
        self.assertEqual(len(packet), 102)
        self.assertEqual(packet[:6], b"\xff" * 6)
        self.assertEqual(packet[6:], bytes.fromhex("aabbccddeeff") * 16)

        with self.assertRaises(ValueError):
            build_magic_packet("invalid-mac")

        with patch("agent.clients.wol.socket.socket") as mock_socket_cls:
            sock_instance = mock_socket_cls.return_value.__enter__.return_value
            send_wol("aa-bb-cc-dd-ee-ff", broadcast_ip="255.255.255.255", port=9)
            sock_instance.sendto.assert_called_once_with(packet, ("255.255.255.255", 9))

    def test_decode_output_encodings(self) -> None:
        self.assertEqual(decode_output("Привет".encode()), "Привет")
        self.assertEqual(decode_output("Привет".encode("cp866")), "Привет")

    async def test_ssh_client_run_and_ping(self) -> None:
        missing_client = SshClient(
            host="192.0.2.10",
            user="Admin",
            key_path="/nonexistent/id_rsa_win",
        )
        missing_res = await missing_client.run("shutdown /s /t 1")
        self.assertFalse(missing_res.ok)
        self.assertIn("не найден", missing_res.output)

        with tempfile.TemporaryDirectory() as tmp:
            key_file = Path(tmp) / "id_rsa_win"
            key_file.write_text("key", encoding="utf-8")
            client = SshClient(
                host="192.0.2.10",
                user="Admin",
                key_path=str(key_file),
            )

            with patch(
                "agent.clients.ssh_client.subprocess.run",
                return_value=SimpleNamespace(returncode=0, stdout=b"OK\n", stderr=b""),
            ):
                ok_res = await client.run("schtasks /run /tn SleepPC")
                self.assertTrue(ok_res.ok)
                self.assertEqual(ok_res.output, "OK")

            with patch(
                "agent.clients.ssh_client.subprocess.run",
                return_value=SimpleNamespace(
                    returncode=1, stdout=b"", stderr=b"Access denied"
                ),
            ):
                err_res = await client.run("shutdown /s /t 1")
                self.assertFalse(err_res.ok)
                self.assertEqual(err_res.output, "Access denied")

            with patch(
                "agent.clients.ssh_client.subprocess.run",
                side_effect=subprocess.TimeoutExpired(cmd="ssh", timeout=8),
            ):
                timeout_res = await client.run("schtasks /run /tn SleepPC")
                self.assertFalse(timeout_res.ok)
                self.assertEqual(timeout_res.output, "Таймаут подключения по SSH")

            with patch(
                "agent.clients.ssh_client.subprocess.run",
                return_value=SimpleNamespace(returncode=0),
            ):
                self.assertTrue(await client.ping())

            with patch(
                "agent.clients.ssh_client.subprocess.run",
                return_value=SimpleNamespace(returncode=1),
            ):
                self.assertFalse(await client.ping())

            with patch(
                "agent.clients.ssh_client.subprocess.run",
                side_effect=subprocess.TimeoutExpired(cmd="ping", timeout=5),
            ):
                self.assertIsNone(await client.ping())

    def test_telemetry_service_collect_and_format(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ps_dir = root / "power_supply"
            bat_dir = ps_dir / "rt5033-battery"
            bat_dir.mkdir(parents=True)
            (bat_dir / "capacity").write_text("87\n", encoding="utf-8")
            (bat_dir / "status").write_text("Charging\n", encoding="utf-8")

            uptime_file = root / "uptime"
            uptime_file.write_text("7325.42 12000.00\n", encoding="utf-8")

            meminfo_file = root / "meminfo"
            meminfo_file.write_text(
                "MemTotal:        2048000 kB\nMemAvailable:    1024000 kB\n",
                encoding="utf-8",
            )

            svc = TelemetryService(
                power_supply_dir=ps_dir,
                uptime_path=uptime_file,
                meminfo_path=meminfo_file,
            )
            status_text = svc.format_status()
            self.assertIn("📱 *Сервер (serverpipisya)*", status_text)
            self.assertIn("🔋 Заряд: *87%*", status_text)
            self.assertIn("⚡ Заряжается", status_text)
            self.assertNotIn("Температура", status_text)
            self.assertIn("2ч 2м", status_text)
            self.assertIn("1000 МБ / 2000 МБ", status_text)

            bat_dir.rename(ps_dir / "main_battery")
            fallback_telemetry = svc.collect()
            self.assertEqual(fallback_telemetry.battery_capacity, "87")

    async def test_action_service_and_ws_runner(self) -> None:
        settings = AgentSettings(
            vps_ws_url="wss://example.com/ws/agent",
            hub_secret="sec",
            win_host="192.0.2.10",
            win_mac="aa:bb:cc:dd:ee:ff",
        )
        ssh_client = MagicMock(spec=SshClient)
        ssh_client.run = AsyncMock(return_value=SshCommandResult(ok=True, output="OK"))
        ssh_client.ping = AsyncMock(return_value=True)

        telemetry = MagicMock(spec=TelemetryService)
        telemetry.format_status = MagicMock(return_value="📱 *Сервер (serverpipisya)*")

        svc = ActionService(
            settings=settings,
            ssh_client=ssh_client,
            telemetry_service=telemetry,
        )

        with patch("agent.services.action_service.send_wol") as mock_wol:
            self.assertEqual(await svc.execute("wake"), "Магический пакет отправлен!")
            self.assertEqual(await svc.execute("ВКЛ"), "Магический пакет отправлен!")
            self.assertEqual(mock_wol.call_count, 2)

        self.assertEqual(
            await svc.execute("sleep"),
            "ПК отправлен в спящий режим",
        )
        self.assertEqual(await svc.execute("сон"), "ПК отправлен в спящий режим")
        self.assertEqual(await svc.execute("shutdown"), "Windows выключается")
        self.assertEqual(await svc.execute("restart3"), "Экран 3 перезагружен!")
        self.assertEqual(await svc.execute("deskrift"), "Deskrift запущен!")

        ssh_client.run = AsyncMock(return_value=SshCommandResult(ok=True, output="101"))
        self.assertEqual(await svc.execute("monitors:status"), "101")

        ssh_client.run = AsyncMock(return_value=SshCommandResult(ok=True, output="bad"))
        self.assertEqual(await svc.execute("monitors:status"), "111")

        ssh_client.run = AsyncMock(return_value=SshCommandResult(ok=True, output="OK"))
        self.assertEqual(await svc.execute("monitors:1:0"), "Монитор 1 выключен")
        self.assertEqual(await svc.execute("monitors:2:1"), "Монитор 2 включён")
        self.assertEqual(await svc.execute("monitors:3:0"), "Монитор 3 выключен")
        self.assertEqual(await svc.execute("monitors:all:1"), "Все мониторы включены")
        self.assertEqual(await svc.execute("monitors:all:0"), "Все мониторы выключены")
        self.assertIn("Неизвестная команда", await svc.execute("monitors:4:0"))
        self.assertIn("Неизвестная команда", await svc.execute("monitors:1:0&whoami"))

        ssh_client.run = AsyncMock(
            return_value=SshCommandResult(ok=False, output="boom")
        )
        self.assertEqual(await svc.execute("shutdown"), "Ошибка выключения: boom")
        self.assertEqual(await svc.execute("deskrift"), "Ошибка запуска: boom")
        self.assertEqual(await svc.execute("monitors:status"), "Ошибка: boom")
        self.assertEqual(await svc.execute("monitors:1:0"), "Ошибка: boom")

        self.assertEqual(
            await svc.execute("ping"),
            "Статус ПК (192.0.2.10): 🟢 Онлайн",
        )
        ssh_client.ping = AsyncMock(return_value=False)
        self.assertEqual(
            await svc.execute("пинг"),
            "Статус ПК (192.0.2.10): 🔴 Офлайн",
        )
        ssh_client.ping = AsyncMock(return_value=None)
        self.assertEqual(
            await svc.execute("ping"),
            "Статус ПК (192.0.2.10): 🔴 Офлайн (таймаут)",
        )

        self.assertEqual(await svc.execute("сервер"), "📱 *Сервер (serverpipisya)*")
        self.assertEqual(await svc.execute("unknown"), "Неизвестная команда: unknown")

        runner = AgentWsRunner(settings=settings, action_service=svc)
        raw_reply = await runner.handle_raw_message(json.dumps({"action": "server"}))
        self.assertEqual(
            json.loads(raw_reply),
            {"result": "📱 *Сервер (serverpipisya)*"},
        )


if __name__ == "__main__":
    unittest.main()
