from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class TargetState:
    status: str = "unknown"  # "unknown" | "up" | "down"
    consecutive_failures: int = 0
    consecutive_successes: int = 0
    last_checked_at: str | None = None
    last_changed_at: str | None = None
    last_alerted_at: str | None = None
    last_error: str | None = None
    last_latency_ms: float | None = None


@dataclass
class AlertEvent:
    target_name: str
    event_type: str  # "down" | "up"
    reason: str
    latency_ms: float | None = None
    timestamp: str = field(default_factory=_utc_now_iso)


class StateStore:
    """Персистентное хранилище состояний целей с защитой от спама алертами."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.targets: dict[str, TargetState] = {}
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self.targets = {}
            return
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        raw_targets = raw.get("targets", {}) if isinstance(raw, dict) else {}
        self.targets = {
            name: TargetState(**data)
            for name, data in raw_targets.items()
            if isinstance(data, dict)
        }

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "updated_at": _utc_now_iso(),
            "targets": {name: asdict(st) for name, st in self.targets.items()},
        }
        tmp_path = self.path.with_suffix(f"{self.path.suffix}.tmp")
        tmp_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp_path.replace(self.path)

    def get(self, target_name: str) -> TargetState:
        return self.targets.setdefault(target_name, TargetState())

    def record_check(
        self,
        target_name: str,
        *,
        is_healthy: bool,
        latency_ms: float | None = None,
        error: str | None = None,
        failure_threshold: int = 2,
        recovery_threshold: int = 1,
        cooldown_seconds: int = 300,
    ) -> AlertEvent | None:
        """
        Обновляет состояние цели после проверки и возвращает AlertEvent,
        если нужно отправить уведомление о падении или восстановлении.
        """
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        st = self.get(target_name)
        st.last_checked_at = now_iso
        st.last_latency_ms = latency_ms

        if is_healthy:
            st.consecutive_successes += 1
            st.consecutive_failures = 0
            st.last_error = None

            # Уведомляем о восстановлении только если цель реально была в DOWN
            if st.status == "down" and st.consecutive_successes >= recovery_threshold:
                st.status = "up"
                st.last_changed_at = now_iso
                st.last_alerted_at = now_iso
                return AlertEvent(
                    target_name=target_name,
                    event_type="up",
                    reason="Сервис снова отвечает штатно",
                    latency_ms=latency_ms,
                    timestamp=now_iso,
                )

            # Первый успешный старт или стабильная работа
            if st.status == "unknown" and st.consecutive_successes >= recovery_threshold:
                st.status = "up"
                st.last_changed_at = now_iso

            return None

        # Неудачная проверка
        st.consecutive_failures += 1
        st.consecutive_successes = 0
        st.last_error = error or "Проверка не пройдена"

        if st.consecutive_failures >= failure_threshold:
            already_down = st.status == "down"
            if not already_down:
                st.status = "down"
                st.last_changed_at = now_iso
                st.last_alerted_at = now_iso
                return AlertEvent(
                    target_name=target_name,
                    event_type="down",
                    reason=st.last_error,
                    latency_ms=latency_ms,
                    timestamp=now_iso,
                )

            # Анти-спам: повторный алерт по уже упавшему сервису — не чаще cooldown_seconds
            if self._cooldown_elapsed(st.last_alerted_at, now_dt, cooldown_seconds):
                st.last_alerted_at = now_iso
                return AlertEvent(
                    target_name=target_name,
                    event_type="down",
                    reason=f"Всё ещё недоступен: {st.last_error}",
                    latency_ms=latency_ms,
                    timestamp=now_iso,
                )

        return None

    @staticmethod
    def _cooldown_elapsed(
        last_alerted_iso: str | None,
        now_dt: datetime,
        cooldown_seconds: int,
    ) -> bool:
        if cooldown_seconds <= 0 or not last_alerted_iso:
            return False
        try:
            last_dt = datetime.fromisoformat(last_alerted_iso)
            if last_dt.tzinfo is None:
                last_dt = last_dt.replace(tzinfo=timezone.utc)
            return (now_dt - last_dt).total_seconds() >= cooldown_seconds
        except ValueError:
            return True