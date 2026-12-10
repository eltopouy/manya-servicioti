# -*- coding: utf-8 -*-
"""Full ecosystem health & invariant audit suite — Manya ServicioTI v11.0 (14/14 checks)."""

import ast
import importlib
import json
import logging
import os
import py_compile
import re
import struct
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manya_core import AUTOMATION_DIR, BASE_DIR, DATA_DIR, LOGS_DIR, ManyaHttp, UY_TZ, read_json, write_json
from manya_logging import get_manya_logger

logger = get_manya_logger("ManyaTestEcosystem")


def _read_png_dimensions(path: Path) -> tuple[int, int] | None:
    try:
        hdr = path.read_bytes()[:24]
        if len(hdr) >= 24 and hdr[:8] == b"\x89PNG\r\n\x1a\n" and hdr[12:16] == b"IHDR":
            return struct.unpack(">II", hdr[16:24])
    except Exception:
        pass
    return None


def _has_module_level_basic_config(py_path: Path) -> bool:
    try:
        tree = ast.parse(py_path.read_text(encoding="utf-8", errors="replace"), filename=str(py_path))
    except SyntaxError:
        return True
    return any(
        isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
        and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == "basicConfig"
        for n in tree.body
    )


class ManyaEcosystemTester:
    def __init__(self, skip_network: bool = False):
        self.skip_network = skip_network
        self.results: List[Dict[str, Any]] = []
        self.passed_count = 0
        self.failed_count = 0

    def record(self, name: str, passed: bool, message: str, details: Any = None) -> None:
        if passed:
            self.passed_count += 1
        else:
            self.failed_count += 1
        self.results.append({"test": name, "status": "PASS" if passed else "FAIL", "passed": passed, "message": message, "details": details or {}, "timestamp": datetime.now(UY_TZ).isoformat()})
        logger.info(f"[{'PASS' if passed else 'FAIL'}] {name}: {message}")

    def test_timezone_and_temporal(self) -> None:
        now_uy = datetime.now(UY_TZ)
        off = now_uy.utcoffset().total_seconds() / 3600.0 if now_uy.utcoffset() else 0.0
        self.record("Zona Horaria UY_TZ (UTC-3)", off == -3.0, f"Offset {off} hs ({now_uy.strftime('%Y-%m-%d %H:%M:%S')})")
        from test_editorial_coherence import auditar_temporalidad_no_hoy_juega
        ok, errs = auditar_temporalidad_no_hoy_juega()
        self.record("Coherencia Temporal 'es_hoy'", ok, "Sin falsos 'Hoy Juega'" if ok else "; ".join(errs), {"errors": errs})

    def test_standings_mathematical_integrity(self) -> None:
        live = read_json(DATA_DIR / "live_status.json", {})
        errors = []
        if not live:
            self.record("Integridad Matemática de Tablas", False, "Falta live_status.json")
            return
        for key, min_r in (("tabla_anual", 12), ("tabla_clausura", 12), ("tabla_libertadores", 4)):
            rows = live.get(key, [])
            if len(rows) < min_r:
                errors.append(f"{key} tiene {len(rows)} filas")
                continue
            pts = [r.get("pts", 0) for r in rows]
            if pts != sorted(pts, reverse=True):
                errors.append(f"{key} desordenada por puntos")
            if [r.get("pos", 0) for r in rows] != list(range(1, len(rows) + 1)):
                errors.append(f"{key} numeración pos inconsistente")
        pen = next((r for r in live.get("tabla_anual", []) if r.get("es_penarol")), None)
        if not pen:
            errors.append("Peñarol ausente en tabla_anual")
        elif (live.get("resumen_temporada") or {}).get("penarol_anual_pts") not in (None, pen["pts"]):
            errors.append("Desfase resumen_temporada vs tabla_anual")
        self.record("Integridad Matemática de Tablas (AUF/ESPN/CONMEBOL)", not errors, f"Peñarol #{pen['pos']} ({pen['pts']} pts)" if (not errors and pen) else "; ".join(errors))

    def test_cross_dataset_rival_sync(self) -> None:
        live, intel, h2h = (read_json(DATA_DIR / fn, {}) for fn in ("live_status.json", "rival_intelligence.json", "historial_activo.json"))
        errors = []
        if live.get("rival_activo_slug") != intel.get("rival_slug"):
            errors.append("rival_activo_slug != rival_intelligence")
        if live.get("rival_activo_slug") != h2h.get("rival_slug"):
            errors.append("rival_activo_slug != historial_activo")
        if len(intel.get("duelos_tacticos_1x1", [])) < 3 or not (intel.get("scouting_tactico") or {}).get("entrenador"):
            errors.append("rival_intelligence incompleto")
        r_h2h = h2h.get("resumen") or {}
        if r_h2h and (int(r_h2h.get("goles_penarol", 0)) - int(r_h2h.get("goles_rival", 0))) != int(str(r_h2h.get("diferencia_goles", "0")).replace("+", "")):
            errors.append("H2H diferencia_goles inconsistente")
        self.record("Sincronización Cruzada Rival, Duelos y 1891 BD", not errors, f"Rival '{intel.get('rival_nombre')}' 100% sincronizado" if not errors else "; ".join(errors))

    def test_data_files_schema(self) -> None:
        req = ("live_status.json", "news_digest.json", "historial_activo.json", "rival_intelligence.json", "squad_2026.json", "history_1891.json", "efemerides_hoy.json", "escudos_uruguay.json", "galleries.json", "influencers_feed.json", "tatuajes_manya.json")
        errors = []
        for fn in req:
            parsed = read_json(DATA_DIR / fn, None)
            if not parsed:
                errors.append(f"{fn} faltante/vacío")
            elif fn in ("live_status.json", "news_digest.json", "squad_2026.json") and str(parsed.get("schema_version", "")) != "11.0":
                errors.append(f"{fn} schema_version != 11.0")
        self.record("Integridad de Datasets JSON (v11.0)", not errors, f"{len(req)} datasets JSON validados" if not errors else "; ".join(errors))

    def test_locks_health(self) -> None:
        abandoned, now_ts = [], datetime.now().timestamp()
        for d in (Path.home() / ".manya_locks", BASE_DIR.parent / ".locks"):
            if d.exists():
                for lf in d.glob("*.lock"):
                    try:
                        age = now_ts - lf.stat().st_mtime
                        if age > 900:
                            abandoned.append(f"{lf.name} ({round(age / 60, 1)}m)")
                    except Exception:
                        pass
        self.record("Salud de Locks y Anti-Colisión", not abandoned, "Sin bloqueos huérfanos" if not abandoned else str(abandoned))

    def test_external_endpoints(self) -> None:
        if self.skip_network:
            self.record("Accesibilidad de Endpoints Oficiales", True, "Omitido en modo offline")
            return
        endpoints = (
            ("Portal Oficial Manya", "https://manya.servicioti.com.uy/", False),
            ("Blogger Previa Permanente", "https://www.servicioti.com.uy/p/penarol-proximo-partido-radiografia.html", True),
            ("Blogger Archivo Histórico", "https://www.servicioti.com.uy/p/penarol-archivo-historico-de-analisis.html", True),
        )
        sess = ManyaHttp.session()
        in_ci = os.environ.get("GITHUB_ACTIONS", "").lower() == "true"

        def _chk(item):
            name, url, allow_ci_429 = item
            last_status = None
            last_err = None
            for attempt in range(3):
                try:
                    with sess.get(url, timeout=10, allow_redirects=True, verify=False, stream=True) as r:
                        last_status = r.status_code
                        if r.status_code == 200:
                            return None, None
                        if r.status_code not in (429, 500, 502, 503, 504):
                            return f"{name} ({r.status_code})", None
                except Exception as e:
                    last_err = e
                if attempt < 2:
                    time.sleep(1.0 * (attempt + 1))
            if in_ci and allow_ci_429 and last_status == 429:
                return None, f"{name} (429 rate-limit CI)"
            return f"{name} ({last_status if last_status is not None else last_err})", None

        failed, warnings = [], []
        for ep in endpoints:
            err, warn = _chk(ep)
            if err:
                failed.append(err)
            elif warn:
                warnings.append(warn)
        msg = "Todos los endpoints HTTP 200 OK"
        if warnings and not failed:
            msg = f"Portal 200 OK (aviso CI: {'; '.join(warnings)})"
        elif failed:
            msg = "; ".join(failed)
        self.record("Accesibilidad de Endpoints Oficiales", not failed, msg, {"warnings": warnings})

    def test_pwa_and_version_harmony(self) -> None:
        errors = []
        sw = (BASE_DIR / "sw.js").read_text(encoding="utf-8")
        html = (BASE_DIR / "index.html").read_text(encoding="utf-8")
        css = (BASE_DIR / "css" / "styles.css").read_text(encoding="utf-8")
        js = (BASE_DIR / "js" / "app.js").read_text(encoding="utf-8")
        mf = read_json(BASE_DIR / "manifest.json", {})

        for cond, msg in (
            ("manya-servicioti-v11.0-unified" not in sw, "sw.js CACHE_NAME != v11.0"),
            ("styles.css?v=11.0" not in sw or "app.js?v=11.0" not in sw, "sw.js assets != v11.0"),
            ("mode === 'navigate'" not in sw and 'mode === "navigate"' not in sw, "sw.js sin fallback navigate"),
            ("APP_VER = '11.0'" not in html, "index.html APP_VER != 11.0"),
            ("styles.css?v=11.0" not in html or "app.js?v=11.0" not in html, "index.html links != v11.0"),
            ("v10.0" in html or "v10.0" in sw, "Restos v10.0 en index.html/sw.js"),
            ("v11.0" not in css[:120], "styles.css sin cabecera v11.0"),
            ("APP_VERSION = '11.0'" not in js, "app.js APP_VERSION != 11.0"),
        ):
            if cond:
                errors.append(msg)

        for needle in ("minmax(0,", ":focus-visible", "prefers-reduced-motion", "scroll-margin-top"):
            if needle not in css:
                errors.append(f"styles.css carece de {needle}")
        if "shimmer" not in css.lower() and "skeleton" not in css.lower():
            errors.append("styles.css carece de shimmer/skeleton")
        top_sel = re.findall(r"(?m)^([.#a-zA-Z][^{}\n/@]{1,80})\s*\{", css)
        dups = {s: c for s, c in Counter(x.strip() for x in top_sel).items() if c > 1}
        if dups:
            errors.append(f"Selectores CSS top-level duplicados: {dups}")

        for req_k in ("id", "name", "short_name", "start_url", "scope", "display", "icons"):
            if not mf.get(req_k):
                errors.append(f"manifest.json carece de '{req_k}'")
        for ic in mf.get("icons", []):
            p_ic = BASE_DIR / ic.get("src", "").lstrip("/")
            if not p_ic.exists():
                errors.append(f"Ícono inexistente: {ic.get('src')}")
            elif p_ic.suffix.lower() == ".png":
                dims = _read_png_dimensions(p_ic)
                if dims and ic.get("sizes") != f"{dims[0]}x{dims[1]}":
                    errors.append(f"Ícono sizes mismatch: {ic.get('sizes')} != {dims}")
                if dims and dims[0] != dims[1] and "maskable" in (ic.get("purpose") or ""):
                    errors.append("Ícono no cuadrado con maskable")

        self.record("PWA Network-First, Manifest y Armonía v11.0", not errors, "PWA v11.0, manifest y CSS depurado OK" if not errors else "; ".join(errors))

    def test_frontend_xss_ux_and_a11y(self) -> None:
        errors = []
        html = (BASE_DIR / "index.html").read_text(encoding="utf-8")
        js = (BASE_DIR / "js" / "app.js").read_text(encoding="utf-8")
        for fn in ("function escapeHtml(", "function safeUrl(", "function safeImgSrc("):
            if fn not in js:
                errors.append(f"js/app.js no define {fn}")
        if re.search(r"onerror\s*=", js):
            errors.append("js/app.js contiene onerror= inline")
        for a_tag in re.findall(r"<a\b[^>]*>", html):
            if 'target="_blank"' in a_tag and "noopener" not in a_tag:
                errors.append(f"target=_blank sin noopener: {a_tag[:80]}")
            if "peñarolenlapiel" in a_tag.lower():
                errors.append("#PeñarolEnLaPiel sin URL-encoding")
        if len(re.findall(r"<h1\b[^>]*>.*?</h1>", html, re.S | re.I)) != 1:
            errors.append("index.html debe tener exactamente 1 <h1>")
        if "skip-link" not in html or 'aria-live="polite"' not in html:
            errors.append("Falta skip-link o aria-live='polite'")
        all_ids = re.findall(r'\bid="([^"]+)"', html)
        dup_ids = {k: v for k, v in Counter(all_ids).items() if v > 1}
        if dup_ids:
            errors.append(f"IDs duplicados en index.html: {dup_ids}")
        for dom_id in ("prensa-vivo", "prensa-source-chips", "prensa-search-input", "live-news-list", "manya-lightbox", "lightbox-prev", "lightbox-next", "lightbox-counter", "lightbox-credit", "lightbox-stage", "bench-line-filters", "preset-ultimo-11-btn", "preset-ideal-11-btn", "manya-toast-region", "pwa-install-btn"):
            if f'id="{dom_id}"' not in html or dom_id not in js:
                errors.append(f"Desconexión elemento '#{dom_id}'")
        for feat in ("IntersectionObserver", "beforeinstallprompt", "showToast(", "enhanceLazyImages(", "stepLightbox(", "lbTattoos"):
            if feat not in js:
                errors.append(f"js/app.js carece de {feat}")
        self.record("Seguridad XSS, UX Pro v11.0 y Accesibilidad", not errors, f"XSS sanitizado, {len(all_ids)} IDs únicos y UX Pro OK" if not errors else "; ".join(errors))

    def test_backend_logging_and_code_hygiene(self) -> None:
        errors = []
        py_files = sorted(AUTOMATION_DIR.glob("*.py"))
        for pyf in py_files:
            try:
                py_compile.compile(str(pyf), doraise=True)
            except Exception as ex:
                errors.append(f"SyntaxError en {pyf.name}: {ex}")
            if _has_module_level_basic_config(pyf):
                errors.append(f"{pyf.name} llama basicConfig() a nivel de módulo")
            if not pyf.name.startswith(("test_", "verify_")):
                txt = pyf.read_text(encoding="utf-8", errors="replace").lower()
                for bad in ("66 puntos", "66 pts", "crónica completa del 1-1"):
                    if bad in txt:
                        errors.append(f"{pyf.name} conserva hardcode obsoleto '{bad}'")
        for mod, lg_name in (("sync_manya_hub", "ManyaSyncHub"), ("manya_match_engine", "ManyaMatchEngine"), ("manya_sports_press", "ManyaSportsPress"), ("generar_cronica_gemini_narrativa", "GeminiNarrativa"), ("manya_rival_intelligence", "ManyaRivalIntelligence"), ("extraer_datos_1891", "Manya1891Extractor")):
            importlib.import_module(mod)
            lg = logging.getLogger(lg_name)
            if lg.propagate is not False:
                errors.append(f"Logger {lg_name} tiene propagate=True")
            if sum(1 for h in lg.handlers if isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler)) > 1:
                errors.append(f"Logger {lg_name} tiene StreamHandlers duplicados")
        wf_txt = (BASE_DIR / ".github" / "workflows" / "actualizar_partidos.yml").read_text(encoding="utf-8")
        if "v11.0" not in wf_txt or "v10.0" in wf_txt:
            errors.append("CI workflow fuera de versión v11.0")
        if "11.0" not in (BASE_DIR / "SPEC.md").read_text(encoding="utf-8"):
            errors.append("SPEC.md fuera de versión 11.0")
        self.record("Higiene de Logging, Scripts Activos y CI/SPEC v11.0", not errors, f"{len(py_files)} scripts compilados, 0 basicConfig, 6/6 loggers aislados" if not errors else "; ".join(errors))

    def test_libertadores_crests(self) -> None:
        lib = read_json(DATA_DIR / "live_status.json", {}).get("tabla_libertadores", [])
        errs = [r.get("equipo") for r in lib if not r.get("escudo") or not (BASE_DIR / r["escudo"].lstrip("/")).exists()]
        self.record("Escudos Oficiales Copa CONMEBOL Libertadores", not errs and len(lib) >= 4, f"{len(lib)} clubes verificados" if not errs else f"Faltantes: {errs}")

    def test_photos_and_social(self) -> None:
        from test_editorial_coherence import auditar_fotos_e_instagram_feed
        ok, errs = auditar_fotos_e_instagram_feed()
        self.record("Frescura Fotográfica y Feeds Sociales", ok, "Galerías, influencers y tatuajes íntegros" if ok else "; ".join(errs))

    def test_editorial_and_press(self) -> None:
        from test_editorial_coherence import auditar_coherencia_editorial
        ok, errs = auditar_coherencia_editorial()
        self.record("Coherencia Editorial, Prensa Difusa y SSR v11.0", ok, "Editorial, prensa y SSR v11.0 OK" if ok else "; ".join(errs))

    def test_tactical_board(self) -> None:
        from test_tactical_board import auditar_pizarra_tactica_exhaustiva
        ok, errs = auditar_pizarra_tactica_exhaustiva()
        self.record("Pizarra Táctica Pro y Plantel Verificado 2026", ok, "Plantel 2026, filtros, Último 11 y node --check OK" if ok else "; ".join(errs))

    def run_all_tests(self) -> Dict[str, Any]:
        for fn in (
            self.test_timezone_and_temporal, self.test_standings_mathematical_integrity,
            self.test_cross_dataset_rival_sync, self.test_data_files_schema, self.test_locks_health,
            self.test_external_endpoints, self.test_pwa_and_version_harmony, self.test_frontend_xss_ux_and_a11y,
            self.test_backend_logging_and_code_hygiene, self.test_libertadores_crests,
            self.test_photos_and_social, self.test_editorial_and_press, self.test_tactical_board,
        ):
            fn()
        total = self.passed_count + self.failed_count
        score = round((self.passed_count / total * 100), 1) if total else 0.0
        estado = "OPTIMO" if self.failed_count == 0 else ("DEGRADADO" if score >= 75 else "CRITICO")
        now_uy = datetime.now(UY_TZ)
        report = {"fecha_auditoria": now_uy.strftime("%d/%m/%Y %H:%M:%S"), "timestamp": now_uy.isoformat(), "schema_version": "11.0", "score_salud": score, "total_pruebas": total, "pruebas_exitosas": self.passed_count, "pruebas_fallidas": self.failed_count, "estado_general": estado, "detalle_pruebas": self.results}
        write_json(DATA_DIR / "health_status.json", report)
        with open(LOGS_DIR / "test_runs.log", "a", encoding="utf-8") as lf:
            lf.write(f"[{now_uy.strftime('%d/%m/%Y %H:%M:%S')}] v11.0 SCORE: {score}% ({self.passed_count}/{total} OK) - ESTADO: {estado}\n")
        return report


if __name__ == "__main__":
    rep = ManyaEcosystemTester(skip_network=("--offline" in sys.argv)).run_all_tests()
    print(f"\nRESUMEN FINAL:\nEstado: {rep['estado_general']} | Score: {rep['score_salud']}% | Aprobadas: {rep['pruebas_exitosas']}/{rep['total_pruebas']}")
    sys.exit(0 if rep["pruebas_fallidas"] == 0 else 1)
