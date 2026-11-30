# -*- coding: utf-8 -*-
"""Scheduled daemon entrypoint delegating to Manya Sync Hub v11.0 with strict atomic locking."""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manya_anti_collision import CentralAutomationLock, LockAcquisitionError
from manya_logging import get_manya_logger
from sync_manya_hub import ejecutar_sincronizacion_hub

logger = get_manya_logger("ManyaDaemon")
POLL_INTERVALS = {"EN_VIVO": 180, "PREVIA": 900}


def ejecutar_orquestador(modo: str = "once", hoy_juega: bool = False) -> None:
    while True:
        fase = "PREVIA"
        try:
            with CentralAutomationLock.acquire("manya_sync_hub", timeout_sec=60, strict=True):
                res = ejecutar_sincronizacion_hub(
                    mode="hoy-juega" if hoy_juega else "full",
                    auto_commit=True,
                    force_editorial=hoy_juega,
                )
                fase = (res.get("live") or {}).get("fase_partido", "PREVIA")
        except LockAcquisitionError as e:
            logger.warning(f"[ManyaDaemon] Ciclo omitido por exclusión mutua: {e}")
        except Exception as e:
            logger.error(f"[ManyaDaemon] Error en ciclo: {e}", exc_info=True)

        if modo == "once" or hoy_juega:
            break
        time.sleep(POLL_INTERVALS.get(fase, 3600))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Daemon Manya ServicioTI v11.0")
    p.add_argument("--daemon", action="store_true")
    p.add_argument("--once", action="store_true")
    p.add_argument("--hoy-juega", action="store_true")
    a = p.parse_args()
    ejecutar_orquestador(modo="daemon" if a.daemon else "once", hoy_juega=a.hoy_juega)
