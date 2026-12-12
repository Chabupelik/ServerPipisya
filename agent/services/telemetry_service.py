from __future__ import annotations

from pathlib import Path

from agent.schemas.telemetry import PhoneTelemetry

_BATTERY_STATUS_LABELS: dict[str, str] = {
    "Charging": "⚡ Заряжается",
    "Discharging": "🔋 Разряжается",
    "Not charging": "⏸ Не заряжается",
    "Full": "✅ Заряжен",
}


class TelemetryService:
    def __init__(
        self,
        power_supply_dir: Path = Path("/sys/class/power_supply"),
        default_battery_name: str = "rt5033-battery",
        uptime_path: Path = Path("/proc/uptime"),
        meminfo_path: Path = Path("/proc/meminfo"),
    ) -> None:
        self._power_supply_dir = power_supply_dir
        self._default_battery_name = default_battery_name
        self._uptime_path = uptime_path
        self._meminfo_path = meminfo_path

    def _resolve_battery_path(self) -> Path | None:
        preferred = self._power_supply_dir / self._default_battery_name
        if preferred.exists():
            return preferred
        if not self._power_supply_dir.exists():
            return None
        for entry in sorted(self._power_supply_dir.iterdir()):
            if "bat" in entry.name.lower():
                return entry
        return None

    def collect(self) -> PhoneTelemetry:
        cap = "н/д"
        status_raw = "н/д"
        temp_val = "н/д"

        bat_path = self._resolve_battery_path()
        if bat_path is not None and bat_path.exists():
            cap_file = bat_path / "capacity"
            if cap_file.exists():
                cap = cap_file.read_text(encoding="utf-8").strip()

            status_file = bat_path / "status"
            if status_file.exists():
                status_raw = status_file.read_text(encoding="utf-8").strip()

            temp_file = bat_path / "temp"
            if temp_file.exists():
                try:
                    raw_temp = float(temp_file.read_text(encoding="utf-8").strip())
                    temp_val = f"{raw_temp / 10:.1f}°C"
                except ValueError:
                    pass

        status_ru = _BATTERY_STATUS_LABELS.get(status_raw, status_raw)

        uptime_str = "н/д"
        try:
            first_line = self._uptime_path.read_text(encoding="utf-8").splitlines()[0]
            total_sec = int(float(first_line.split()[0]))
            uptime_str = f"{total_sec // 3600}ч {(total_sec % 3600) // 60}м"
        except Exception:
            pass

        ram_str = "н/д"
        try:
            mem: dict[str, int] = {}
            for line in self._meminfo_path.read_text(encoding="utf-8").splitlines():
                parts = line.split(":")
                if len(parts) == 2:
                    mem[parts[0].strip()] = int(parts[1].split()[0])
            used_mb = (mem.get("MemTotal", 0) - mem.get("MemAvailable", 0)) // 1024
            total_mb = mem.get("MemTotal", 0) // 1024
            ram_str = f"{used_mb} МБ / {total_mb} МБ"
        except Exception:
            pass

        return PhoneTelemetry(
            battery_capacity=cap,
            battery_status=status_ru,
            temperature=temp_val,
            uptime=uptime_str,
            ram=ram_str,
        )

    def format_status(self) -> str:
        telemetry = self.collect()
        return (
            "📱 *Сервер (serverpipisya)*\n\n"
            f"🔋 Заряд: *{telemetry.battery_capacity}%*\n"
            f"🔌 Статус: {telemetry.battery_status}\n"
            f"🌡 Температура: {telemetry.temperature}\n"
            f"⏱ Аптайм: {telemetry.uptime}\n"
            f"🧠 Память: {telemetry.ram}"
        )
