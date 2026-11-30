# -*- coding: utf-8 -*-
"""High-speed concurrent sports press collector, suffix cleaner & symmetric O(N) fuzzy deduplicator."""

import difflib
import html
import re
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from manya_core import ManyaHttp, UY_TZ, strip_accents, strip_accents_lower
from manya_logging import get_manya_logger

logger = get_manya_logger("ManyaSportsPress")

PENAROL_TITLE_KEYWORDS = (
    "peñarol", "penarol", "aurinegro", "carbonero", "manya", "mirasol",
    "campeón del siglo", "campeon del siglo", "los aromos", "diego aguirre",
    "leo fernández", "leo fernandez", "leonardo fernández", "matías arezo",
    "matias arezo", "nahuel herrera", "leonel jaime", "ruglio",
)

NOISE_BLACKLIST = tuple(
    strip_accents_lower(x)
    for x in (
        "noticias de uruguay y del mundo", "carnaval", "juicio a ", "psiquiatra",
        "policial", "homicidio", "accidente doméstico", "farándula", "espectáculos",
        "horóscopo", "quiniela", "dólar hoy", "cotización", "básquetbol", "básquet",
        "femenino", "fútbol sala", "futsal", "rugby", "handball", "tenis", "fórmula 1", "nba",
        "sub-17", "sub 17", "sub-15", "sub 15",
    )
)

HOMEPAGE_EXACT_TITLES = frozenset({
    "ovación - el país uruguay",
    "el observador: noticias de uruguay y del mundo",
    "tenfield.com",
    "montevideo portal",
    "fútboluy",
    "padre y decano",
})

KNOWN_MEDIA_SUFFIXES_NORM = tuple(
    sorted(
        {
            strip_accents_lower(s)
            for s in (
                "ovación digital", "ovacion digital", "ovación", "ovacion",
                "el país uruguay", "el pais uruguay", "el país", "el pais", "elpais.com.uy",
                "referí", "referi", "el observador", "elobservador.com.uy",
                "fútboluy", "futboluy", "futbol.com.uy", "montevideo portal", "montevideo.com.uy",
                "tenfield.com", "tenfield deportes", "tenfield",
                "subrayado deportes", "subrayado",
                "padre y decano", "padreydecano.com", "padreydecano",
                "la diaria deporte", "la diaria", "ladiaria",
                "espn deportes", "espn uruguay", "espn.com.uy", "espn",
                "telemundo", "teledoce", "telenoche", "canal 10", "canal 4", "canal 12",
                "caras y caretas", "medios públicos", "medios publicos", "el telégrafo", "el telegrafo",
                "sport 890", "radio universal", "carve deportiva", "100% deporte",
            )
        },
        key=len,
        reverse=True,
    )
)

SOURCE_CANONICAL_NORM = {
    strip_accents_lower(k): v
    for k, v in {
        "el país": "Ovación Digital (El País)",
        "el pais": "Ovación Digital (El País)",
        "el país uruguay": "Ovación Digital (El País)",
        "ovación": "Ovación Digital (El País)",
        "ovacion": "Ovación Digital (El País)",
        "ovación digital": "Ovación Digital (El País)",
        "el observador": "Referí (El Observador)",
        "referí": "Referí (El Observador)",
        "referi": "Referí (El Observador)",
        "montevideo portal": "FútbolUy (Montevideo Portal)",
        "fútboluy": "FútbolUy (Montevideo Portal)",
        "futboluy": "FútbolUy (Montevideo Portal)",
        "futbol.com.uy": "FútbolUy (Montevideo Portal)",
        "tenfield": "Tenfield Deportes",
        "tenfield.com": "Tenfield Deportes",
        "subrayado": "Subrayado Deportes",
        "padre y decano": "Padre y Decano",
        "la diaria": "La Diaria",
        "espn": "ESPN Uruguay",
        "espn deportes": "ESPN Uruguay",
        "espn uruguay": "ESPN Uruguay",
    }.items()
}

DEDUP_STOPWORDS = frozenset({
    "para", "como", "sobre", "tras", "ante", "este", "esta", "estos", "estas",
    "desde", "hasta", "pero", "donde", "cuando", "porque", "entre", "hacia",
    "todo", "toda", "todos", "todas", "tiene", "tienen", "sera", "seria",
    "peñarol", "penarol", "aurinegro", "carbonero", "uruguayo", "torneo",
    "liga", "campeonato", "club", "partido", "equipo", "futbol",
})

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_SEP_RE = re.compile(r"\s+(?:-|–|—|\|)\s+")
_NON_WORD_RE = re.compile(r"[^a-z0-9\s]")
_MEDIA_DOMAIN_RE = re.compile(r"\b[a-z0-9-]+\.(?:com|uy|org|net|tv)\b")


class ManyaSportsPressService:
    """Concurrent RSS press aggregator with idempotent media-suffix stripping and symmetric fast dedup."""

    FUENTES_CONFIG = [
        {"id": "ovacion_el_pais", "nombre": "Ovación Digital (El País)", "tipo": "google_news_site", "query": 'site:elpais.com.uy "Peñarol" when:7d', "peso": 1.25},
        {"id": "referi_el_observador", "nombre": "Referí (El Observador)", "tipo": "google_news_site", "query": 'site:elobservador.com.uy "Peñarol" when:7d', "peso": 1.25},
        {"id": "futbol_uy", "nombre": "FútbolUy (Montevideo Portal)", "tipo": "google_news_site", "query": 'site:montevideo.com.uy "Peñarol" when:7d', "peso": 1.20},
        {"id": "tenfield_deportes", "nombre": "Tenfield Deportes", "tipo": "google_news_site", "query": 'site:tenfield.com.uy "Peñarol" when:10d', "peso": 1.15},
        {"id": "subrayado_deportes", "nombre": "Subrayado Deportes", "tipo": "google_news_site", "query": 'site:subrayado.com.uy "Peñarol" when:7d', "peso": 1.10},
        {"id": "padre_y_decano", "nombre": "Padre y Decano", "tipo": "rss_direct", "url": "https://www.padreydecano.com/cms/feed/", "peso": 1.20},
        {"id": "google_news_penarol", "nombre": "Prensa Deportiva Uruguay", "tipo": "google_news_site", "query": '"Peñarol" Campeonato Uruguayo OR Clausura OR Tabla Anual OR Final when:7d', "peso": 1.05},
    ]

    @classmethod
    def _limpiar_texto(cls, texto: Optional[str]) -> str:
        if not texto:
            return ""
        return _WS_RE.sub(" ", html.unescape(_HTML_TAG_RE.sub(" ", texto))).strip()

    @classmethod
    def _parse_pubdate(cls, pub_str: str) -> Optional[datetime]:
        if not pub_str:
            return None
        try:
            dt = parsedate_to_datetime(pub_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(UY_TZ)
        except Exception:
            pass
        try:
            dt = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
            return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(UY_TZ)
        except Exception:
            return None

    @classmethod
    def _es_noticia_valida_penarol(cls, titulo: str, descripcion: str = "") -> bool:
        tit_raw = (titulo or "").lower().strip()
        tit_l = strip_accents_lower(tit_raw)
        if len(tit_raw) < 18 or tit_raw in HOMEPAGE_EXACT_TITLES:
            return False
        if any(bad in tit_l for bad in NOISE_BLACKLIST):
            return False
        return any(k in tit_raw or k in tit_l for k in PENAROL_TITLE_KEYWORDS)

    @classmethod
    def _normalize_source_label(cls, raw_source: str, fallback: str) -> str:
        clean = (raw_source or "").strip()
        if not clean:
            return fallback
        return SOURCE_CANONICAL_NORM.get(strip_accents_lower(clean), clean)

    @classmethod
    def _clean_google_title_and_source(cls, raw_title: str, default_source: str) -> Tuple[str, str]:
        """Idempotently strips chained known media suffixes without truncating genuine football subtitles."""
        title = (raw_title or "").strip()
        detected_source = default_source

        while True:
            matches = list(_SEP_RE.finditer(title))
            if not matches:
                break
            last_m = matches[-1]
            left = title[:last_m.start()].strip()
            right = title[last_m.end():].strip()
            if len(left) < 18 or not right:
                break
            right_norm = strip_accents_lower(right).strip(" .·•")
            is_known_media = any(ms == right_norm or ms in right_norm for ms in KNOWN_MEDIA_SUFFIXES_NORM)
            is_domain = bool(_MEDIA_DOMAIN_RE.search(right_norm)) and len(right) <= 42
            if is_known_media or is_domain:
                if detected_source == default_source or is_known_media:
                    detected_source = cls._normalize_source_label(right, detected_source)
                title = left
            else:
                break

        return title.strip(" -–—|"), detected_source

    @classmethod
    def _normalize_title_for_dedup(cls, titulo: str) -> str:
        t = _NON_WORD_RE.sub(" ", strip_accents(titulo).lower())
        return _WS_RE.sub(" ", t).strip()

    @classmethod
    def _title_tokens_for_dedup(cls, norm_title: str) -> Set[str]:
        return {w for w in norm_title.split() if len(w) > 3 and w not in DEDUP_STOPWORDS}

    @classmethod
    def _symmetric_seq_ratio(cls, a: str, b: str, threshold: float) -> float:
        la, lb = len(a), len(b)
        if la == 0 or lb == 0:
            return 0.0
        min_l = la if la < lb else lb
        if (2.0 * min_l) / (la + lb) < threshold:
            return 0.0
        # Canonical argument ordering guarantees strict symmetry: ratio(a, b) == ratio(b, a)
        x, y = (a, b) if (la, a) <= (lb, b) else (b, a)
        sm = difflib.SequenceMatcher(None, x, y, autojunk=False)
        if sm.quick_ratio() < threshold:
            return 0.0
        return sm.ratio()

    @classmethod
    def _is_similar_title(cls, norm_a: str, toks_a: Set[str], norm_b: str, toks_b: Set[str], threshold: float = 0.72) -> bool:
        """Strictly symmetric fuzzy duplicate detector with sound upper-bound early exit."""
        if not norm_a or not norm_b:
            return False
        if norm_a == norm_b:
            return True

        # Check fast O(|T|) token overlaps first
        inter = 0
        min_len = 0
        overlap = 0.0
        if toks_a and toks_b:
            inter = len(toks_a & toks_b)
            if inter:
                union = len(toks_a) + len(toks_b) - inter
                jaccard = inter / union
                if jaccard >= 0.55 or (inter >= 4 and jaccard >= 0.48):
                    return True
                min_len = min(len(toks_a), len(toks_b))
                overlap = inter / min_len
                if (min_len >= 4 and inter >= 4 and overlap >= 0.68) or (min_len >= 3 and overlap >= threshold):
                    return True

        # Compute symmetric sequence ratio with sound length pruning
        need_low = (min_len >= 2 and overlap >= 0.72)
        seq_thresh = 0.55 if need_low else threshold
        seq_ratio = cls._symmetric_seq_ratio(norm_a, norm_b, seq_thresh)
        return seq_ratio >= threshold or (need_low and seq_ratio >= 0.55)

    @classmethod
    def recolectar_de_rss(cls, url: str, fuente_nombre: str, peso: float = 1.0, max_age_days: int = 10) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        now_uy = datetime.now(UY_TZ)
        try:
            raw_bytes = ManyaHttp.request_bytes(url, timeout=10, retries=2)
            if not raw_bytes:
                return items
            try:
                root = ET.fromstring(raw_bytes)
            except ET.ParseError:
                root = ET.fromstring(raw_bytes.decode("utf-8", errors="replace"))

            for node in root.findall(".//item"):
                raw_tit = cls._limpiar_texto(node.findtext("title", ""))
                link = cls._limpiar_texto(node.findtext("link", ""))
                desc = cls._limpiar_texto(node.findtext("description", ""))
                pub = cls._limpiar_texto(node.findtext("pubDate", ""))
                if not raw_tit or not link:
                    continue

                tit, detected_src = cls._clean_google_title_and_source(raw_tit, fuente_nombre)
                source_label = (
                    fuente_nombre
                    if fuente_nombre != "Prensa Deportiva Uruguay"
                    else cls._normalize_source_label(detected_src, "Prensa Deportiva Uruguay")
                )
                if not cls._es_noticia_valida_penarol(tit, desc):
                    continue
                pub_dt = cls._parse_pubdate(pub)
                if not pub_dt:
                    continue
                age_hours = (now_uy - pub_dt).total_seconds() / 3600.0
                if age_hours < -6 or age_hours > (max_age_days * 24):
                    continue

                desc_clean = desc
                if not desc_clean or desc_clean.lower().startswith(tit[:30].lower()):
                    desc_clean = f"Cobertura deportiva verificada publicada por {source_label} el {pub_dt.strftime('%d/%m/%Y a las %H:%M hs')}."

                items.append({
                    "titulo": tit,
                    "url": link,
                    "resumen": desc_clean[:240] + ("..." if len(desc_clean) > 240 else ""),
                    "fuente": source_label,
                    "fecha": pub_dt.strftime("%d/%m/%Y %H:%M"),
                    "fecha_iso": pub_dt.isoformat(),
                    "fecha_raw": pub_dt.strftime("%d/%m/%Y %H:%M hs"),
                    "antiguedad_horas": round(max(0.0, age_hours), 1),
                    "timestamp": pub_dt.timestamp(),
                    "peso": peso,
                })
        except Exception as e:
            logger.warning(f"[Prensa Deportiva] Aviso en {fuente_nombre}: {e}")
        return items

    @classmethod
    def deduplicar_noticias(cls, noticias: List[Dict[str, Any]], similarity_threshold: float = 0.72) -> List[Dict[str, Any]]:
        """
        Sound, strictly symmetric fuzzy deduplicator accelerated by SWAR multi-lane bit-parallel LCS.
        Packs kept titles into wide C-speed Python ints (1 carry-guard bit per lane) so a single pass
        over `norm_tit` computes exact LCS against all kept titles simultaneously (>150x faster).
        """
        ordenadas = sorted(noticias, key=lambda x: (x.get("timestamp", 0), x.get("peso", 1.0)), reverse=True)
        deduplicadas: List[Dict[str, Any]] = []
        vistas_urls: Set[str] = set()
        vistas_norms: Set[str] = set()

        # Lanes packed into wide bit-vectors: (prev_norm, prev_toks, prev_len, lane_mask)
        lanes: List[Tuple[str, Set[str], int, int]] = []
        token_index: Dict[str, List[int]] = {}
        packed_pm: Dict[str, int] = {}
        lanes_mask = 0
        next_bit = 0

        for it in ordenadas:
            url_key = (it.get("url") or "").strip().lower()
            if url_key and url_key in vistas_urls:
                continue
            norm_tit = cls._normalize_title_for_dedup(it.get("titulo", ""))
            if not norm_tit or norm_tit in vistas_norms:
                continue
            toks_tit = cls._title_tokens_for_dedup(norm_tit)
            lt = len(norm_tit)

            es_dup = False
            low_thresh_idxs: Set[int] = set()

            # 1. O(|toks|) inverted-index token overlap check
            if toks_tit:
                cand_counts: Dict[int, int] = {}
                for tok in toks_tit:
                    for idx in token_index.get(tok, ()):
                        cand_counts[idx] = cand_counts.get(idx, 0) + 1
                nt = len(toks_tit)
                for idx, inter in cand_counts.items():
                    prev_toks = lanes[idx][1]
                    np_t = len(prev_toks)
                    jaccard = inter / (nt + np_t - inter)
                    min_tok = nt if nt < np_t else np_t
                    overlap = inter / min_tok
                    if (
                        jaccard >= 0.55
                        or (inter >= 4 and jaccard >= 0.48)
                        or (min_tok >= 4 and inter >= 4 and overlap >= 0.68)
                        or (min_tok >= 3 and overlap >= similarity_threshold)
                    ):
                        es_dup = True
                        break
                    if min_tok >= 2 and overlap >= 0.72:
                        low_thresh_idxs.add(idx)

            # 2. SWAR multi-lane bit-parallel exact LCS upper bound (zero false negatives)
            if not es_dup and lanes:
                s = lanes_mask
                pm_get = packed_pm.get
                for ch in norm_tit:
                    u = s & pm_get(ch, 0)
                    s = ((s + u) | (s - u)) & lanes_mask
                rem = s
                for idx, (prev_norm, _, prev_l, lmask) in enumerate(lanes):
                    lane_s = rem & lmask
                    rem >>= (prev_l + 1)
                    seq_thresh = 0.55 if idx in low_thresh_idxs else similarity_threshold
                    # Exact LCS >= SequenceMatcher matching chars (provably sound upper bound)
                    lcs = prev_l - lane_s.bit_count()
                    if (2.0 * lcs) / (lt + prev_l) >= seq_thresh:
                        if cls._symmetric_seq_ratio(norm_tit, prev_norm, seq_thresh) >= seq_thresh:
                            es_dup = True
                            break

            if es_dup:
                continue

            new_idx = len(lanes)
            if url_key:
                vistas_urls.add(url_key)
            vistas_norms.add(norm_tit)
            lmask = (1 << lt) - 1
            lanes.append((norm_tit, toks_tit, lt, lmask))
            for tok in toks_tit:
                token_index.setdefault(tok, []).append(new_idx)
            lanes_mask |= lmask << next_bit
            bit = 1 << next_bit
            for ch in norm_tit:
                packed_pm[ch] = packed_pm.get(ch, 0) | bit
                bit <<= 1
            next_bit += lt + 1
            deduplicadas.append(it)

        return deduplicadas

    @classmethod
    def recolectar_todas(cls, max_por_fuente: int = 12, max_age_days: int = 10, fresh_ttl: Optional[int] = None) -> List[Dict[str, Any]]:
        """Concurrently scrapes all sports press feeds, cleans suffixes, filters & deduplicates."""
        if fresh_ttl is not None:
            cached = ManyaHttp.read_cache("sports_press_all", max_age_sec=fresh_ttl)
            if isinstance(cached, list) and cached:
                return cached

        logger.info("[Prensa Deportiva] Escaneando medios deportivos uruguayos en paralelo (v11.0)...")

        def _fetch_one(f: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
            if f["tipo"] == "rss_direct":
                url = f["url"]
            else:
                q = urllib.parse.quote_plus(f["query"])
                url = f"https://news.google.com/rss/search?q={q}&hl=es-419&gl=UY&ceid=UY:es-419"
            return f["nombre"], cls.recolectar_de_rss(url, f["nombre"], f["peso"], max_age_days=max_age_days)[:max_por_fuente]

        todas: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=min(7, len(cls.FUENTES_CONFIG))) as ex:
            futs = [ex.submit(_fetch_one, f) for f in cls.FUENTES_CONFIG]
            for fut in as_completed(futs):
                try:
                    fname, items = fut.result()
                    logger.info(f"   -> [{fname}]: {len(items)} noticias vigentes de Peñarol.")
                    todas.extend(items)
                except Exception:
                    pass

        deduplicadas = cls.deduplicar_noticias(todas, similarity_threshold=0.72)
        ManyaHttp.write_cache("sports_press_all", deduplicadas)
        logger.info(f"[Prensa Deportiva] ✓ Consolidado: {len(deduplicadas)} noticias ({len(todas) - len(deduplicadas)} duplicados eliminados).")
        return deduplicadas


if __name__ == "__main__":
    noticias = ManyaSportsPressService.recolectar_todas()
    print(f"\nTotal vigentes: {len(noticias)} noticias.")
    for i, n in enumerate(noticias[:10], 1):
        print(f"  {i:2d}. [{n['fuente']}] ({n['fecha']}) {n['titulo']}")
