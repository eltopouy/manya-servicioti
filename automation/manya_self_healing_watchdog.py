# -*- coding: utf-8 -*-
"""Zero-hardcode self-healing watchdog for Manya ServicioTI v11.0."""

import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manya_core import BASE_DIR, DATA_DIR, LOGS_DIR, write_json
from manya_logging import get_manya_logger

logger = get_manya_logger("ManyaSelfHealing", log_file=LOGS_DIR / "self_healing.log")


class ManyaSelfHealingWatchdog:
    def __init__(self):
        self.reparaciones_realizadas: List[str] = []

    def auto_limpiar_locks_huerfanos(self) -> int:
        eliminados, now_ts = 0, datetime.now().timestamp()
        for lock_dir in (Path.home() / ".manya_locks", BASE_DIR.parent / ".locks"):
            if not lock_dir.exists():
                continue
            for lf in lock_dir.glob("*.lock"):
                try:
                    age = now_ts - lf.stat().st_mtime
                    if age > 900:
                        lf.unlink(missing_ok=True)
                        eliminados += 1
                        self.reparaciones_realizadas.append(f"Lock huérfano eliminado: {lf.name} ({round(age / 60, 1)} min)")
                except Exception:
                    pass
        return eliminados

    def ejecutar_ciclo_guardian(self, auto_push: bool = True) -> Dict[str, Any]:
        self.auto_limpiar_locks_huerfanos()
        from test_manya_ecosystem import ManyaEcosystemTester
        report = ManyaEcosystemTester().run_all_tests()
        if report.get("pruebas_fallidas", 0) > 0:
            logger.warning(f"[Auto-Healing] {report['pruebas_fallidas']} fallo(s). Ejecutando auto-reparación...")
            try:
                from sync_manya_hub import ejecutar_sincronizacion_hub, semantic_git_sync
                ejecutar_sincronizacion_hub(mode="fast", auto_commit=False)
                self.reparaciones_realizadas.append("Re-sincronización vía ManyaSyncHub (--mode fast)")
                report = ManyaEcosystemTester().run_all_tests()
                if report.get("pruebas_fallidas", 0) == 0 and auto_push:
                    semantic_git_sync("fix(auto-healing): sincronización y auto-reparación certificada 100% [skip ci]")
            except Exception as ex:
                logger.error(f"[Auto-Healing] Error: {ex}")
        report["reparaciones_aplicadas"] = self.reparaciones_realizadas
        write_json(DATA_DIR / "health_status.json", report)
        return report


if __name__ == "__main__":
    rep = ManyaSelfHealingWatchdog().ejecutar_ciclo_guardian(auto_push=True)
    sys.exit(0 if rep.get("pruebas_fallidas", 0) == 0 else 1)
