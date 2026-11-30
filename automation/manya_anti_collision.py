# -*- coding: utf-8 -*-
"""Anti-collision atomic lock, schedule blackout safety, and idempotent Blogger SQLite catalog."""

import json
import os
import sqlite3
import time
from datetime import datetime, time as dtime
from pathlib import Path
from typing import Optional, Tuple

import psutil

from manya_core import BASE_DIR, DATA_DIR, UY_TZ
from manya_logging import get_manya_logger

logger = get_manya_logger("ManyaAntiCollision")
LOCKS_DIR = BASE_DIR.parent / ".locks"
LOCKS_DIR.mkdir(parents=True, exist_ok=True)


class LockAcquisitionError(TimeoutError):
    """Raised when an atomic lock cannot be acquired within timeout_sec (preserves mutual exclusion)."""


class CentralAutomationLock:
    @classmethod
    def _is_pid_alive(cls, pid: Optional[int]) -> bool:
        if not isinstance(pid, int) or pid <= 0:
            return False
        try:
            p = psutil.Process(pid)
            return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
        except (psutil.NoSuchProcess, psutil.AccessDenied, ValueError):
            return False

    @classmethod
    def acquire(
        cls,
        lock_name: str,
        timeout_sec: float = 120.0,
        stale_after_sec: float = 900.0,
        strict: bool = True,
        locks_dir: Optional[Path] = None,
    ):
        return _LockContext(lock_name, timeout_sec, stale_after_sec, strict, locks_dir or LOCKS_DIR)


class _LockContext:
    def __init__(
        self,
        lock_name: str,
        timeout_sec: float,
        stale_after_sec: float,
        strict: bool,
        locks_dir: Path,
    ):
        self.lock_name = lock_name
        self.locks_dir = Path(locks_dir)
        self.locks_dir.mkdir(parents=True, exist_ok=True)
        self.lock_file = self.locks_dir / f"{lock_name}.lock"
        self.timeout_sec = max(0.0, float(timeout_sec))
        self.stale_after_sec = max(0.0, float(stale_after_sec))
        self.strict = strict
        self.acquired = False
        self._owner_token = f"{os.getpid()}:{time.monotonic_ns()}"

    def _try_create_atomic(self) -> bool:
        try:
            fd = os.open(str(self.lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                payload = json.dumps(
                    {
                        "lock_name": self.lock_name,
                        "pid": os.getpid(),
                        "token": self._owner_token,
                        "created_at": datetime.now(UY_TZ).isoformat(),
                        "timestamp": time.time(),
                    }
                ).encode("utf-8")
                os.write(fd, payload)
            finally:
                os.close(fd)
            return True
        except FileExistsError:
            return False

    def _reap_if_stale_or_corrupt(self) -> bool:
        if not self.lock_file.exists():
            return False
        now = time.time()
        stale = False
        try:
            raw = self.lock_file.read_text(encoding="utf-8")
            data = json.loads(raw) if raw.strip() else {}
            owner_pid = data.get("pid")
            lock_time = float(data.get("timestamp", 0) or 0)
            if (not CentralAutomationLock._is_pid_alive(owner_pid)) or (now - lock_time > self.stale_after_sec):
                stale = True
        except Exception:
            # Corrupt/unreadable lock file: reap immediately if unreadable or older than 2s
            try:
                age = now - self.lock_file.stat().st_mtime
                if age >= 0.0:
                    stale = True
            except FileNotFoundError:
                return True
        if stale:
            try:
                self.lock_file.unlink(missing_ok=True)
                logger.warning(f"[Lock] Limpiado lock huérfano/corrupto '{self.lock_name}'.")
                return True
            except Exception:
                return False
        return False

    def __enter__(self):
        deadline = time.monotonic() + self.timeout_sec
        while True:
            if self._try_create_atomic():
                self.acquired = True
                logger.info(f"[Lock] ✓ Adquirido lock '{self.lock_name}' (PID {os.getpid()})")
                return self
            if self._reap_if_stale_or_corrupt():
                continue
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(0.25, remaining))

        msg = f"No se pudo adquirir el lock '{self.lock_name}' tras {self.timeout_sec}s."
        if self.strict:
            raise LockAcquisitionError(msg)
        logger.warning(f"[Lock] {msg}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.acquired:
            try:
                if self.lock_file.exists():
                    data = json.loads(self.lock_file.read_text(encoding="utf-8"))
                    if data.get("token") == self._owner_token:
                        self.lock_file.unlink(missing_ok=True)
                        logger.info(f"[Lock] Liberado lock '{self.lock_name}' (PID {os.getpid()})")
            except Exception as e:
                logger.warning(f"[Lock] Error liberando lock '{self.lock_name}': {e}")
            finally:
                self.acquired = False


class ScheduleSafety:
    """Protects morning ServicioTI automation blackout window (05:25–07:15 UY)."""

    BLACKOUT_WINDOWS = [
        (dtime(5, 25), dtime(7, 15), "Ventana Matutina ServicioTI (Clima + POTD + Noticias Uruguay)")
    ]

    @classmethod
    def is_safe_to_publish(cls, now_dt: Optional[datetime] = None) -> Tuple[bool, str]:
        now_time = (now_dt.astimezone(UY_TZ) if now_dt else datetime.now(UY_TZ)).time()
        for start_w, end_w, motivo in cls.BLACKOUT_WINDOWS:
            if start_w <= now_time <= end_w:
                return False, f"Horario protegido por {motivo}. Esperar a las {end_w.strftime('%H:%M')} hs."
        return True, "Horario libre y seguro para publicación de Peñarol."


class ManyaBloggerCatalog:
    """Isolated SQLite publication registry enforcing strict per-(match_id, post_type) idempotency."""

    DB_PATH = DATA_DIR / "manya_blogger_catalog.db"
    MATCH_SCOPED_TYPES = {"PREVIA", "HOY_JUEGA", "CRONICA"}

    @classmethod
    def init_db(cls, db_path: Optional[Path] = None) -> None:
        with sqlite3.connect(db_path or cls.DB_PATH) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS manya_posts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    post_type TEXT NOT NULL,
                    match_id TEXT,
                    match_title TEXT,
                    blogger_post_id TEXT UNIQUE,
                    blogger_url TEXT NOT NULL,
                    title TEXT NOT NULL,
                    published_date TEXT NOT NULL,
                    published_at TEXT NOT NULL,
                    word_count INTEGER,
                    status TEXT DEFAULT 'PUBLICADO'
                )"""
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_manya_match ON manya_posts(match_id, post_type)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_manya_date ON manya_posts(published_date, post_type)")

    @classmethod
    def can_publish(
        cls,
        post_type: str,
        match_id: Optional[str] = None,
        db_path: Optional[Path] = None,
        today_str: Optional[str] = None,
    ) -> Tuple[bool, str]:
        path = db_path or cls.DB_PATH
        cls.init_db(path)
        mid = str(match_id or "").strip()
        day = today_str or datetime.now(UY_TZ).strftime("%Y-%m-%d")

        if post_type == "EN_VIVO":
            if not mid:
                return False, "match_id obligatorio para publicación EN_VIVO."
            return True, f"Permitido publicar / actualizar cobertura EN VIVO ({mid})."

        if post_type in cls.MATCH_SCOPED_TYPES:
            if not mid:
                return False, f"match_id obligatorio para publicación de tipo '{post_type}'."
            with sqlite3.connect(path) as conn:
                row = conn.execute(
                    "SELECT blogger_url FROM manya_posts WHERE match_id = ? AND post_type = ? LIMIT 1",
                    (mid, post_type),
                ).fetchone()
            if row:
                return False, f"Ya existe '{post_type}' para el partido {mid}: {row[0]}"
            return True, "Permitido publicar."

        with sqlite3.connect(path) as conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM manya_posts WHERE published_date = ? AND post_type = 'NOTICIA_DIARIA'",
                (day,),
            ).fetchone()[0]
        if count >= 1:
            return False, f"Ya se publicó una noticia diaria de Peñarol hoy ({day})."
        return True, "Permitido publicar."

    @classmethod
    def register_post(
        cls,
        post_type: str,
        match_id: Optional[str],
        match_title: str,
        blogger_post_id: str,
        blogger_url: str,
        title: str,
        word_count: int = 0,
        db_path: Optional[Path] = None,
        today_str: Optional[str] = None,
    ) -> None:
        path = db_path or cls.DB_PATH
        cls.init_db(path)
        mid = str(match_id or "").strip()
        if post_type in cls.MATCH_SCOPED_TYPES and not mid:
            raise ValueError(f"match_id obligatorio para registrar post de tipo '{post_type}'")
        day = today_str or datetime.now(UY_TZ).strftime("%Y-%m-%d")
        now_iso = datetime.now(UY_TZ).isoformat()
        with sqlite3.connect(path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO manya_posts
                   (post_type, match_id, match_title, blogger_post_id, blogger_url, title, published_date, published_at, word_count, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PUBLICADO')""",
                (post_type, mid, match_title, blogger_post_id, blogger_url, title, day, now_iso, word_count),
            )
        logger.info(f"[Catálogo Peñarol] ✓ Registrado post {post_type} en BD: {blogger_url}")
