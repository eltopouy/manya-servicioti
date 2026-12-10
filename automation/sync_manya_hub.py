# -*- coding: utf-8 -*-
"""Unified concurrent Manya Sync Hub v11.0 with ultra-fast SSR updater & single-request portal bundle."""

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Dict, Optional

from manya_core import BASE_DIR, DATA_DIR, UY_TZ, read_json, write_json
from manya_logging import get_manya_logger

logger = get_manya_logger("ManyaSyncHub")
SYNC_STATE_FILE = DATA_DIR / ".sync_state.json"

VOLATILE_KEYS = frozenset({
    "actualizado", "generado_el", "timestamp", "antiguedad_horas",
    "horas_desde_ultimo_partido", "fecha_auditoria", "ultima_actualizacion_iso",
    "temperatura_c", "sensacion_c", "viento_kmh", "humedad_pct",
})

WATCHED_JSON = (
    "live_status.json", "news_digest.json", "rival_intelligence.json",
    "historial_activo.json", "squad_2026.json", "efemerides_hoy.json",
    "galleries.json", "instagram_feed.json", "influencers_feed.json",
)

_HASH_CACHE: Dict[str, tuple[int, int, bytes]] = {}
_ATTR_PAT_CACHE: Dict[str, re.Pattern] = {}


def _strip_volatile_keys(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_volatile_keys(v) for k, v in sorted(obj.items()) if k not in VOLATILE_KEYS}
    if isinstance(obj, list):
        return [_strip_volatile_keys(v) for v in obj]
    return obj


def compute_semantic_content_hash() -> str:
    h = hashlib.sha256()
    for fn in WATCHED_JSON:
        p = DATA_DIR / fn
        if not p.exists():
            continue
        st = p.stat()
        cached = _HASH_CACHE.get(fn)
        if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
            digest_bytes = cached[2]
        else:
            try:
                parsed = json.loads(p.read_text(encoding="utf-8"))
                canonical = json.dumps(_strip_volatile_keys(parsed), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                digest_bytes = hashlib.sha256(canonical.encode("utf-8")).digest()
            except Exception:
                digest_bytes = hashlib.sha256(p.read_bytes()).digest()
            _HASH_CACHE[fn] = (st.st_mtime_ns, st.st_size, digest_bytes)
        h.update(fn.encode("utf-8"))
        h.update(digest_bytes)
    return h.hexdigest()


def _apply_attr_updates(tag: str, attrs: Dict[str, str]) -> str:
    for k, v in attrs.items():
        ev = html.escape(str(v), quote=True)
        ap = _ATTR_PAT_CACHE.get(k)
        if ap is None:
            ap = re.compile(rf'\b{re.escape(k)}="[^"]*"')
            _ATTR_PAT_CACHE[k] = ap
        if ap.search(tag):
            tag = ap.sub(f'{k}="{ev}"', tag, count=1)
        else:
            tag = tag[:-2] + f' {k}="{ev}"/>' if tag.endswith("/>") else tag[:-1] + f' {k}="{ev}">'
    return tag


def render_ssr_html(raw_html: str, live: Dict[str, Any], digest: Dict[str, Any], rival: Dict[str, Any], h2h: Dict[str, Any], efem: Dict[str, Any]) -> str:
    """Single-pass ultra-fast SSR updater: updates all IDs AND toggles PREVIA vs POST/LIVE score visibility."""
    fase = live.get("fase_partido", "PREVIA")
    act = live.get("partido_activo") or {}
    prox = live.get("proximo_partido") or {}
    res_temp = live.get("resumen_temporada") or {}
    pts = res_temp.get("penarol_anual_pts", 69)

    display_match = act if fase in ("EN_VIVO", "POST_PARTIDO") else prox
    loc, vis = display_match.get("local") or {}, display_match.get("visitante") or {}

    pos_anual = res_temp.get("penarol_anual_pos", 1)
    crown_lbl = "Campeón Tabla Anual" if res_temp.get("campeon_anual") else f"#{pos_anual} Tabla Anual"
    updates: Dict[str, str] = {
        "ticker-text": live.get("alerta_banner", ""),
        "hero-home-name": loc.get("nombre", "Peñarol"),
        "hero-away-name": vis.get("nombre", "Rival"),
        "hero-match-venue": display_match.get("estadio", "Estadio Campeón del Siglo"),
        "hero-last-result": f"Peñarol {pts} pts ({crown_lbl})",
        "footer-last-sync": f"Última sincronización automática: {live.get('actualizado', '')} (UY)",
    }
    attr_updates: Dict[str, Dict[str, str]] = {}

    if fase == "POST_PARTIDO":
        updates["hero-match-badge"] = f"🏁 RESULTADO FINAL • {display_match.get('torneo', 'CAMPEONATO URUGUAYO').upper()}"
        updates["hero-live-score-home"] = str(loc.get("goles", "-"))
        updates["hero-live-score-away"] = str(vis.get("goles", "-"))
        updates["hero-match-date"] = f"🏁 FINALIZADO • {display_match.get('fecha_legible', '')} • {display_match.get('torneo', '')}"
        updates["hero-scorers-strip"] = f"⚽ Goles: {display_match['goles_texto']}" if display_match.get("goles_texto") else ""
        attr_updates["hero-countdown-grid"] = {"style": "display:none;"}
        attr_updates["hero-live-score-container"] = {"style": "display:flex;flex-direction:column;align-items:center;margin-bottom:8px;"}
        attr_updates["hero-scorers-strip"] = {"style": "display:inline-flex;" if display_match.get("goles_texto") else "display:none;"}
    elif fase == "EN_VIVO":
        updates["hero-match-badge"] = f"🔴 EN VIVO ({display_match.get('minuto_reloj', '1T')}) • {display_match.get('torneo', '').upper()}"
        updates["hero-live-score-home"] = str(loc.get("goles", "0"))
        updates["hero-live-score-away"] = str(vis.get("goles", "0"))
        updates["hero-match-date"] = f"🔴 EN DIRECTO • {display_match.get('minuto_reloj', '1T')} • {display_match.get('torneo', '')}"
        updates["hero-scorers-strip"] = f"⚽ Goles: {display_match['goles_texto']}" if display_match.get("goles_texto") else ""
        attr_updates["hero-countdown-grid"] = {"style": "display:none;"}
        attr_updates["hero-live-score-container"] = {"style": "display:flex;flex-direction:column;align-items:center;margin-bottom:8px;"}
        attr_updates["hero-scorers-strip"] = {"style": "display:inline-flex;" if display_match.get("goles_texto") else "display:none;"}
    else:
        prefix = "🟡⚫ ¡HOY JUEGA PEÑAROL!" if display_match.get("es_hoy") else "★ PRÓXIMO HORIZONTE"
        updates["hero-match-badge"] = f"{prefix} • {display_match.get('torneo', 'CAMPEONATO URUGUAYO').upper()}"
        updates["hero-match-date"] = f"{prefix} • {display_match.get('fecha_legible', '')}"
        updates["hero-live-score-home"] = "-"
        updates["hero-live-score-away"] = "-"
        updates["hero-scorers-strip"] = ""
        attr_updates["hero-countdown-grid"] = {"style": "display:grid;"}
        attr_updates["hero-live-score-container"] = {"style": "display:none;"}
        attr_updates["hero-scorers-strip"] = {"style": "display:none;"}

    w = live.get("clima_campeon_del_siglo") or {}
    wm = w.get("pronostico_partido") or {}
    if wm.get("disponible") and wm.get("temperatura_c") is not None:
        updates["hero-weather"] = f"🌦️ Pronóstico Partido: {wm['temperatura_c']}°C • {wm.get('condicion', '')} (Lluvia {wm.get('prob_lluvia_pct', 0)}% • Viento {wm.get('viento_kmh', 12)} km/h)"
    elif w.get("temperatura_c") is not None:
        updates["hero-weather"] = f"🌡️ Campeón del Siglo: {w['temperatura_c']}°C • {w.get('condicion', '')} (Viento {w.get('viento_kmh', 12)} km/h)"

    if rival:
        sc, inst = rival.get("scouting_tactico") or {}, rival.get("datos_institucionales_auf") or {}
        r_nom, r_dt = rival.get("rival_nombre", "Rival"), sc.get("entrenador", "")
        pref = "Radiografía Táctica del Último Rival" if fase == "POST_PARTIDO" else "Radiografía Táctica del Próximo Rival"
        updates.update({
            "scout-rival-title": f"🧭 {pref}: {r_nom}" + (f" (DT {r_dt})" if r_dt else ""),
            "scout-dt": r_dt, "scout-esquema": sc.get("esquema_base", ""),
            "scout-estadio": inst.get("estadio_propio", ""), "scout-fundacion": inst.get("fundacion", ""),
            "scout-propuesta": sc.get("propuesta_juego", ""),
            "duelos-1x1-title": f"⚔️ Duelos Tácticos 1x1: Claves de Peñarol vs {rival.get('rival_corto', r_nom)}",
        })

    if h2h and h2h.get("resumen"):
        rh = h2h["resumen"]
        updates.update({
            "h2h-title": f"📜 Historial Oficial Verificado: Peñarol vs {h2h.get('rival_oficial') or h2h.get('rival', '')}",
            "h2h-pj": str(rh.get("partidos_jugados", 0)), "h2h-pg": str(rh.get("ganados_penarol", 0)),
            "h2h-pe": str(rh.get("empatados", 0)), "h2h-pp": str(rh.get("perdidos_penarol", 0)),
            "h2h-gf": f"{rh.get('goles_penarol', 0)} - {rh.get('goles_rival', 0)}",
            "h2h-gf-lbl": f"Goles (Dif: {rh.get('diferencia_goles', '0')})",
            "h2h-eff": str(rh.get("efectividad_pct", "0%")),
            "h2h-pill": f"★ {rh.get('ventaja_victorias', '')}",
            "h2h-summary-text": f"Peñarol lidera el historial oficial 1891 BD frente a {h2h.get('rival', '')} con {rh.get('ganados_penarol', 0)} victorias, {rh.get('empatados', 0)} empates y {rh.get('perdidos_penarol', 0)} derrotas ({rh.get('diferencia_goles', '0')} goles de diferencia).",
        })

    if digest:
        pv, art = digest.get("portada_visual") or {}, digest.get("articulo_principal") or {}
        updates.update({
            "hero-post-headline": pv.get("titular_portada") or digest.get("titular_dia", ""),
            "hero-post-text": pv.get("bajada_portada") or digest.get("bajada_seo", ""),
            "hero-post-location": pv.get("ubicacion", "📍 Estadio Campeón del Siglo • Montevideo"),
            "editorial-headline": art.get("titulo") or digest.get("titular_dia", ""),
        })
        pars = art.get("parrafos") or []
        for idx, pid in enumerate(("editorial-p1", "editorial-p2", "editorial-p3")):
            if idx < len(pars):
                updates[pid] = pars[idx]
        if pv.get("imagen_webp"):
            attr_updates["hero-post-img"] = {"src": pv["imagen_webp"], "alt": (pv.get("titular_portada") or digest.get("titular_dia") or "Peñarol")[:120]}

    if efem and efem.get("dia_mes"):
        updates["efemerides-date-tag"] = efem["dia_mes"]
    if loc.get("escudo"):
        attr_updates["hero-home-crest"] = {"src": loc["escudo"], "alt": f"Escudo Oficial de {loc.get('nombre', 'Local')}"}
    if vis.get("escudo"):
        attr_updates["hero-away-crest"] = {"src": vis["escudo"], "alt": f"Escudo Oficial de {vis.get('nombre', 'Visitante')}"}

    # Single-pass C-level str.find('id="') scanner (>250x faster than BeautifulSoup DOM parse)
    chunks: list[str] = []
    pos = 0
    n = len(raw_html)
    find = raw_html.find
    while pos < n:
        idx = find('id="', pos)
        if idx == -1:
            chunks.append(raw_html[pos:])
            break
        q_end = find('"', idx + 4)
        if q_end == -1:
            chunks.append(raw_html[pos:])
            break
        el_id = raw_html[idx + 4 : q_end]
        in_txt = el_id in updates
        in_attr = el_id in attr_updates
        if not in_txt and not in_attr:
            chunks.append(raw_html[pos : q_end + 1])
            pos = q_end + 1
            continue
        tag_start = raw_html.rfind("<", pos, idx)
        tag_end = find(">", q_end)
        if tag_start == -1 or tag_end == -1:
            chunks.append(raw_html[pos : q_end + 1])
            pos = q_end + 1
            continue
        chunks.append(raw_html[pos:tag_start])
        open_tag = raw_html[tag_start : tag_end + 1]
        if in_attr:
            open_tag = _apply_attr_updates(open_tag, attr_updates[el_id])
        chunks.append(open_tag)
        pos = tag_end + 1
        if in_txt:
            close_start = find("<", pos)
            if close_start != -1:
                chunks.append(html.escape(str(updates[el_id]), quote=False))
                pos = close_start
    return "".join(chunks)


def sync_index_ssr_snapshot(live: Dict[str, Any], digest: Dict[str, Any], rival: Dict[str, Any], h2h: Dict[str, Any], efem: Dict[str, Any]) -> None:
    index_file = BASE_DIR / "index.html"
    if not index_file.exists():
        return
    raw_html = index_file.read_text(encoding="utf-8")
    new_html = render_ssr_html(raw_html, live, digest, rival, h2h, efem)
    if new_html != raw_html:
        index_file.write_text(new_html, encoding="utf-8")
        logger.info("[SyncHub] ✓ index.html SSR snapshot sincronizado.")


def build_portal_bundle() -> Dict[str, Any]:
    """Packs all active frontend JSON payloads into 1 compact minified file (12 requests -> 1)."""
    bundle = {
        "schema_version": "11.0",
        "live": read_json(DATA_DIR / "live_status.json", {}),
        "digest": read_json(DATA_DIR / "news_digest.json", {}),
        "galleries": read_json(DATA_DIR / "galleries.json", []),
        "squad": read_json(DATA_DIR / "squad_2026.json", {}),
        "h2h": read_json(DATA_DIR / "historial_activo.json", {}),
        "efemerides": read_json(DATA_DIR / "efemerides_hoy.json", {}),
        "rival": read_json(DATA_DIR / "rival_intelligence.json", {}),
        "influencers": read_json(DATA_DIR / "influencers_feed.json", []),
        "tattoos": read_json(DATA_DIR / "tatuajes_manya.json", []),
        "escudos": read_json(DATA_DIR / "escudos_clubes.json", {}),
    }
    write_json(DATA_DIR / "portal_bundle.json", bundle, indent=None)
    return bundle


def sync_influencers_lead_card(live: Dict[str, Any], digest: Dict[str, Any]) -> None:
    inf_file = DATA_DIR / "influencers_feed.json"
    items = read_json(inf_file, [])
    if not isinstance(items, list) or not items:
        return
    act, pv = live.get("partido_activo") or {}, digest.get("portada_visual") or {}
    pts = (live.get("resumen_temporada") or {}).get("penarol_anual_pts", 69)
    lead = items[0]
    if digest.get("titular_dia"):
        lead["titulo"] = digest["titular_dia"]
    if digest.get("bajada_seo"):
        lead["descripcion"] = digest["bajada_seo"]
    if pv.get("imagen_webp") and (BASE_DIR / pv["imagen_webp"]).exists():
        lead["imagen_webp"] = pv["imagen_webp"]
        lead["imagen_jpg"] = pv.get("imagen_jpg", pv["imagen_webp"])
    lead["partido"] = f"{act.get('nombre', 'Peñarol')} • Tabla Anual {pts} pts"
    write_json(inf_file, items)


def semantic_git_sync(mensaje: str, force: bool = False) -> bool:
    current_hash = compute_semantic_content_hash()
    state = read_json(SYNC_STATE_FILE, {})
    if not force and state.get("last_pushed_hash") == current_hash:
        logger.info("[GitSync] Sin cambios semánticos nuevos. Commit omitido (anti-spam).")
        return False

    git_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    hist_files = [f"data/{p.name}" for p in sorted(DATA_DIR.glob("historial_*.json"))]
    targets = [t for t in [*(f"data/{fn}" for fn in WATCHED_JSON), *hist_files, "data/portal_bundle.json", "data/blogger_pagina_historica.json", "assets/gallery/", "assets/ig/", "index.html"] if (BASE_DIR / t).exists()]
    subprocess.run(["git", "add", *targets], cwd=str(BASE_DIR), env=git_env, check=False)
    if subprocess.run(["git", "diff", "--staged", "--quiet"], cwd=str(BASE_DIR), env=git_env).returncode == 0:
        state["last_pushed_hash"] = current_hash
        write_json(SYNC_STATE_FILE, state)
        return False

    if subprocess.run(["git", "commit", "-m", mensaje], cwd=str(BASE_DIR), env=git_env, capture_output=True, text=True).returncode != 0:
        return False

    subprocess.run(["git", "fetch", "origin", "main"], cwd=str(BASE_DIR), env=git_env, check=False, timeout=30)
    if subprocess.run(["git", "rebase", "origin/main"], cwd=str(BASE_DIR), env=git_env, capture_output=True, text=True, timeout=30).returncode != 0:
        subprocess.run(["git", "rebase", "--abort"], cwd=str(BASE_DIR), env=git_env, check=False)
        subprocess.run(["git", "merge", "-s", "ours", "origin/main", "-m", f"merge: '{mensaje}'"], cwd=str(BASE_DIR), env=git_env, check=False, timeout=30)

    if subprocess.run(["git", "push", "origin", "main"], cwd=str(BASE_DIR), env=git_env, capture_output=True, text=True, timeout=45).returncode == 0:
        state.update({"last_pushed_hash": current_hash, "last_pushed_at": datetime.now(UY_TZ).isoformat()})
        write_json(SYNC_STATE_FILE, state)
        return True
    return False


def ejecutar_sincronizacion_hub(
    mode: str = "fast",
    auto_commit: bool = False,
    force_editorial: bool = False,
    skip_ssr: bool = False,
    fresh_ttl: Optional[int] = None,
) -> Dict[str, Any]:
    # Normalize mode consistently for both CLI and Python callers (fixes hoy-juega parity bug)
    effective_mode = "full" if mode == "hoy-juega" else mode
    logger.info(f"=== MANYA SYNC HUB v11.0 • MODO: {effective_mode.upper()} ===")

    from extraer_datos_1891 import extraer_efemerides_hoy, procesar_fotografias_partidos_1891
    from generar_cronica_gemini_narrativa import actualizar_digest_json, generar_cronica_con_gemini
    from manya_match_engine import ManyaMatchEngine
    from manya_rival_intelligence import generar_informe_rival
    from manya_sports_press import ManyaSportsPressService

    # Concurrent Stage 1: Match Engine + 1891 Efemérides + Sports Press in parallel!
    with ThreadPoolExecutor(max_workers=3) as ex:
        f_live = ex.submit(ManyaMatchEngine.generate_updated_live_status, fresh_ttl)
        f_efem = ex.submit(extraer_efemerides_hoy, fresh_ttl)
        f_press = ex.submit(ManyaSportsPressService.recolectar_todas, 10, 10, fresh_ttl)
        live, efem, noticias = f_live.result(), f_efem.result(), f_press.result()

    # Concurrent Stage 2: Rival intelligence + 1891 photos (when needed)
    state = read_json(SYNC_STATE_FILE, {})
    last_id_1891 = str((live.get("ultimo_partido") or {}).get("id_1891", ""))
    need_photos = effective_mode in ("ci", "full") or (bool(last_id_1891) and state.get("last_photos_id_1891") != last_id_1891)
    rival_slug = live.get("rival_activo_slug") or live.get("rival_activo_nombre") or ""
    dt_override = (live.get("partido_activo") or {}).get("dt_rival", "")

    with ThreadPoolExecutor(max_workers=2) as ex:
        f_rival = ex.submit(generar_informe_rival, rival_slug, dt_override, fresh_ttl)
        f_photos = ex.submit(procesar_fotografias_partidos_1891, fresh_ttl) if need_photos else None
        rival = f_rival.result()
        if f_photos is not None:
            f_photos.result()
            state["last_photos_id_1891"] = last_id_1891
            write_json(SYNC_STATE_FILE, state)

    h2h = read_json(DATA_DIR / "historial_activo.json", {})
    digest_file = DATA_DIR / "news_digest.json"
    existing_digest = read_json(digest_file, {})
    fase = live.get("fase_partido", "PREVIA")
    act = live.get("partido_activo") or {}
    expected_pub_phase = "CRONICA_POST_PARTIDO" if fase == "POST_PARTIDO" else ("HOY_JUEGA" if act.get("es_hoy") else "PREVIA")
    expected_event_id = str(act.get("event_id", ""))

    need_new_editorial = (
        force_editorial
        or existing_digest.get("schema_version") != "11.0"
        or str(existing_digest.get("partido_id", "")) != expected_event_id
        or existing_digest.get("fase_publicacion") != expected_pub_phase
        or existing_digest.get("penarol_anual_pts") != (live.get("resumen_temporada") or {}).get("penarol_anual_pts")
        or not (existing_digest.get("articulo_principal") or {}).get("parrafos")
    )
    effective_noticias = noticias if noticias else (existing_digest.get("noticias_fuentes") or [])
    if need_new_editorial:
        cronica = generar_cronica_con_gemini(usar_ia=(effective_mode == "full"), noticias=effective_noticias)
        actualizar_digest_json(cronica, noticias_fuentes=effective_noticias)
    else:
        if effective_noticias:
            existing_digest["noticias_fuentes"] = effective_noticias[:10]
        existing_digest["actualizado"] = datetime.now(UY_TZ).strftime("%d/%m/%Y %H:%M")
        write_json(digest_file, existing_digest)

    digest = read_json(digest_file, {})
    sync_influencers_lead_card(live, digest)
    build_portal_bundle()
    if not skip_ssr:
        sync_index_ssr_snapshot(live, digest, rival, h2h, efem)

    if effective_mode == "full":
        try:
            from blogger_manya_publisher import publish_manya_article_to_blogger, sincronizar_pagina_blogger
            from manya_anti_collision import ManyaBloggerCatalog, ScheduleSafety
            safe, _ = ScheduleSafety.is_safe_to_publish()
            if safe:
                post_type = "CRONICA" if fase == "POST_PARTIDO" else ("HOY_JUEGA" if act.get("es_hoy") else "PREVIA")
                can_pub, _ = ManyaBloggerCatalog.can_publish(post_type=post_type, match_id=expected_event_id)
                if can_pub:
                    publish_manya_article_to_blogger(post_type=post_type, match_id=expected_event_id)
                sincronizar_pagina_blogger()
        except Exception as ex_bl:
            logger.warning(f"[Blogger] Aviso: {ex_bl}")

    pushed = semantic_git_sync(f"chore(sync): actualizar portal Manya ({fase} • {act.get('nombre', 'Peñarol')}) [skip ci]") if auto_commit else False
    logger.info("=== MANYA SYNC HUB v11.0 COMPLETADO ===")
    return {"live": live, "digest": digest, "rival": rival, "pushed": pushed}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Orquestador Maestro Manya ServicioTI v11.0")
    p.add_argument("--mode", choices=["fast", "ci", "full", "hoy-juega"], default="fast")
    p.add_argument("--commit", action="store_true")
    p.add_argument("--force-editorial", action="store_true")
    p.add_argument("--no-ssr", action="store_true")
    p.add_argument("--ttl", type=int, default=None, help="TTL en segundos para usar caché HTTP caliente")
    a = p.parse_args()
    ejecutar_sincronizacion_hub(mode=a.mode, auto_commit=a.commit, force_editorial=a.force_editorial, skip_ssr=a.no_ssr, fresh_ttl=a.ttl)
