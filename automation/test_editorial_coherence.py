# -*- coding: utf-8 -*-
"""Dynamic editorial, temporal, press & photographic coherence QA suite — Manya v11.0."""

import difflib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manya_core import BASE_DIR, DATA_DIR, UY_TZ, read_json, strip_accents_lower
from manya_logging import configure_utf8_stdout

configure_utf8_stdout()

MEDIA_SUFFIX_RE = re.compile(
    r"\s+(?:-|–|—|\|)\s*(?:ovación|ovacion|referí|referi|el país|el pais|el observador|"
    r"montevideo portal|fútboluy|futboluy|la diaria|tenfield|espn|subrayado|padre y decano)\b.*$",
    re.IGNORECASE,
)


def _norm_title(txt: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", strip_accents_lower(txt))).strip()


def auditar_coherencia_editorial() -> tuple[bool, list[str]]:
    errors: list[str] = []
    req = ("live_status.json", "news_digest.json", "rival_intelligence.json", "historial_activo.json", "squad_2026.json")
    for fn in req:
        if not (DATA_DIR / fn).exists():
            errors.append(f"Archivo obligatorio no encontrado: {fn}")
    html_file = BASE_DIR / "index.html"
    if not html_file.exists():
        errors.append("Archivo obligatorio no encontrado: index.html")
    if errors:
        return False, errors

    live, digest, intel, h2h, squad = (read_json(DATA_DIR / fn, {}) for fn in req)
    html_txt = html_file.read_text(encoding="utf-8")

    for fn, obj in (("live_status.json", live), ("news_digest.json", digest), ("squad_2026.json", squad)):
        if str(obj.get("schema_version", "")) != "11.0":
            errors.append(f"{fn} debe declarar schema_version='11.0'")

    l_slug = (live.get("rival_activo_slug") or "").lower()
    if l_slug and (intel.get("rival_slug") or "").lower() != l_slug:
        errors.append(f"Desfase rival: live='{l_slug}' vs intel='{intel.get('rival_slug')}'")
    if l_slug and (h2h.get("rival_slug") or "").lower() != l_slug:
        errors.append(f"Desfase historial: live='{l_slug}' vs h2h='{h2h.get('rival_slug')}'")
    if len(intel.get("duelos_tacticos_1x1", [])) < 3:
        errors.append("rival_intelligence.json tiene menos de 3 duelos tácticos 1x1")

    pars = (digest.get("articulo_principal") or {}).get("parrafos", [])
    if len(pars) < 3:
        errors.append(f"news_digest.json tiene menos de 3 párrafos ({len(pars)})")
    cuerpo = json.dumps(digest, ensure_ascii=False).lower()
    for bad in ("como modelo de lenguaje", "como una ia", "no puedo generar", "párrafo 1:", "lorem ipsum", "antonio pacheco"):
        if bad in cuerpo:
            errors.append(f"news_digest.json contiene texto prohibido: '{bad}'")

    act_id = str((live.get("partido_activo") or {}).get("event_id", ""))
    tl_id = str(live.get("minuto_a_minuto_event_id", ""))
    if live.get("fase_partido") in ("EN_VIVO", "POST_PARTIDO") and act_id and tl_id and act_id != tl_id:
        errors.append(f"Minuto a minuto desfasado: {tl_id} != {act_id}")

    clima = live.get("clima_campeon_del_siglo") or {}
    if not isinstance(clima.get("pronostico_partido"), dict) or "weather_code" not in clima:
        errors.append("live_status.json: clima_campeon_del_siglo incompleto (v11.0)")

    noticias = digest.get("noticias_fuentes", [])
    if not noticias:
        errors.append("news_digest.json sin noticias_fuentes frescas")
    else:
        now_uy = datetime.now(UY_TZ)
        norms = []
        for idx, n in enumerate(noticias):
            if n.get("fecha_iso"):
                try:
                    n_dt = datetime.fromisoformat(n["fecha_iso"].replace("Z", "+00:00")).astimezone(UY_TZ)
                    if (now_uy - n_dt).days > 14:
                        errors.append(f"Noticia #{idx} desactualizada: {n.get('fecha')}")
                except Exception:
                    pass
            tit = (n.get("titulo") or "").strip()
            if any(ns in tit.lower() for ns in ("carnaval", "charles carrera", "noticias de uruguay y del mundo")):
                errors.append(f"Noticia #{idx} contiene ruido ajeno a Peñarol")
            if MEDIA_SUFFIX_RE.search(tit):
                errors.append(f"Noticia #{idx} conserva sufijo de medio: '{tit}'")
            norms.append(_norm_title(tit))
        for i in range(len(norms)):
            for j in range(i + 1, len(norms)):
                if difflib.SequenceMatcher(None, norms[i], norms[j]).ratio() >= 0.72:
                    errors.append(f"Duplicado difuso en noticias_fuentes [{i}] vs [{j}]")

    from manya_sports_press import ManyaSportsPressService
    cl, src = ManyaSportsPressService._clean_google_title_and_source("Peñarol goleó 3-0 a Cerro Largo y ganó la Tabla Anual - Ovación - EL PAÍS Uruguay", "Prensa")
    if "ovación" in cl.lower() or "el país" in cl.lower() or "Ovación" not in src:
        errors.append(f"Limpieza de sufijos falló: '{cl}' / '{src}'")

    rival_corto = intel.get("rival_corto", "")
    if rival_corto and rival_corto.lower() not in html_txt.lower():
        errors.append(f"index.html SSR no refleja al rival activo '{rival_corto}'")
    if "CRÓNICA COMPLETA DEL 1-1" in html_txt:
        errors.append("index.html contiene texto viejo 'CRÓNICA COMPLETA DEL 1-1'")
    m_last = re.search(r'<strong[^>]*id="hero-last-result"[^>]*>(.*?)</strong>([^<]*)', html_txt, re.DOTALL)
    if m_last and "DG" in m_last.group(1) and "DG" in m_last.group(2):
        errors.append("index.html SSR duplica DG en #hero-last-result")

    return not errors, errors


def auditar_temporalidad_no_hoy_juega() -> tuple[bool, list[str]]:
    errors: list[str] = []
    live = read_json(DATA_DIR / "live_status.json", {})
    if not live:
        return False, ["No existe data/live_status.json"]
    now_uy = datetime.now(UY_TZ)
    prox, act = live.get("proximo_partido") or {}, live.get("partido_activo") or {}
    f_iso = prox.get("fecha_iso", "")
    if f_iso:
        try:
            delta_days = (datetime.fromisoformat(f_iso.replace("Z", "+00:00")).astimezone(UY_TZ).date() - now_uy.date()).days
            if delta_days != 0:
                if prox.get("es_hoy") is True:
                    errors.append(f"proximo_partido.es_hoy=True con delta_days={delta_days}")
                if live.get("fase_partido") != "EN_VIVO" and act.get("es_hoy") is True:
                    errors.append("partido_activo.es_hoy=True en día sin partido")
                for lbl, txt in (("live_status.json", json.dumps(live, ensure_ascii=False).lower()), ("news_digest.json", (DATA_DIR / "news_digest.json").read_text(encoding="utf-8").lower() if (DATA_DIR / "news_digest.json").exists() else "")):
                    if any(p in txt for p in ("¡hoy juega", "hoy juega peñarol", "hoy juega el manya")):
                        errors.append(f"{lbl} contiene 'Hoy juega' con delta_days={delta_days}")
        except Exception as e:
            errors.append(f"Error parseando fecha_iso: {e}")
    return not errors, errors


def auditar_fotos_e_instagram_feed() -> tuple[bool, list[str]]:
    errors: list[str] = []
    for fn in ("instagram_feed.json", "influencers_feed.json", "galleries.json", "tatuajes_manya.json"):
        fp = DATA_DIR / fn
        if not fp.exists():
            errors.append(f"Falta data/{fn}")
            continue
        items = read_json(fp, [])
        raw = json.dumps(items, ensure_ascii=False).lower()
        if "1891_liverpool_penarol_2026" in raw:
            errors.append(f"data/{fn} referencia fotos obsoletas de Liverpool 18/10/2026")
        if fn == "galleries.json" and any((it.get("id") or "").startswith("tattoo_") for it in items):
            errors.append("data/galleries.json duplica tarjetas de tatuajes")
        if fn == "tatuajes_manya.json" and "12 estrellas" in raw:
            errors.append("data/tatuajes_manya.json contiene error factual '12 estrellas'")
        for it in items:
            img = it.get("imagen_webp") or it.get("imagen_jpg") or ""
            if img:
                p = BASE_DIR / img.lstrip("/")
                if not p.exists() or p.stat().st_size == 0:
                    errors.append(f"data/{fn}: imagen inexistente o vacía '{img}'")
    return not errors, errors


def auditar_coherencia_editorial_completa() -> tuple[bool, list[str]]:
    errs: list[str] = []
    for name, fn in (("Editorial y Prensa", auditar_coherencia_editorial), ("Temporalidad", auditar_temporalidad_no_hoy_juega), ("Fotografía", auditar_fotos_e_instagram_feed)):
        ok, e = fn()
        if not ok:
            errs.extend(f"[{name}] {x}" for x in e)
    return not errs, errs


if __name__ == "__main__":
    ok, errs = auditar_coherencia_editorial_completa()
    if ok:
        print("[PASS] Coherencia Editorial, Temporal, Prensa Difusa y Fotográfica v11.0 100% Verificada.")
        sys.exit(0)
    print(f"[FAIL] {len(errs)} incoherencias:\n" + "\n".join(f"  • {e}" for e in errs))
    sys.exit(1)
