# -*- coding: utf-8 -*-
"""Incremental high-speed 1891 BD photo & ephemerides extractor (v11.0)."""

import io
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import lru_cache
from typing import Any, Dict, List, Optional

from manya_core import (
    BASE_DIR,
    DATA_DIR,
    ManyaHttp,
    UY_TZ,
    read_json,
    strip_accents_lower,
    write_json,
)
from manya_logging import get_manya_logger

logger = get_manya_logger("Manya1891Extractor")
ASSETS_GALLERY_DIR = BASE_DIR / "assets" / "gallery"
ASSETS_GALLERY_DIR.mkdir(parents=True, exist_ok=True)
_SLUG_RE = re.compile(r"[^a-z0-9]+")

MESES_ES = (
    "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
)


@lru_cache(maxsize=4)
def _cached_overlay(target_w: int, target_h: int) -> Any:
    """Builds the 16:9 bottom vignette + gold accent strip once (50x faster than per-row draw.line)."""
    from PIL import Image, ImageDraw
    strip = Image.new("RGBA", (1, target_h), (0, 0, 0, 0))
    px = strip.load()
    start_y = int(target_h * 0.72)
    span = max(1, target_h - start_y)
    for y in range(start_y, target_h):
        px[0, y] = (9, 9, 11, int(((y - start_y) / span) * 120))
    overlay = strip.resize((target_w, target_h), Image.Resampling.NEAREST)
    ImageDraw.Draw(overlay).rectangle([(0, target_h - 5), (target_w, target_h)], fill=(255, 209, 0, 235))
    return overlay


def aplicar_marca_visual_aurinegra(im_source: Any, target_w: int = 1280, target_h: int = 720) -> Any:
    from PIL import Image, ImageEnhance
    im = im_source.convert("RGB")
    src_w, src_h = im.size
    target_ratio = target_w / target_h
    if (src_w / src_h) > target_ratio:
        crop_w, crop_h = int(src_h * target_ratio), src_h
        left, top = (src_w - crop_w) // 2, 0
    else:
        crop_w, crop_h = src_w, int(src_w / target_ratio)
        left, top = 0, max(0, (src_h - crop_h) // 3)
    base = im.crop((left, top, left + crop_w, top + crop_h)).resize((target_w, target_h), Image.Resampling.LANCZOS)
    base = ImageEnhance.Sharpness(ImageEnhance.Color(ImageEnhance.Contrast(base).enhance(1.06)).enhance(1.08)).enhance(1.05)
    return Image.alpha_composite(base.convert("RGBA"), _cached_overlay(target_w, target_h)).convert("RGB")


def _slugify(txt: str) -> str:
    return _SLUG_RE.sub("_", strip_accents_lower(txt)).strip("_")


def _ensure_photo_on_disk(id_p: Any, p_num: int, item_id: str) -> bool:
    """Fast-path: skips download/re-encode if both .webp and .jpg already exist cleanly on disk."""
    webp_p = ASSETS_GALLERY_DIR / f"{item_id}.webp"
    jpg_p = ASSETS_GALLERY_DIR / f"{item_id}.jpg"
    if webp_p.exists() and jpg_p.exists() and webp_p.stat().st_size > 0 and jpg_p.stat().st_size > 0:
        return True
    raw = ManyaHttp.request_bytes(f"https://1891.uy/img/partidos/{id_p}/{p_num}.jpg", timeout=10, retries=2)
    if not raw or len(raw) < 12000:
        return False
    from PIL import Image
    im_branded = aplicar_marca_visual_aurinegra(Image.open(io.BytesIO(raw)))
    im_branded.save(webp_p, "WEBP", quality=86, method=4)
    im_branded.save(jpg_p, "JPEG", quality=86, optimize=True)
    return True


def procesar_fotografias_partidos_1891(fresh_ttl: Optional[int] = None) -> List[Dict[str, Any]]:
    for old_f in ASSETS_GALLERY_DIR.glob("1891_liverpool_penarol_2026_*"):
        old_f.unlink(missing_ok=True)

    now_uy = datetime.now(UY_TZ)
    res = ManyaHttp.call_1891_mcp("find_matches", {"yearFrom": now_uy.year, "yearTo": now_uy.year, "limit": 8}, cache_key=f"1891_photos_matches_{now_uy.year}", fresh_ttl=fresh_ttl)
    recent = (res or {}).get("data", {}).get("results", [])
    pts = (read_json(DATA_DIR / "live_status.json", {}).get("resumen_temporada") or {}).get("penarol_anual_pts")
    pts_tag = f" ({pts} pts)" if pts else ""

    selected = [
        m for m in recent
        if m.get("id_p") and not ("liverpool" in (m.get("rival") or "").lower() and (m.get("fecha") or "")[:10] == "2026-10-18")
    ][:4]

    angles = ("Acción oficial en cancha", "Postales del plantel y festejo aurinegro", "Secuencia de juego en tiempo reglamentario")
    galeria_1891: List[Dict[str, Any]] = []

    def _process_match(idx_m):
        m_idx, m = idx_m
        id_p, rival = m["id_p"], m.get("rival", "Rival")
        gp, gr = m.get("goles_p", 0), m.get("goles_r", 0)
        estadio = m.get("estadio") or "Estadio Oficial"
        torneo = m.get("nombre_camp") or m.get("nombre_camp2") or "Campeonato Uruguayo"
        fase, goles_txt, obs = m.get("fase") or "", m.get("text") or "", m.get("obs") or ""
        f_iso = (m.get("fecha") or "")[:10]
        try:
            f_leg = datetime.strptime(f_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
        except Exception:
            f_leg = f_iso
        marcador = f"Peñarol {gp} - {gr} {rival}" if m.get("local", "L") == "L" else f"{rival} {gr} - {gp} Peñarol"
        max_photos = 3 if m_idx == 0 else 1
        out = []
        for p_num in (1, 2, 3, 4):
            if len(out) >= max_photos:
                break
            item_id = f"1891_{_slugify(rival)}_{id_p}_{p_num:02d}"
            try:
                if not _ensure_photo_on_disk(id_p, p_num, item_id):
                    continue
                ep_parts = [f"{marcador} en {estadio} ({torneo}" + (f" • {fase}" if fase else "") + ")."]
                if goles_txt:
                    ep_parts.append(f"Goles: {goles_txt}.")
                if obs and not out:
                    ep_parts.append(obs + ".")
                ep = " ".join(ep_parts)
                out.append({
                    "id": item_id,
                    "titulo": f"{marcador} ({f_leg})" + (f" — {angles[len(out) % len(angles)]}" if out else ""),
                    "partido": marcador, "estadio": estadio, "torneo": f"{torneo} ({fase})" if fase else torneo,
                    "fecha": f_leg, "epigrafe": ep, "descripcion": ep,
                    "fuente": "1891 BD — Comisión de Historia y Patrimonio de Peñarol",
                    "cuenta": "1891.uy", "categoria": "partidos 1891",
                    "url_post": f"https://1891.uy/partidos/{id_p}",
                    "imagen_webp": f"assets/gallery/{item_id}.webp", "imagen_jpg": f"assets/gallery/{item_id}.jpg",
                    "width": 1280, "height": 720,
                })
            except Exception:
                continue
        return out

    with ThreadPoolExecutor(max_workers=4) as ex:
        for chunk in ex.map(_process_match, enumerate(selected)):
            galeria_1891.extend(chunk)

    hoy = now_uy.strftime("%d/%m/%Y")
    curated = [
        {"id": "galeria_actualidad_aguirre", "titulo": "Diego Aguirre: Liderazgo, mística y conquista de la Tabla Anual 2026", "descripcion": f"La Fiera guió a Peñarol al primer puesto acumulado de la temporada{pts_tag} y a la Gran Final del Uruguayo.", "cuenta": "@oficialcap", "categoria": "los-aromos", "fecha": hoy, "url_post": "https://www.instagram.com/oficialcap/", "imagen_webp": "assets/gallery/galeria_actualidad_aguirre.webp", "imagen_jpg": "assets/gallery/galeria_actualidad_aguirre.jpg"},
        {"id": "galeria_partidos_leo_fernandez", "titulo": "Leonardo Fernández: El 10 y eje creativo rumbo a las Finales del Uruguayo", "descripcion": "Pelota quieta determinante, liderazgo futbolístico y el desequilibrio clave de Peñarol.", "cuenta": "@oficialcap", "categoria": "partidos", "fecha": hoy, "url_post": "https://www.instagram.com/oficialcap/", "imagen_webp": "assets/gallery/galeria_noticias_9.webp", "imagen_jpg": "assets/gallery/galeria_noticias_9.jpg"},
        {"id": "galeria_los_aromos_entrenamiento", "titulo": "Intensidad táctica en Los Aromos: Peñarol ya palpita la Gran Final", "descripcion": "Trabajos de presión alta, definición y pelota parada en el Complejo Washington Cataldi.", "cuenta": "@oficialcap", "categoria": "los-aromos", "fecha": hoy, "url_post": "https://www.instagram.com/oficialcap/", "imagen_webp": "assets/gallery/galeria_noticias_8.webp", "imagen_jpg": "assets/gallery/galeria_noticias_8.jpg"},
        {"id": "galeria_hinchada_fiesta", "titulo": "La Fiesta Aurinegra en el Campeón del Siglo: Aliento que empuja al título", "descripcion": "Humo amarillo y negro, tribunas colmadas y recibimiento histórico en Ruta 102.", "cuenta": "@padreydecanocom", "categoria": "hinchada", "fecha": hoy, "url_post": "https://www.instagram.com/padreydecanocom/", "imagen_webp": "assets/ig/manya_hinchada_fiesta_aurinegra.webp", "imagen_jpg": "assets/ig/manya_hinchada_fiesta_aurinegra.jpg"},
        {"id": "galeria_los_aromos_britos", "titulo": "Seguridad en el arco carbonero: Preparación de arqueros en Los Aromos", "descripcion": "Washington Aguerre y Sebastián Britos intensifican trabajos específicos para las finales.", "cuenta": "@padreydecanocom", "categoria": "los-aromos", "fecha": hoy, "url_post": "https://www.instagram.com/padreydecanocom/", "imagen_webp": "assets/gallery/galeria_los-aromos_britos.webp", "imagen_jpg": "assets/gallery/galeria_los-aromos_britos.jpg"},
        {"id": "galeria_institucional_manto", "titulo": "El Manto Sagrado de 1891: La camiseta aurinegra lista en el vestuario", "descripcion": "Tradición, historia y orgullo ferroviario en los bastones oro y carbón.", "cuenta": "@oficialcap", "categoria": "noticias", "fecha": hoy, "url_post": "https://www.instagram.com/oficialcap/", "imagen_webp": "assets/ig/manya_camiseta_aurinegra_vestuario.webp", "imagen_jpg": "assets/ig/manya_camiseta_aurinegra_vestuario.jpg"},
        {"id": "1891_clasicos_ganadores", "titulo": "Archivo Histórico 1891 BD: Los máximos ganadores clásicos del Decano", "descripcion": "Infografía certificada por la Comisión de Historia y Patrimonio CAP.", "cuenta": "1891.uy", "categoria": "partidos 1891", "fecha": "Archivo 1891", "url_post": "https://1891.uy/", "imagen_webp": "assets/gallery/1891_clasicos_ganadores.webp", "imagen_jpg": "assets/gallery/1891_clasicos_ganadores.jpg"},
        {"id": "1891_goleadores_historicos", "titulo": "Archivo Histórico 1891 BD: Los máximos artilleros de la historia carbonera", "descripcion": "Fernando Morena (350 goles), Alberto Spencer y las leyendas del Campeón del Siglo XX.", "cuenta": "1891.uy", "categoria": "partidos 1891", "fecha": "Archivo 1891", "url_post": "https://1891.uy/", "imagen_webp": "assets/gallery/1891_goleadores_historicos.webp", "imagen_jpg": "assets/gallery/1891_goleadores_historicos.jpg"},
    ]

    final_gallery, seen = [], set()
    for it in galeria_1891 + curated:
        wp = BASE_DIR / it["imagen_webp"]
        if wp.exists() and wp.stat().st_size > 0 and it["imagen_webp"] not in seen:
            seen.add(it["imagen_webp"])
            final_gallery.append(it)

    write_json(DATA_DIR / "galleries.json", final_gallery)
    write_json(DATA_DIR / "instagram_feed.json", [
        {"id": it["id"], "titulo": it["titulo"], "caption": it["descripcion"], "cuenta": it["cuenta"], "categoria": it["categoria"], "fecha": it.get("fecha", hoy), "url_post": it["url_post"], "imagen_webp": it["imagen_webp"], "imagen_jpg": it["imagen_jpg"]}
        for it in final_gallery[:8]
    ])
    logger.info(f"✓ galleries.json ({len(final_gallery)}) e instagram_feed.json sincronizados.")
    return final_gallery


def extraer_efemerides_hoy(fresh_ttl: Optional[int] = None) -> Dict[str, Any]:
    now = datetime.now(UY_TZ)
    mm_dd = now.strftime("%m-%d")
    dia_mes = f"{now.day} de {MESES_ES[now.month]}"
    overview = ManyaHttp.call_1891_mcp("get_home_overview", cache_key=f"1891_home_overview_{mm_dd}", fresh_ttl=fresh_ttl) or {}
    matches_raw = overview.get("data", {}).get("sameDayMatches", [])
    birthdays_raw = overview.get("data", {}).get("sameDayBirthdays", [])
    if not matches_raw:
        matches_raw = (ManyaHttp.call_1891_mcp("on_this_day", {"date": mm_dd}, cache_key=f"1891_on_this_day_{mm_dd}", fresh_ttl=fresh_ttl) or {}).get("data", {}).get("matches", [])

    matches_clean = [
        {
            "fecha": (m.get("fecha") or "")[:10], "ano": (m.get("fecha") or "")[:4], "rival": m.get("rival"),
            "goles_penarol": m.get("goles_p"), "goles_rival": m.get("goles_r"),
            "resultado": f"Peñarol {m.get('goles_p')} - {m.get('goles_r')} {m.get('rival')}",
            "torneo": m.get("nombre_camp") or m.get("nombre_camp2") or "Campeonato Uruguayo",
            "estadio": m.get("estadio") or "Estadio Centenario", "goles_detalle": m.get("text", ""),
        }
        for m in matches_raw
    ]
    seen_b, birthdays_clean = set(), []
    for b in birthdays_raw:
        nom = b.get("nombre")
        if nom and nom not in seen_b:
            seen_b.add(nom)
            birthdays_clean.append({"nombre": nom, "fecha_nacimiento": b.get("fecha_nacimiento"), "partidos": b.get("cant_partidos"), "goles": b.get("cant_goles"), "titulos": b.get("cant_titulos", 0)})

    doc = {
        "fecha_consulta": now.strftime("%d/%m/%Y"), "dia_mes": dia_mes,
        "fuente": "1891 BD — Comisión de Historia y Patrimonio Histórico del Club Atlético Peñarol",
        "total_partidos_dia": len(matches_clean), "partidos_historicos": matches_clean[:8], "cumpleanos_glorias": birthdays_clean[:6],
    }
    write_json(DATA_DIR / "efemerides_hoy.json", doc)
    logger.info(f"✓ efemerides_hoy.json ({dia_mes}: {len(matches_clean)} partidos, {len(birthdays_clean)} natalicios).")
    return doc


if __name__ == "__main__":
    procesar_fotografias_partidos_1891()
    extraer_efemerides_hoy()
