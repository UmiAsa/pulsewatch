from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path
import signal
import sys
import time

from pulsewatch.checker import check_target
from pulsewatch.config import load_config
from pulsewatch.notifier import Notifier, NotifierConfig
from pulsewatch.state import AlertEvent, StateStore

_STOP_REQUESTED = False


def _handle_stop(signum: int, frame: object) -> None:
    global _STOP_REQUESTED
    _STOP_REQUESTED = True


def load_dotenv(env_path: Path) -> None:
    """Загружает KEY=VALUE из .env в os.environ, если переменная ещё не задана."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def setup_logging(log_file: Path | None = None) -> logging.Logger:
    logger = logging.getLogger("pulsewatch")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def build_notifier(timeout_seconds: float = 10.0) -> Notifier:
    cfg = NotifierConfig(
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN") or None,
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID") or None,
        discord_webhook_url=os.getenv("DISCORD_WEBHOOK_URL") or None,
        timeout_seconds=timeout_seconds,
    )
    return Notifier(cfg)


def _extract_result(raw_result: object) -> tuple[bool, float | None, str | None]:
    """Нормализует результат check_target независимо от того, dataclass это, dict или bool."""
    if isinstance(raw_result, bool):
        return raw_result, None, None if raw_result else "Check returned False"
    if isinstance(raw_result, dict):
        ok = bool(raw_result.get("ok", raw_result.get("is_healthy", raw_result.get("up", False))))
        latency = raw_result.get("latency_ms")
        err = raw_result.get("error")
        return ok, float(latency) if latency is not None else None, str(err) if err else None

    ok = bool(
        getattr(
            raw_result,
            "is_healthy",
            getattr(raw_result, "ok", getattr(raw_result, "up", False)),
        )
    )
    latency = getattr(raw_result, "latency_ms", None)
    err = getattr(raw_result, "error", None)
    return ok, float(latency) if latency is not None else None, str(err) if err else None


def run_once(
    config_path: Path,
    state_path: Path,
    notifier: Notifier,
    logger: logging.Logger,
) -> None:
    cfg = load_config(config_path)
    store = StateStore(state_path)
    timeout = getattr(cfg.monitor, "timeout_seconds", 10.0)
    failure_threshold = getattr(cfg.monitor, "failure_threshold", 2)
    recovery_threshold = getattr(cfg.monitor, "recovery_threshold", 1)
    cooldown_seconds = getattr(cfg.monitor, "cooldown_seconds", 300)

    for target in cfg.targets:
        if getattr(target, "enabled", True) is False:
            continue
        name = target.name
        try:
            raw = check_target(target, timeout)
            ok, latency_ms, err = _extract_result(raw)
        except Exception as exc:  # noqa: BLE001
            ok, latency_ms, err = False, None, f"{type(exc).__name__}: {exc}"

        event = store.record_check(
            name,
            is_healthy=ok,
            latency_ms=latency_ms,
            error=err,
            failure_threshold=failure_threshold,
            recovery_threshold=recovery_threshold,
            cooldown_seconds=cooldown_seconds,
        )

        status_label = "UP" if ok else f"DOWN ({err})"
        lat_str = f" | {latency_ms:.1f} ms" if latency_ms is not None else ""
        logger.info("%s -> %s%s", name, status_label, lat_str)

        if event is not None:
            sent = notifier.send(event)
            logger.warning("Alert [%s] for %s: dispatch=%s", event.event_type, name, sent)

    store.save()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PulseWatch background monitor")
    parser.add_argument("--config", type=Path, default=Path("config.toml"))
    parser.add_argument("--env", type=Path, default=Path(".env"))
    parser.add_argument("--state", type=Path, default=Path("data/state.json"))
    parser.add_argument("--log", type=Path, default=Path("logs/pulsewatch.log"))
    parser.add_argument("--interval", type=int, default=None, help="Override poll interval in seconds")
    parser.add_argument("--once", action="store_true", help="Run a single check cycle and exit")
    parser.add_argument("--test-alert", action="store_true", help="Send a test alert and exit")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    load_dotenv(args.env)
    logger = setup_logging(args.log)
    notifier = build_notifier()

    if args.test_alert:
        sample = AlertEvent(
            target_name="pulsewatch-test",
            event_type="up",
            reason="Тестовое уведомление — каналы настроены верно",
            latency_ms=12.4,
        )
        res = notifier.send(sample)
        logger.info("Test alert result: %s", res)
        return 0 if any(res.values()) else 1

    signal.signal(signal.SIGINT, _handle_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_stop)

    cfg = load_config(args.config)
    interval = args.interval or getattr(cfg.monitor, "interval_seconds", 60)

    logger.info("PulseWatch started (interval=%ss, once=%s)", interval, args.once)
    while not _STOP_REQUESTED:
        try:
            run_once(args.config, args.state, notifier, logger)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Error during monitor cycle: %s", exc)

        if args.once or _STOP_REQUESTED:
            break

        for _ in range(max(1, int(interval))):
            if _STOP_REQUESTED:
                break
            time.sleep(1)

    logger.info("PulseWatch stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())