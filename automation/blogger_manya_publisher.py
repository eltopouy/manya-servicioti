# -*- coding: utf-8 -*-
"""Unified XSS-safe Blogger API v3 publisher & static-page synchronizer for Manya ServicioTI."""

import html
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from manya_anti_collision import CentralAutomationLock, ManyaBloggerCatalog, ScheduleSafety
from manya_core import BASE_DIR, DATA_DIR, UY_TZ, read_json, write_json
from manya_logging import get_manya_logger

logger = get_manya_logger("ManyaBloggerPublisher")
SCRATCH_DIR = BASE_DIR.parent
TOKEN_PATH = SCRATCH_DIR / "seo_blogger_automation" / "token.json"
BLOG_ID = "8220787747664379807"
EXISTING_POST_ID = "5624313100287295662"
SCOPES = ["https://www.googleapis.com/auth/blogger"]
HISTORIC_PAGE_TITLE = "Peñarol: Archivo Histórico de Análisis Tácticos, Crónicas e Historial de Partidos | Manya ServicioTI"
PREVIA_PAGE_TITLE = "Peñarol: Próximo Partido, Radiografía Táctica y Cobertura Oficial | Manya ServicioTI"


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def get_blogger_service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    return build("blogger", "v3", credentials=creds)


def _cdn_url(rel_path: str, fallback: str) -> str:
    clean = (rel_path or "").lstrip("/")
    if clean.startswith(("http://", "https://")):
        return clean
    if clean and (BASE_DIR / clean).exists():
        return f"https://cdn.jsdelivr.net/gh/eltopouy/manya-servicioti@main/{clean}"
    return fallback


def build_article_html(digest: Dict[str, Any], live: Dict[str, Any], title: str) -> str:
    """Builds XSS-escaped HTML + JSON-LD article body for Blogger posts."""
    art = digest.get("articulo_principal") or {}
    seo_desc = digest.get("bajada_seo") or "Actualidad del Club Atlético Peñarol en Manya ServicioTI."
    claves = digest.get("claves_60_segundos") or []
    parrafos = art.get("parrafos") or []
    faqs = digest.get("preguntas_frecuentes") or art.get("preguntas_frecuentes") or []
    prox = live.get("proximo_partido") or {}
    act = live.get("partido_activo") or {}

    hero_img = _cdn_url(
        (digest.get("portada_visual") or {}).get("imagen_webp", ""),
        "https://cdn.jsdelivr.net/gh/eltopouy/manya-servicioti@main/assets/ig/manya_previa_balon_estadio.webp",
    )
    second_img = "https://cdn.jsdelivr.net/gh/eltopouy/manya-servicioti@main/assets/ig/manya_hinchada_fiesta_aurinegra.webp"

    claves_html = "".join(
        f'<div style="background:#18181b;border:1px solid #3f3f46;border-left:4px solid #ffd100;padding:12px 14px;border-radius:8px;">'
        f'<div style="font-weight:800;color:#ffd100;font-size:14px;margin-bottom:4px;">{_esc(c.get("icono", "⚽"))} {_esc(c.get("titulo", ""))}</div>'
        f'<div style="color:#e4e4e7;font-size:13.5px;line-height:1.5;">{_esc(c.get("detalle", ""))}</div></div>'
        for c in claves
    )
    parrafos_html = "".join(f"<p>{_esc(p)}</p>" for p in parrafos)
    faqs_html = "".join(
        f'<details style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:12px 16px;margin-bottom:10px;">'
        f'<summary style="font-weight:700;color:#0f172a;cursor:pointer;">{_esc(f.get("q", ""))}</summary>'
        f'<p style="margin:8px 0 0;color:#334155;font-size:14.5px;">{_esc(f.get("a", ""))}</p></details>'
        for f in faqs
    )

    match_hdr = ""
    if act.get("nombre"):
        loc, vis = act.get("local") or {}, act.get("visitante") or {}
        match_hdr = (
            f'<div style="background:#111827;border:1px solid #eab308;padding:16px 20px;border-radius:12px;margin-bottom:20px;color:#f9fafb;text-align:center;">'
            f'<div style="font-size:12px;font-weight:800;color:#facc15;text-transform:uppercase;margin-bottom:8px;">⚽ Cobertura Oficial • {_esc(live.get("fase_partido", "PREVIA"))}</div>'
            f'<strong style="font-size:18px;color:#fff;">{_esc(loc.get("nombre", "Local"))} {_esc(loc.get("goles", "-"))} - {_esc(vis.get("goles", "-"))} {_esc(vis.get("nombre", "Visitante"))}</strong>'
            f'<div style="font-size:13px;color:#d1d5db;margin-top:6px;">📍 {_esc(act.get("estadio", "Estadio Campeón del Siglo"))} | 📺 {_esc(act.get("tv", "VTV Plus / Disney+"))}</div></div>'
        )

    now_iso = datetime.now(UY_TZ).strftime("%Y-%m-%dT%H:%M:%S-03:00")
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "SportsTeam", "@id": "https://manya.servicioti.com.uy/#penarol", "name": "Club Atlético Peñarol", "foundingDate": "1891-09-28", "sport": "Soccer", "url": "https://manya.servicioti.com.uy/"},
            {"@type": "NewsArticle", "headline": title[:110], "description": seo_desc, "image": [hero_img, second_img], "datePublished": now_iso, "dateModified": now_iso, "author": {"@type": "Person", "name": "Andrés Franchi Ugartemendía", "url": "https://www.servicioti.com.uy/"}, "about": {"@id": "https://manya.servicioti.com.uy/#penarol"}},
            {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f.get("q", ""), "acceptedAnswer": {"@type": "Answer", "text": f.get("a", "")}} for f in faqs]},
        ],
    }
    safe_json_ld = (
        json.dumps(graph, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    return (
        f'<div class="sti-bajada-seo" role="doc-abstract" style="background:linear-gradient(135deg,#fefce8,#fef08a);border-left:4px solid #ca8a04;padding:12px 16px;border-radius:0 10px 10px 0;margin-bottom:18px;font-size:14.5px;color:#0f172a;">'
        f'<strong>Síntesis ServicioTI:</strong> {_esc(seo_desc)}</div>'
        f'<div style="font-family:system-ui,-apple-system,sans-serif;color:#1e293b;line-height:1.72;max-width:880px;margin:0 auto;">'
        f'{match_hdr}'
        f'<div style="background:linear-gradient(135deg,#09090b,#18181b);border:2px solid #ffd100;color:#fff;padding:24px;border-radius:14px;margin-bottom:22px;">'
        f'<h2 style="margin:0 0 8px;color:#fff;font-size:23px;">{_esc(art.get("subtitulo") or title)}</h2>'
        f'<p style="margin:0 0 16px;color:#d4d4d8;font-size:14.5px;">Compromiso oficial: <strong>{_esc((prox.get("local") or {}).get("nombre", "Peñarol"))} vs {_esc((prox.get("visitante") or {}).get("nombre", "Rival"))}</strong> ({_esc(prox.get("fecha_legible", ""))}) en {_esc(prox.get("estadio", "Estadio Campeón del Siglo"))}.</p>'
        f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin-bottom:16px;">{claves_html}</div>'
        f'<a href="https://manya.servicioti.com.uy/" rel="noopener noreferrer" style="display:inline-block;background:#ffd100;color:#09090b;font-weight:800;padding:10px 18px;border-radius:8px;text-decoration:none;font-size:14px;">⚡ Abrir Radar en Vivo en manya.servicioti.com.uy →</a></div>'
        f'<figure style="margin:0 0 20px;text-align:center;"><img src="{_esc(hero_img)}" alt="{_esc(title)}" width="1280" height="720" loading="eager" style="width:100%;height:auto;border-radius:12px;" /></figure>'
        f'{parrafos_html}'
        f'<figure style="margin:20px 0;text-align:center;"><img src="{_esc(second_img)}" alt="Hinchada del Club Atlético Peñarol" width="1280" height="720" loading="lazy" style="width:100%;height:auto;border-radius:12px;" /></figure>'
        f'<h2 style="font-size:19px;color:#0f172a;border-bottom:2px solid #fde047;padding-bottom:6px;margin-top:26px;">❓ Preguntas Frecuentes</h2>{faqs_html}'
        f'</div><script type="application/ld+json">{safe_json_ld}</script>'
    )


def build_historic_page_html(digest: Dict[str, Any], live: Dict[str, Any]) -> str:
    """Builds XSS-escaped HTML for the permanent historical archive static page in Blogger."""
    now_str = datetime.now(UY_TZ).strftime("%d/%m/%Y %H:%M hs UY")
    recientes = "".join(
        f'<div style="background:#18181d;border-left:4px solid #ffd100;border-radius:8px;padding:12px 16px;margin-bottom:8px;">'
        f'<strong style="color:#fff;">{_esc((m.get("local") or {}).get("nombre", "Local"))} {_esc((m.get("local") or {}).get("goles", "-"))} - {_esc((m.get("visitante") or {}).get("goles", "-"))} {_esc((m.get("visitante") or {}).get("nombre", "Visitante"))}</strong>'
        f'<div style="font-size:12px;color:#a1a1aa;">{_esc(m.get("torneo", ""))} • {_esc(m.get("fecha_legible", ""))} • {_esc(m.get("estadio", ""))}</div></div>'
        for m in (live.get("ultimos_resultados") or [])[:6]
    )
    seen, h_rows = set(), []
    for fp in [DATA_DIR / "historial_activo.json", *sorted(DATA_DIR.glob("historial_*.json"))]:
        if not fp.exists():
            continue
        doc = read_json(fp, {})
        res = doc.get("resumen") or {}
        slug = doc.get("rival_slug") or fp.stem.replace("historial_", "")
        if not slug or slug in seen or not res.get("partidos_jugados"):
            continue
        seen.add(slug)
        h_rows.append(
            f'<tr><td style="padding:8px;color:#fff;font-weight:700;">{_esc(doc.get("rival_oficial") or doc.get("rival"))}</td>'
            f'<td style="padding:8px;text-align:center;">{_esc(res.get("partidos_jugados", 0))}</td>'
            f'<td style="padding:8px;text-align:center;color:#ffd100;font-weight:800;">{_esc(res.get("ganados_penarol", 0))}</td>'
            f'<td style="padding:8px;text-align:center;">{_esc(res.get("empatados", 0))}</td>'
            f'<td style="padding:8px;text-align:center;color:#ef4444;">{_esc(res.get("perdidos_penarol", 0))}</td>'
            f'<td style="padding:8px;text-align:center;color:#ffd100;">{_esc(res.get("goles_penarol", 0))}-{_esc(res.get("goles_rival", 0))}</td>'
            f'<td style="padding:8px;text-align:center;color:#22c55e;">{_esc(res.get("efectividad_pct", "0%"))}</td></tr>'
        )
    return (
        f'<div style="font-family:system-ui,sans-serif;color:#fff;background:#09090b;padding:24px;border-radius:14px;border:2px solid #ffd100;max-width:980px;margin:0 auto;">'
        f'<h1 style="color:#ffd100;margin:0 0 8px;">★ CLUB ATLÉTICO PEÑAROL: ARCHIVO HISTÓRICO ({_esc(now_str)})</h1>'
        f'<p style="color:#d4d4d8;">{_esc(digest.get("titular_dia", "Actualidad Oficial Peñarol"))}</p>'
        f'<h2 style="color:#ffd100;border-bottom:2px solid #ffd100;padding-bottom:6px;">📰 Últimos Resultados Oficiales</h2>{recientes}'
        f'<h2 style="color:#ffd100;border-bottom:2px solid #ffd100;padding-bottom:6px;margin-top:24px;">📊 Historiales 1891 BD</h2>'
        f'<table style="width:100%;border-collapse:collapse;font-size:13px;background:#121216;">'
        f'<thead><tr style="color:#ffd100;border-bottom:2px solid #ffd100;"><th>Rival</th><th>PJ</th><th>PG</th><th>PE</th><th>PP</th><th>Goles</th><th>Efect.</th></tr></thead>'
        f'<tbody>{"".join(h_rows)}</tbody></table></div>'
    )


def publish_manya_article_to_blogger(post_type: str = "NOTICIA_DIARIA", match_id: str = "") -> Optional[str]:
    is_safe, msg_safe = ScheduleSafety.is_safe_to_publish()
    if not is_safe:
        logger.warning(f"[Blogger] {msg_safe}")
        return None
    can_pub, msg_can = ManyaBloggerCatalog.can_publish(post_type=post_type, match_id=match_id)
    if not can_pub:
        logger.info(f"[Blogger] [SKIP] {msg_can}")
        return None
    if not TOKEN_PATH.exists():
        logger.info("[Blogger] Sin token OAuth disponible; omitiendo publicación remota.")
        return None

    digest = read_json(DATA_DIR / "news_digest.json", {})
    live = read_json(DATA_DIR / "live_status.json", {})
    if not digest:
        return None

    art = digest.get("articulo_principal") or {}
    tit_base = art.get("titulo") or digest.get("titular_dia") or "Actualidad de Peñarol"
    prefix_map = {"PREVIA": "[Peñarol en Vivo - La Previa]", "CRONICA": "[Peñarol en Vivo - Crónica]"}
    title = f"{prefix_map.get(post_type, '[Peñarol en Vivo]')} {tit_base}"
    content_html = build_article_html(digest, live, title)
    labels = ["Peñarol", "Club Atlético Peñarol", "Fútbol Uruguayo", "Deportes Uruguay", "ServicioTI"]

    with CentralAutomationLock.acquire("blogger_api", timeout_sec=90):
        try:
            service = get_blogger_service()
            existing = service.posts().list(blogId=BLOG_ID, maxResults=10).execute().get("items", [])
            target = next((p for p in existing if "[Peñarol en Vivo - La Previa]" in (p.get("title") or "")), None) if post_type == "PREVIA" else None
            if target:
                res = service.posts().patch(blogId=BLOG_ID, postId=target["id"], body={"title": title, "content": content_html, "labels": labels}).execute()
            else:
                res = service.posts().insert(blogId=BLOG_ID, body={"title": title, "content": content_html, "labels": labels}).execute()
            post_url, post_id = res.get("url"), res.get("id")
            ManyaBloggerCatalog.register_post(
                post_type=post_type, match_id=match_id, match_title=(live.get("partido_activo") or {}).get("nombre", tit_base),
                blogger_post_id=post_id, blogger_url=post_url, title=title,
                word_count=sum(len(p.split()) for p in (art.get("parrafos") or [])),
            )
            digest["blogger_post_url"] = post_url
            write_json(DATA_DIR / "news_digest.json", digest)
            logger.info(f"[Blogger] ✓ Publicado ({post_type}): {post_url}")
            return post_url
        except Exception as e:
            logger.error(f"[Blogger] Error publicando: {e}")
            return None


def sincronizar_pagina_blogger() -> str:
    state_file = DATA_DIR / "blogger_pagina_historica.json"
    if not TOKEN_PATH.exists():
        return read_json(state_file, {}).get("url") or "https://www.servicioti.com.uy/p/penarol-archivo-historico-de-analisis.html"
    service = get_blogger_service()
    html_content = build_historic_page_html(read_json(DATA_DIR / "news_digest.json", {}), read_json(DATA_DIR / "live_status.json", {}))
    page_id = read_json(state_file, {}).get("page_id")
    if not page_id:
        for p in service.pages().list(blogId=BLOG_ID).execute().get("items", []):
            t = p.get("title", "").lower()
            if "peñarol" in t and "archivo" in t:
                page_id = p.get("id")
                break
    res = (
        service.pages().patch(blogId=BLOG_ID, pageId=page_id, body={"title": HISTORIC_PAGE_TITLE, "content": html_content}).execute()
        if page_id
        else service.pages().insert(blogId=BLOG_ID, body={"title": HISTORIC_PAGE_TITLE, "content": html_content}).execute()
    )
    write_json(state_file, {"page_id": res.get("id"), "title": HISTORIC_PAGE_TITLE, "url": res.get("url", ""), "actualizado_el": datetime.now(UY_TZ).isoformat()})
    return res.get("url", "")


def ejecutar_cierre_historico(post_id: str) -> bool:
    if not TOKEN_PATH.exists():
        return False
    live = read_json(DATA_DIR / "live_status.json", {})
    digest = read_json(DATA_DIR / "news_digest.json", {})
    partido = live.get("ultimo_partido") or live.get("partido_activo") or {}
    loc, vis = partido.get("local") or {}, partido.get("visitante") or {}
    marcador = f"{loc.get('nombre', 'Peñarol')} {loc.get('goles', '0')} - {vis.get('goles', '0')} {vis.get('nombre', 'Rival')}"
    title = f"[Finalizado] {marcador}: Crónica Oficial y Balance en la Tabla Anual"
    service = get_blogger_service()
    service.posts().patch(
        blogId=BLOG_ID, postId=post_id,
        body={"title": title, "content": build_article_html(digest, live, title), "labels": ["Club Atlético Peñarol", "Crónica", "Histórico", "Peñarol", "ServicioTI"]},
    ).execute()
    db_p = DATA_DIR / "manya_blogger_catalog.db"
    if db_p.exists():
        with sqlite3.connect(str(db_p)) as conn:
            conn.execute("UPDATE manya_posts SET title = ?, status = 'FINALIZADO_HISTORICO' WHERE blogger_post_id = ?", (title, post_id))
    return True


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--close":
        sys.exit(0 if ejecutar_cierre_historico(sys.argv[2]) else 1)
    print("Publicado:", publish_manya_article_to_blogger(post_type="NOTICIA_DIARIA"))
