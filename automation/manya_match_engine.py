# -*- coding: utf-8 -*-
"""High-speed concurrent Match Engine, Standings, Squad 2026 & Weather — Manya v11.0."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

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

logger = get_manya_logger("ManyaMatchEngine")

DIAS_SEMANA = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")

SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/uru.1/scoreboard"
SCOREBOARD_LIBERTADORES_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/conmebol.libertadores/scoreboard"
TEAM_API_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/uru.1/teams/2683"
TEAM_SCHEDULE_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/uru.1/teams/2683/schedule"
TEAM_ROSTER_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/uru.1/teams/2683/roster"
SUMMARY_BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/uru.1/summary?event="
STANDINGS_URL = "https://site.web.api.espn.com/apis/v2/sports/soccer/uru.1/standings"
LIBERTADORES_STANDINGS_URL = "https://site.web.api.espn.com/apis/v2/sports/soccer/conmebol.libertadores/standings"
AUF_TABLA_ANUAL_URL = "https://www.auf.org.uy/url.php?id=ajaxapp&tabla_anual=1&id1=3&id2=13"

PENAROL_IDS = frozenset({"2683", "2892"})
RACING_ESPN_ID = "9903"

ESPN_PLAYER_ALIAS_DISPLAY = {
    "douglas arezo": "Matías Arezo",
    "cristian jaime": "Leonel Jaime",
    "marcelo cabrera": "Javier Cabrera",
    "roberto fernández": "Nicolás Fernández",
    "roberto fernandez": "Nicolás Fernández",
    "sebastian britos rodriguez": "Sebastián Britos",
    "sebastián britos rodríguez": "Sebastián Britos",
    "luis angulo": "Luis Miguel Angulo",
}

VERIFIED_DOB_OVERRIDES = {
    "javier cabrera": "1992-03-18",
    "franco romero": "1995-02-11",
}

WMO_WEATHER_MAP = {
    0: "Cielo despejado sobre Bañados de Carrasco",
    1: "Mayormente despejado en el Campeón del Siglo",
    2: "Parcialmente nublado en Ruta 102",
    3: "Cielo cubierto sobre la Catedral Aurinegra",
    45: "Neblina en Ruta 102",
    48: "Niebla densa sobre Bañados de Carrasco",
    51: "Garúa leve en el Campeón del Siglo",
    53: "Llovizna moderada en Ruta 102",
    55: "Llovizna intensa en el estadio",
    56: "Llovizna fría en el Campeón del Siglo",
    57: "Llovizna fría intensa en Ruta 102",
    61: "Lluvia débil — llevar pilotín a la tribuna",
    63: "Lluvia moderada en el estadio",
    65: "Lluvia fuerte sobre Bañados de Carrasco",
    66: "Lluvia fría en Ruta 102",
    67: "Lluvia fría intensa en el estadio",
    80: "Chaparrones aislados en el Campeón del Siglo",
    81: "Chaparrones moderados en Ruta 102",
    82: "Chaparrones fuertes en el estadio",
    95: "Tormenta eléctrica sobre Bañados de Carrasco",
    96: "Tormenta con granizo leve en Ruta 102",
    99: "Tormenta eléctrica fuerte en la zona del estadio",
}

# Foreign Libertadores clubs that share substrings with Uruguayan clubs (anti-collision guard)
FOREIGN_CLUB_OVERRIDES = (
    ("cerro porteno", "Cerro Porteño"),
    ("atletico nacional", "Atlético Nacional"),
    ("nacional de medellin", "Atlético Nacional"),
    ("nacional asuncion", "Nacional (PAR)"),
    ("nacional potosi", "Nacional Potosí"),
    ("racing de avellaneda", "Racing Club (ARG)"),
    ("racing club de avellaneda", "Racing Club (ARG)"),
    ("river plate (arg)", "River Plate (ARG)"),
    ("liverpool (eng)", "Liverpool (ENG)"),
)

CANONICAL_TEAM_MAP = {
    "pearol": "Peñarol", "penarol": "Peñarol",
    "d. maldonado": "Deportivo Maldonado", "deportivo maldonado": "Deportivo Maldonado", "maldonado": "Deportivo Maldonado",
    "nacional": "Nacional",
    "m.c. torque": "Montevideo City Torque", "montevideo city torque": "Montevideo City Torque", "torque": "Montevideo City Torque",
    "racing": "Racing", "racing (montevideo)": "Racing", "racing club de montevideo": "Racing",
    "liverpool": "Liverpool", "liverpool (montevideo)": "Liverpool",
    "wanderers": "Montevideo Wanderers", "montevideo wanderers": "Montevideo Wanderers",
    "albion": "Albion", "albion fc": "Albion",
    "juventud": "Juventud",
    "central espaol": "Central Español", "central espanol": "Central Español", "central espanol futbol club": "Central Español",
    "boston river": "Boston River",
    "cerro largo": "Cerro Largo",
    "cerro": "Cerro",
    "def. sporting": "Defensor Sporting", "defensor sporting": "Defensor Sporting", "defensor": "Defensor Sporting",
    "danubio": "Danubio", "progreso": "Progreso", "miramar misiones": "Miramar Misiones",
    "rampla juniors": "Rampla Juniors", "fenix": "Fénix", "river plate": "River Plate",
}
_CANONICAL_SORTED = tuple(sorted(CANONICAL_TEAM_MAP.items(), key=lambda kv: len(kv[0]), reverse=True))

_CONMEBOL_CREST_MAP = (
    ("cerro largo", "assets/img/escudos/escudo_cerro_largo.webp"),
    ("cerro porteno", "assets/img/escudos/escudo_cerro_porteno.webp"),
    ("cerro", "assets/img/escudos/escudo_cerro.webp"),
    ("corinthians", "assets/img/escudos/escudo_corinthians.webp"),
    ("platense", "assets/img/escudos/escudo_platense.webp"),
    ("santa fe", "assets/img/escudos/escudo_independiente_santa_fe.webp"),
    ("flamengo", "assets/img/escudos/escudo_flamengo.webp"),
    ("palmeiras", "assets/img/escudos/escudo_palmeiras.webp"),
    ("estudiantes", "assets/img/escudos/escudo_estudiantes.webp"),
    ("defensor", "assets/img/escudos/escudo_defensor_sporting.webp"),
    ("wanderers", "assets/img/escudos/escudo_montevideo_wanderers.webp"),
    ("liverpool", "assets/img/escudos/escudo_liverpool.webp"),
    ("racing", "assets/img/escudos/escudo_racing.webp"),
    ("nacional", "assets/img/escudos/escudo_nacional.webp"),
    ("danubio", "assets/img/escudos/escudo_danubio.webp"),
    ("boston", "assets/img/escudos/escudo_boston_river.webp"),
    ("progreso", "assets/img/escudos/escudo_progreso.webp"),
    ("maldonado", "assets/img/escudos/escudo_deportivo_maldonado.webp"),
    ("torque", "assets/img/escudos/escudo_montevideo_city_torque.webp"),
    ("albion", "assets/img/escudos/escudo_albion.webp"),
    ("central", "assets/img/escudos/escudo_central_espanol.webp"),
    ("juventud", "assets/img/escudos/escudo_juventud.webp"),
    ("miramar", "assets/img/escudos/escudo_miramar_misiones.webp"),
)

_FINE_ROLES = {
    "washington aguerre": ("ARQ", "portero", 29), "sebastián britos": ("ARQ", "portero", 1),
    "ignacio alegre": ("LD", "defensa", 28), "germán pezzella": ("DFC", "defensa", 2),
    "nahuel herrera": ("DFC", "defensa", 34), "mauricio lemos": ("DFC", "defensa", 3),
    "lucas ferreira": ("DFC", "defensa", 6), "maximiliano olivera": ("LI", "defensa", 15),
    "diego laxalt": ("LI", "defensa", 93), "lucas hernández": ("LI", "defensa", 27),
    "thiago espinosa": ("LI", "defensa", 26), "eric remedi": ("MCD", "volante", 5),
    "jesús trindade": ("MCD", "volante", 21), "eduardo darias": ("MC", "volante", 13),
    "nicolás fernández": ("MC", "volante", 8), "franco romero": ("MC", "volante", 4),
    "leonardo fernández": ("MCO", "ataque", 10), "leandro umpiérrez": ("MCO", "ataque", 32),
    "javier cabrera": ("ED", "ataque", 7), "leonel jaime": ("EI", "ataque", 11),
    "luis miguel angulo": ("EI", "ataque", 77), "matías arezo": ("DC", "ataque", 19),
    "abel hernández": ("DC", "ataque", 99), "facundo batista": ("DC", "ataque", 9),
    "jonathan rodríguez": ("DC", "ataque", 33),
}

_PREFERRED_11 = (
    "washington aguerre", "ignacio alegre", "germán pezzella", "nahuel herrera",
    "maximiliano olivera", "eric remedi", "eduardo darias", "javier cabrera",
    "leonardo fernández", "leonel jaime", "matías arezo",
)

_BENCH_PRIORITY = (
    "sebastián britos", "mauricio lemos", "lucas ferreira", "diego laxalt",
    "thiago espinosa", "lucas hernández", "jesús trindade", "nicolás fernández",
    "leandro umpiérrez", "luis miguel angulo", "abel hernández", "facundo batista",
    "jonathan rodríguez", "franco romero", "franco gonzález",
)

_EVENT_REPLACEMENTS = {
    "cristian jaime": "Leonel Jaime",
    "douglas arezo": "Matías Arezo",
    "marcelo cabrera": "Javier Cabrera",
    "roberto fernández": "Nicolás Fernández",
    "roberto fernandez": "Nicolás Fernández",
    "goal - header at": "Gol de cabeza a los",
    "goal - free-kick at": "Gol de tiro libre a los",
    "penalty - scored at": "Gol de penal a los",
    "own goal at": "Gol en contra a los",
    "goal at": "Gol a los",
    "yellow card at": "Tarjeta amarilla a los",
    "red card at": "Tarjeta roja a los",
}
_EVENT_SUB_RE = re.compile(
    "|".join(re.escape(k) for k in sorted(_EVENT_REPLACEMENTS, key=len, reverse=True)),
    re.IGNORECASE,
)
_DOB_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
_TRAILING_ABBR_RE = re.compile(r"[A-Z]{2,4}$")
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_PLAYOFF_KW = ("playoff", "semifinal", "final", "definicion", "definición", "desempate")

_strip_accents_lower = strip_accents_lower


def _calc_age_from_dob(dob_str: str, ref_date: Optional[date] = None) -> Optional[int]:
    if not dob_str:
        return None
    m = _DOB_RE.match(str(dob_str).strip())
    if not m:
        return None
    try:
        born = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        today = ref_date or datetime.now(UY_TZ).date()
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        return age if 15 <= age <= 48 else None
    except Exception:
        return None


def _normalize_espn_event_text(text: str) -> str:
    if not text:
        return ""
    return _EVENT_SUB_RE.sub(lambda m: _EVENT_REPLACEMENTS[m.group(0).lower()], str(text)).strip()


def _build_fan_weather_tip(temp: float, wcode: int, wind: float, rain_prob: Optional[int] = None) -> str:
    if wcode >= 95:
        return "Alerta de tormenta eléctrica: llevar pilotín impermeable y salir con margen hacia Ruta 102."
    if wcode in (61, 63, 65, 66, 67, 80, 81, 82) or (rain_prob is not None and rain_prob >= 60):
        return "Probabilidad alta de lluvia: llevar pilotín aurinegro y calzado cerrado a la tribuna."
    if wcode in (51, 53, 55, 56, 57) or (rain_prob is not None and rain_prob >= 35):
        return "Posible llovizna en Bañados de Carrasco: llevar rompevientos impermeable."
    if wind >= 30:
        return "Viento fuerte en Ruta 102: conviene sumar buzo o campera cortaviento sobre la aurinegra."
    if temp < 14:
        return "Jornada fresca en el Campeón del Siglo: ir bien abrigado con campera y bufanda aurinegra."
    if temp >= 26:
        return "Clima caluroso: ir liviano con la camiseta aurinegra e hidratarse bien antes de ingresar."
    return "Clima ideal para ir con la aurinegra y campera liviana."


def _parse_int_dg(val: Any) -> int:
    try:
        return int(str(val).replace("+", "").strip())
    except Exception:
        return 0


def _fmt_dg(val: int) -> str:
    return f"+{val}" if val > 0 else str(val)


_FOREIGN_TAG_RE = re.compile(r"\((?:arg|bra|eng|esp|col|par|chi|ecu|per|bol|ven|mex)\)")


@lru_cache(maxsize=512)
def normalize_team_name(raw_name: str) -> str:
    """Idempotently normalizes AUF/ESPN team names without misclassifying foreign Libertadores clubs."""
    if not raw_name or not str(raw_name).strip():
        return "Equipo"
    raw = str(raw_name).strip()
    norm_full = strip_accents_lower(raw)
    for fk, fv in FOREIGN_CLUB_OVERRIDES:
        if fk in norm_full:
            return fv
    if _FOREIGN_TAG_RE.search(norm_full):
        return raw
    cleaned = _TRAILING_ABBR_RE.sub("", raw).strip() if raw != raw.upper() else raw
    norm = strip_accents_lower(cleaned)
    for k, canonical in _CANONICAL_SORTED:
        if k == norm or (len(k) >= 5 and k in norm):
            if k == "cerro" and "largo" in norm:
                continue
            return canonical
    return cleaned or raw


@lru_cache(maxsize=1)
def _load_crest_index() -> Tuple[Dict[str, str], Dict[str, str]]:
    """Loads escudos_uruguay.json & scans assets/img/escudos ONCE into memory (zero per-alias stat calls)."""
    alias_to_path: Dict[str, str] = {}
    escudos_dir = BASE_DIR / "assets" / "img" / "escudos"
    existing_files = {p.name: f"assets/img/escudos/{p.name}" for p in escudos_dir.iterdir()} if escudos_dir.exists() else {}

    doc = read_json(DATA_DIR / "escudos_uruguay.json", {})
    clubes = doc.get("clubes", {})
    for alias, slug in (doc.get("alias_index") or {}).items():
        cinfo = clubes.get(slug) or {}
        for field in ("ruta_webp", "ruta_svg", "ruta_png"):
            cand = cinfo.get(field)
            if cand and cand.rsplit("/", 1)[-1] in existing_files:
                alias_to_path[alias] = cand
                break
    return alias_to_path, existing_files


@lru_cache(maxsize=512)
def resolve_team_crest(team_name: str, fallback_logo: str = "") -> str:
    if not team_name:
        return "assets/img/escudos/escudo_penarol.webp"
    norm_lower = strip_accents_lower(team_name)
    if "penarol" in norm_lower:
        return "assets/img/escudos/escudo_penarol.webp"

    alias_to_path, existing_files = _load_crest_index()
    clean_alnum = "".join(c for c in norm_lower if c.isalnum() or c.isspace()).strip()
    if clean_alnum in alias_to_path:
        return alias_to_path[clean_alnum]

    canon = normalize_team_name(team_name)
    canon_alnum = "".join(c for c in strip_accents_lower(canon) if c.isalnum() or c.isspace()).strip()
    if canon_alnum in alias_to_path:
        return alias_to_path[canon_alnum]

    slug_norm = _SLUG_RE.sub("_", norm_lower).strip("_")
    for ext in (".webp", ".svg", ".png"):
        fname = f"escudo_{slug_norm}{ext}"
        if fname in existing_files:
            return existing_files[fname]

    for k, v in _CONMEBOL_CREST_MAP:
        if k in norm_lower:
            if k == "cerro" and ("largo" in norm_lower or "porteno" in norm_lower):
                continue
            if Path(v).name in existing_files:
                return v

    return fallback_logo or "assets/img/escudos/escudo_auf.svg"


def compute_match_phase(
    raw_fase: str,
    has_match_today_or_next: bool,
    horas_desde_ultimo_partido: float,
    has_last_match: bool,
) -> Tuple[str, str]:
    """Pure deterministic 48-hour lifecycle state machine: returns (fase_partido, estado_ciclo_vida)."""
    if raw_fase == "EN_VIVO" and has_match_today_or_next:
        return "EN_VIVO", "EN_VIVO"
    if has_last_match and 0.0 <= horas_desde_ultimo_partido <= 48.0:
        return "POST_PARTIDO", "POST_48H"
    return "PREVIA", "PREVIA"


def sort_standings_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Sorts standings strictly by (pts, dg, gf) desc and assigns contiguous 1..N ranks."""
    ordered = sorted(
        (dict(r) for r in rows),
        key=lambda r: (int(r.get("pts", 0)), _parse_int_dg(r.get("dg", 0)), int(r.get("gf", 0))),
        reverse=True,
    )
    for idx, row in enumerate(ordered, 1):
        row["pos"] = idx
        row["dg"] = _fmt_dg(_parse_int_dg(row.get("dg", 0)))
    return ordered


class ManyaMatchEngine:
    """Concurrent zero-hardcode Match Center, Standings, Squad 2026 & Weather engine."""

    call_1891_mcp = ManyaHttp.call_1891_mcp
    _fetch_json = ManyaHttp.fetch_json
    _fetch_text = ManyaHttp.fetch_text

    @classmethod
    def _parse_espn_event(cls, ev: Dict[str, Any], now_uy: Optional[datetime] = None) -> Dict[str, Any]:
        now = now_uy or datetime.now(UY_TZ)
        ev_date_raw = str(ev.get("date") or "").strip()
        valid_date = False
        ev_dt = now
        if ev_date_raw:
            try:
                ev_dt = datetime.fromisoformat(ev_date_raw.replace("Z", "+00:00")).astimezone(UY_TZ)
                valid_date = True
            except Exception:
                valid_date = False

        fecha_legible = f"{DIAS_SEMANA[ev_dt.weekday()]} {ev_dt.strftime('%d/%m/%Y %H:%M hs')}" if valid_date else "Fecha a confirmar AUF"
        comps = (ev.get("competitions") or [{}])[0]
        status_obj = comps.get("status") or ev.get("status") or {}
        st_type = status_obj.get("type") or {}
        state = st_type.get("state", "pre")
        completed = bool(st_type.get("completed", False) or state == "post")

        home_team: Dict[str, Any] = {}
        away_team: Dict[str, Any] = {}
        for c in comps.get("competitors", []):
            t_obj = c.get("team") or {}
            raw_nombre = t_obj.get("displayName") or t_obj.get("name") or ""
            nombre_tm = normalize_team_name(raw_nombre) if raw_nombre else "Equipo"
            logo_tm = t_obj.get("logo") or ((t_obj.get("logos") or [{}])[0].get("href", ""))
            team_id = str(t_obj.get("id") or c.get("id") or "")
            sv = c.get("score")
            score_str = str(sv.get("displayValue", "-")) if isinstance(sv, dict) else (str(sv) if sv is not None else "-")
            es_pen = team_id in PENAROL_IDS or "penarol" in strip_accents_lower(nombre_tm)
            if es_pen:
                nombre_tm = "Peñarol"
            info = {
                "id": team_id,
                "nombre": nombre_tm,
                "abreviatura": t_obj.get("abbreviation", "CAP" if es_pen else "RIV"),
                "logo": logo_tm,
                "escudo": resolve_team_crest(nombre_tm, logo_tm),
                "goles": score_str,
                "es_penarol": es_pen,
                "winner": bool(c.get("winner", False)),
                "shootout_score": (sv.get("shootoutScore") if isinstance(sv, dict) else c.get("shootoutScore")),
            }
            if c.get("homeAway") == "home":
                home_team = info
            else:
                away_team = info

        venue_obj = comps.get("venue") or {}
        venue_name = venue_obj.get("fullName") or venue_obj.get("displayName") or "Estadio de Primera División"
        names = [b["names"][0] for b in comps.get("broadcasts", []) if b.get("names")]
        tv_str = " / ".join(names) if names else "VTV Plus / Disney+ Premium"

        season_name = (ev.get("seasonType") or {}).get("name") or (comps.get("league") or {}).get("name") or "Campeonato Uruguayo 2026"
        if "campeonato uruguayo" not in season_name.lower() and "libertadores" not in season_name.lower():
            season_name = f"Campeonato Uruguayo • {season_name}"

        home_team = home_team or {"nombre": "Peñarol", "abreviatura": "CAP", "goles": "-", "es_penarol": True, "escudo": "assets/img/escudos/escudo_penarol.webp"}
        away_team = away_team or {"nombre": "Rival", "abreviatura": "RIV", "goles": "-", "es_penarol": False, "escudo": "assets/img/escudos/escudo_auf.svg"}
        ev_id_str = str(ev.get("id", ""))

        return {
            "event_id": ev_id_str,
            "es_partido_oficial_espn": ev_id_str.isdigit(),
            "nombre": f"{home_team['nombre']} vs {away_team['nombre']}",
            "fecha_iso": ev_dt.isoformat() if valid_date else "",
            "fecha_legible": fecha_legible,
            "torneo": season_name,
            "estadio": venue_name,
            "local": home_team,
            "visitante": away_team,
            "minuto_reloj": status_obj.get("displayClock", "0'"),
            "tiempo_periodo": status_obj.get("period", 0),
            "completado": completed,
            "state": state,
            "tv": tv_str,
            # Strict invariant: missing/malformed date NEVER produces es_hoy=True
            "es_hoy": bool(valid_date and ev_dt.date() == now.date()),
        }

    @classmethod
    def fetch_penarol_schedule(cls, fresh_ttl: Optional[int] = None) -> List[Dict[str, Any]]:
        data = ManyaHttp.fetch_json(TEAM_SCHEDULE_URL, timeout=12, cache_key="espn_schedule_2683", fresh_ttl=fresh_ttl)
        if not data:
            return []
        parsed = []
        for ev in data.get("events", []):
            try:
                parsed.append(cls._parse_espn_event(ev))
            except Exception:
                continue
        parsed.sort(key=lambda m: m.get("fecha_iso", ""), reverse=True)
        return parsed

    @classmethod
    def _enrich_match_with_1891(cls, match: Dict[str, Any], fresh_ttl: Optional[int] = None) -> Dict[str, Any]:
        if not match or not match.get("fecha_iso"):
            return match
        try:
            year = int(match["fecha_iso"][:4])
            match_date_str = match["fecha_iso"][:10]
            res = ManyaHttp.call_1891_mcp("find_matches", {"yearFrom": year, "yearTo": year, "limit": 10}, cache_key=f"1891_recent_matches_{year}", fresh_ttl=fresh_ttl)
            matched = next((r for r in (res or {}).get("data", {}).get("results", []) if (r.get("fecha") or "")[:10] == match_date_str), None)
            if not matched:
                return match
            id_p = matched.get("id_p")
            fase_1891 = matched.get("fase") or ""
            if fase_1891 and fase_1891.lower() not in match.get("torneo", "").lower():
                match["torneo"] = f"{match.get('torneo', 'Campeonato Uruguayo')} • {fase_1891}"
            raw_juez = (matched.get("juez") or "").strip()
            if "," in raw_juez:
                p0, p1 = (x.strip() for x in raw_juez.split(",", 1))
                raw_juez = f"{p1} {p0}".strip()
            raw_goles = re.sub(r"\s{2,}", " ", re.sub(r"\s*\([A-Za-z]{1,4}\)", "", (matched.get("text") or "").strip())).strip()
            match.update({
                "id_1891": id_p, "fase_1891": fase_1891, "juez": raw_juez,
                "goles_texto": raw_goles, "observacion_oficial": matched.get("obs") or "",
            })
            if id_p:
                det_res = ManyaHttp.call_1891_mcp("get_match", {"id": int(id_p)}, cache_key=f"1891_match_{id_p}", fresh_ttl=3600)
                m_det = (det_res or {}).get("data", {}).get("match", {})
                det = m_det.get("detalle", {})
                if det.get("dt_rival"):
                    match["dt_rival"] = det["dt_rival"]
                if det.get("video"):
                    match["video_youtube_id"] = det["video"]
                    match["video_youtube_url"] = f"https://www.youtube.com/watch?v={det['video']}"
                if det.get("estadio"):
                    est = det["estadio"]
                    match["estadio"] = "Estadio Campeón del Siglo" if ("campeón del siglo" in est.lower() and "estadio" not in est.lower()) else est
                alin = m_det.get("alineacion", [])
                if alin:
                    match["alineacion_1891"] = [
                        (p.get("nombre") or "").replace("\u00a0", " ").strip()
                        for p in alin if p.get("mine", 0) == 0 and (p.get("nombre") or "").strip()
                    ][:11]
                    match["cambios_1891"] = [
                        {"minuto": f"{p['mins']}'", "entra": str(p["nombre_jugador_entra"]).replace("\u00a0", " ").strip(), "sale": (p.get("nombre") or "").replace("\u00a0", " ").strip()}
                        for p in alin if p.get("nombre_jugador_entra") and p.get("mins")
                    ]
        except Exception as e:
            logger.debug(f"[MatchEngine] Aviso enriqueciendo con 1891 BD: {e}")
        return match

    @classmethod
    def get_today_or_next_match(cls, schedule: Optional[List[Dict[str, Any]]] = None, fresh_ttl: Optional[int] = None) -> Tuple[Optional[Dict[str, Any]], str]:
        now_uy = datetime.now(UY_TZ)
        today_ds = now_uy.strftime("%Y%m%d")
        today_iso = now_uy.strftime("%Y-%m-%d")

        with ThreadPoolExecutor(max_workers=3) as ex:
            f_uru = ex.submit(ManyaHttp.fetch_json, f"{SCOREBOARD_URL}?dates={today_ds}", 8, 2, f"sb_uru_{today_ds}", fresh_ttl)
            f_lib = ex.submit(ManyaHttp.fetch_json, f"{SCOREBOARD_LIBERTADORES_URL}?dates={today_ds}", 8, 2, f"sb_lib_{today_ds}", fresh_ttl)
            f_team = ex.submit(ManyaHttp.fetch_json, TEAM_API_URL, 10, 2, "espn_team_2683", fresh_ttl)
            sb_results = (f_uru.result(), f_lib.result())
            team_data = f_team.result()

        for sb_data in sb_results:
            for ev in (sb_data or {}).get("events", []):
                if "penarol" in strip_accents_lower(ev.get("name", "")):
                    m = cls._parse_espn_event(ev, now_uy=now_uy)
                    if not m.get("es_hoy"):
                        continue
                    if m["state"] == "in":
                        return m, "EN_VIVO"
                    if m["state"] == "post" or m["completado"]:
                        return m, "FINALIZADO"
                    return m, "PREVIA"

        for raw_ev in (team_data or {}).get("team", {}).get("nextEvent", []) or []:
            m = cls._parse_espn_event(raw_ev, now_uy=now_uy)
            if m["completado"] or m["state"] == "post":
                continue
            m["es_hoy"] = bool(m["fecha_iso"] and m["fecha_iso"][:10] == today_iso)
            if m["state"] == "in":
                return m, "EN_VIVO"
            return m, "PREVIA" if m["es_hoy"] else "SIN_PARTIDO_HOY"

        sched = schedule if schedule is not None else cls.fetch_penarol_schedule(fresh_ttl=fresh_ttl)
        future = sorted((m for m in sched if not m["completado"] and m["state"] in ("pre", "in")), key=lambda x: x.get("fecha_iso", ""))
        if future:
            nxt = future[0]
            nxt["es_hoy"] = bool(nxt["fecha_iso"] and nxt["fecha_iso"][:10] == today_iso)
            return nxt, ("EN_VIVO" if nxt["state"] == "in" else ("PREVIA" if nxt["es_hoy"] else "SIN_PARTIDO_HOY"))
        return None, "SIN_PARTIDO_PROGRAMADO"

    @classmethod
    def get_recent_completed_matches(cls, schedule: Optional[List[Dict[str, Any]]] = None, limit: int = 5) -> List[Dict[str, Any]]:
        sched = schedule if schedule is not None else cls.fetch_penarol_schedule()
        done = [m for m in sched if m.get("completado") or m.get("state") == "post"]
        done.sort(key=lambda m: m.get("fecha_iso", ""), reverse=True)
        return done[:limit]

    @staticmethod
    def resolve_knockout_winner(match: Dict[str, Any]) -> str:
        """Resolves knockout winner including penalty shootouts (competitor.winner / shootout_score)."""
        if not match or not match.get("completado"):
            return ""
        loc, vis = match.get("local") or {}, match.get("visitante") or {}
        if loc.get("winner") and not vis.get("winner"):
            return loc.get("nombre", "")
        if vis.get("winner") and not loc.get("winner"):
            return vis.get("nombre", "")
        try:
            gli, gvi = int(loc.get("goles", "")), int(vis.get("goles", ""))
            if gli > gvi:
                return loc.get("nombre", "")
            if gvi > gli:
                return vis.get("nombre", "")
        except Exception:
            pass
        try:
            sl, sv = int(loc.get("shootout_score")), int(vis.get("shootout_score"))
            if sl > sv:
                return loc.get("nombre", "")
            if sv > sl:
                return vis.get("nombre", "")
        except Exception:
            pass
        return ""

    @classmethod
    def _detect_playoff_semifinal_espn(
        cls, apertura_winner: str, clausura_winner: str, clausura_winner_id: str = "", cutoff_date: str = "2026-11-20", fresh_ttl: Optional[int] = None,
    ) -> Dict[str, Any]:
        ap_norm, cl_norm = strip_accents_lower(apertura_winner), strip_accents_lower(clausura_winner)
        info: Dict[str, Any] = {
            "detectada_espn": False, "event_id": "", "equipos": f"{apertura_winner} vs {clausura_winner}",
            "fecha_tentativa": "Domingo 29/11/2026", "fecha_iso": "", "estadio": "Estadio Centenario (a confirmar AUF)",
            "state": "pre", "completado": False, "marcador": "", "ganador": "",
            "contexto": f"Campeón Apertura ({apertura_winner}) vs Campeón Clausura ({clausura_winner})",
        }
        if ap_norm == cl_norm:
            info.update({"ganador": clausura_winner, "completado": True, "contexto": f"{clausura_winner} ganó Apertura y Clausura y clasifica directo a la Final."})
            return info

        urls = [(f"https://site.api.espn.com/apis/site/v2/sports/soccer/uru.1/teams/{RACING_ESPN_ID}/schedule", "espn_schedule_racing")]
        if clausura_winner_id and clausura_winner_id != RACING_ESPN_ID:
            urls.append((f"https://site.api.espn.com/apis/site/v2/sports/soccer/uru.1/teams/{clausura_winner_id}/schedule", f"espn_schedule_{clausura_winner_id}"))

        for url, ckey in urls:
            sdata = ManyaHttp.fetch_json(url, timeout=8, retries=2, cache_key=ckey, fresh_ttl=fresh_ttl)
            for ev in (sdata or {}).get("events", []):
                try:
                    m = cls._parse_espn_event(ev)
                    if (m.get("fecha_iso") or "")[:10] <= cutoff_date:
                        continue
                    pair = {strip_accents_lower(m["local"]["nombre"]), strip_accents_lower(m["visitante"]["nombre"])}
                    if ap_norm in pair and cl_norm in pair:
                        info.update({
                            "detectada_espn": True, "event_id": m["event_id"], "equipos": m["nombre"],
                            "fecha_tentativa": m["fecha_legible"], "fecha_iso": m["fecha_iso"],
                            "estadio": m["estadio"], "state": m["state"], "completado": m["completado"],
                        })
                        if m["state"] in ("in", "post") or m["completado"]:
                            info["marcador"] = f"{m['local']['nombre']} {m['local']['goles']} - {m['visitante']['goles']} {m['visitante']['nombre']}"
                            info["ganador"] = cls.resolve_knockout_winner(m)
                        return info
                except Exception:
                    continue
        return info

    @classmethod
    def _build_playoff_horizon_match(
        cls, tabla_anual: List[Dict[str, Any]], tabla_clausura: List[Dict[str, Any]],
        semifinal_info: Optional[Dict[str, Any]] = None, now_uy: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        now = now_uy or datetime.now(UY_TZ)
        pen_pts = next((r for r in tabla_anual if r.get("es_penarol")), {}).get("pts", 69)
        clau_lider = tabla_clausura[0]["equipo"] if tabla_clausura else "Liverpool"
        apertura_lider = "Racing"
        semi = semifinal_info or {"detectada_espn": False, "equipos": f"{apertura_lider} vs {clau_lider}", "fecha_tentativa": "Domingo 29/11/2026", "ganador": "", "contexto": f"Campeón Apertura ({apertura_lider}) vs Campeón Clausura ({clau_lider})"}
        ganador_semi = semi.get("ganador") or ""

        ida_dt = datetime(2026, 12, 3, 20, 0, tzinfo=UY_TZ)
        if now > ida_dt + timedelta(days=4):
            ida_dt = (now + timedelta(days=7)).replace(hour=20, minute=0, second=0, microsecond=0)
        weekday_lbl = DIAS_SEMANA[ida_dt.weekday()]

        vis_nombre = ganador_semi or f"Ganador {apertura_lider} / {clau_lider}"
        vis_abbr = ganador_semi[:3].upper() if ganador_semi else "SEM"
        vis_escudo = resolve_team_crest(ganador_semi) if ganador_semi else "assets/img/escudos/escudo_auf.svg"
        nombre_match = f"Peñarol vs {ganador_semi}" if ganador_semi else f"Peñarol vs Ganador Semifinal ({apertura_lider} / {clau_lider})"
        nota_def = (
            f"Peñarol conquistó la Tabla Anual con {pen_pts} puntos, aseguró fase de grupos de Copa Libertadores 2027 "
            f"y disputará la Gran Final del Uruguayo frente a {ganador_semi or f'el ganador de {apertura_lider} vs {clau_lider}'}."
        )
        return {
            "event_id": "uf2026_final_ida", "es_partido_oficial_espn": False, "es_definicion_final": True,
            "nombre": nombre_match, "fecha_iso": ida_dt.isoformat(),
            "fecha_legible": f"{weekday_lbl} {ida_dt.strftime('%d/%m/%Y')} • Horario a confirmar AUF",
            "torneo": "Campeonato Uruguayo 2026 • Gran Final (Ida y Vuelta)",
            "estadio": "Estadio Campeón del Siglo / Sede a sortear",
            "local": {"id": "2683", "nombre": "Peñarol", "abreviatura": "CAP", "escudo": "assets/img/escudos/escudo_penarol.webp", "goles": "-", "es_penarol": True},
            "visitante": {"id": "tbd", "nombre": vis_nombre, "abreviatura": vis_abbr, "escudo": vis_escudo, "goles": "-", "es_penarol": False},
            "tv": "VTV Plus / Disney+ Premium", "completado": False, "state": "pre",
            "es_hoy": ida_dt.date() == now.date(), "nota_definicion": nota_def, "semifinal": semi,
        }

    @classmethod
    def _is_season_final_completed(cls, last_match: Optional[Dict[str, Any]]) -> bool:
        if not last_match or not last_match.get("completado"):
            return False
        torneo_l = strip_accents_lower(last_match.get("torneo", ""))
        fase_l = strip_accents_lower(last_match.get("fase_1891", ""))
        return ("final" in torneo_l and "semi" not in torneo_l) or fase_l == "final"

    @classmethod
    def _build_offseason_horizon_match(
        cls, last_match: Dict[str, Any], tabla_anual: List[Dict[str, Any]], now_uy: Optional[datetime] = None
    ) -> Dict[str, Any]:
        now = now_uy or datetime.now(UY_TZ)
        next_year = now.year + 1 if now.month >= 11 else now.year
        horiz_dt = datetime(next_year, 1, 24, 20, 0, tzinfo=UY_TZ)
        pen_pts = next((r for r in tabla_anual if r.get("es_penarol")), {}).get("pts", 69)
        loc_l, vis_l = last_match.get("local") or {}, last_match.get("visitante") or {}
        rival_final = vis_l.get("nombre") if loc_l.get("es_penarol") else loc_l.get("nombre")
        rival_final = rival_final or "Liverpool"
        pen_gano = bool(loc_l.get("winner") if loc_l.get("es_penarol") else vis_l.get("winner"))
        marcador_final = f"{loc_l.get('nombre', 'Peñarol')} {loc_l.get('goles', '1')} - {vis_l.get('goles', '0')} {vis_l.get('nombre', rival_final)}"
        nota = (
            f"Peñarol cerró la temporada {now.year} consagrándose Campeón Uruguayo ({marcador_final}) y Campeón de la Tabla Anual ({pen_pts} pts). "
            f"Clasificado directo a Fase de Grupos de Copa Libertadores {next_year}."
            if pen_gano
            else f"Finalizada la temporada {now.year} (Tabla Anual: {pen_pts} pts). Próximo calendario oficial {next_year} a confirmar por AUF."
        )
        return {
            "event_id": f"cap_{next_year}_temporada",
            "es_partido_oficial_espn": False,
            "es_definicion_final": False,
            "es_temporada_cerrada": True,
            "campeon_uruguayo": pen_gano,
            "rival_final": rival_final,
            "marcador_final": marcador_final,
            "nombre": f"Peñarol • Temporada {next_year} (Próximo Rival AUF)",
            "fecha_iso": horiz_dt.isoformat(),
            "fecha_legible": f"Temporada {next_year} • Calendario AUF a confirmar",
            "torneo": f"Campeón Uruguayo {now.year} • Horizonte Temporada {next_year}" if pen_gano else f"Horizonte Temporada {next_year}",
            "estadio": "Estadio Campeón del Siglo",
            "local": {"id": "2683", "nombre": "Peñarol", "abreviatura": "CAP", "escudo": "assets/img/escudos/escudo_penarol.webp", "goles": "-", "es_penarol": True},
            "visitante": {"id": "tbd", "nombre": rival_final, "abreviatura": rival_final[:3].upper(), "escudo": resolve_team_crest(rival_final), "goles": "-", "es_penarol": False},
            "tv": "VTV Plus / Disney+ Premium",
            "completado": False,
            "state": "pre",
            "es_hoy": False,
            "nota_definicion": nota,
        }

    @classmethod
    def _load_cached_table(cls, key: str) -> List[Dict[str, Any]]:
        return read_json(DATA_DIR / "live_status.json", {}).get(key, [])

    @classmethod
    def _parse_espn_standings_entries(cls, entries: List[Dict[str, Any]], include_logo: bool = False) -> List[Dict[str, Any]]:
        rows = []
        for ent in entries:
            tm = ent.get("team") or {}
            t_id = str(tm.get("id", ""))
            raw_name = tm.get("displayName") or tm.get("name") or "Equipo"
            t_name = raw_name if include_logo else normalize_team_name(raw_name)
            es_pen = t_id in PENAROL_IDS or "penarol" in strip_accents_lower(t_name)
            if es_pen:
                t_name = "Peñarol"
            logo = tm.get("logo") or ((tm.get("logos") or [{}])[0].get("href", ""))
            st = {s.get("name"): s.get("displayValue", s.get("value", 0)) for s in ent.get("stats", [])}
            gf = int(float(st.get("pointsFor", 0) or 0))
            gc = int(float(st.get("pointsAgainst", 0) or 0))
            dg_val = gf - gc if (gf or gc) else _parse_int_dg(st.get("pointDifferential", 0))
            row = {
                "pos": int(float(st.get("rank", 99) or 99)),
                "equipo": t_name, "escudo": resolve_team_crest(t_name, logo), "es_penarol": es_pen,
                "pj": int(float(st.get("gamesPlayed", 0) or 0)),
                "pg": int(float(st.get("wins", 0) or 0)),
                "pe": int(float(st.get("ties", 0) or 0)),
                "pp": int(float(st.get("losses", 0) or 0)),
                "gf": gf, "gc": gc, "dg": _fmt_dg(dg_val),
                "pts": int(float(st.get("points", 0) or 0)),
            }
            if include_logo:
                row["logo"] = logo
            else:
                row["team_id"] = t_id
            rows.append(row)
        return sort_standings_rows(rows)

    @classmethod
    def fetch_standings(cls, fresh_ttl: Optional[int] = None) -> List[Dict[str, Any]]:
        data = ManyaHttp.fetch_json(STANDINGS_URL, timeout=12, cache_key="espn_standings_clausura", fresh_ttl=fresh_ttl)
        try:
            children = (data or {}).get("children", [])
            if children:
                entries = (children[0].get("standings") or {}).get("entries", [])
                if entries:
                    return cls._parse_espn_standings_entries(entries, include_logo=False)
        except Exception as e:
            logger.warning(f"[MatchEngine] Error procesando tabla Clausura: {e}")
        return cls._load_cached_table("tabla_clausura")

    @classmethod
    def _is_regular_season_event(cls, ev: Dict[str, Any]) -> bool:
        """Guards against adding playoff/semifinal/final matches into regular-season Tabla Anual."""
        st_name = strip_accents_lower((ev.get("seasonType") or {}).get("name", ""))
        ev_name = strip_accents_lower(ev.get("name", ""))
        notes = strip_accents_lower(str(((ev.get("competitions") or [{}])[0]).get("notes", "")))
        combined = f"{st_name} {ev_name} {notes}"
        return not any(kw in combined for kw in _PLAYOFF_KW)

    @classmethod
    def _fetch_recent_espn_league_results(cls, days_back: int = 12, fresh_ttl: Optional[int] = None) -> List[Dict[str, Any]]:
        now_uy = datetime.now(UY_TZ)
        dates = [(now_uy - timedelta(days=d)).strftime("%Y%m%d") for d in range(days_back + 1)]
        results, seen_ids = [], set()
        with ThreadPoolExecutor(max_workers=min(8, len(dates))) as ex:
            futs = [ex.submit(ManyaHttp.fetch_json, f"{SCOREBOARD_URL}?dates={ds}", 8, 2, f"sb_uru_{ds}", fresh_ttl or (3600 if i > 0 else None)) for i, ds in enumerate(dates)]
            for fut in futs:
                sb = fut.result()
                for ev in (sb or {}).get("events", []):
                    ev_id = str(ev.get("id", ""))
                    if ev_id in seen_ids or not cls._is_regular_season_event(ev):
                        continue
                    comp = (ev.get("competitions") or [{}])[0]
                    st = (comp.get("status") or {}).get("type") or {}
                    if not (st.get("completed") or st.get("state") == "post"):
                        continue
                    comps = comp.get("competitors", [])
                    if len(comps) != 2:
                        continue
                    try:
                        results.append({
                            "event_id": ev_id,
                            "t1": normalize_team_name(comps[0]["team"]["displayName"]), "g1": int(comps[0]["score"]),
                            "t2": normalize_team_name(comps[1]["team"]["displayName"]), "g2": int(comps[1]["score"]),
                        })
                        seen_ids.add(ev_id)
                    except Exception:
                        continue
        return results

    @classmethod
    def reconcile_auf_lag(
        cls,
        tabla: List[Dict[str, Any]],
        tabla_clausura: List[Dict[str, Any]],
        recent_results: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Pure reconciler: applies only regular-season results up to exact missing PJ delta."""
        out = [dict(r) for r in tabla]
        clau_pj = {r["equipo"]: int(r.get("pj", 0)) for r in tabla_clausura}
        remaining_lag = {
            r["equipo"]: max(0, (22 + clau_pj[r["equipo"]]) - int(r.get("pj", 0)))
            for r in out if r["equipo"] in clau_pj and int(r.get("pj", 0)) < (22 + clau_pj[r["equipo"]])
        }
        by_team = {r["equipo"]: r for r in out}
        used_events = set()
        for res in recent_results:
            ev_id = res.get("event_id")
            if ev_id and ev_id in used_events:
                continue
            for team, gf_m, gc_m in ((res["t1"], int(res["g1"]), int(res["g2"])), (res["t2"], int(res["g2"]), int(res["g1"]))):
                if remaining_lag.get(team, 0) > 0 and team in by_team:
                    row = by_team[team]
                    row["pj"] += 1
                    row["gf"] += gf_m
                    row["gc"] += gc_m
                    if gf_m > gc_m:
                        row["pg"] += 1
                        row["pts"] += 3
                    elif gf_m == gc_m:
                        row["pe"] += 1
                        row["pts"] += 1
                    else:
                        row["pp"] += 1
                    row["dg"] = _fmt_dg(row["gf"] - row["gc"])
                    remaining_lag[team] -= 1
            if ev_id:
                used_events.add(ev_id)
        return sort_standings_rows(out)

    @classmethod
    def fetch_tabla_anual_auf(cls, tabla_clausura: Optional[List[Dict[str, Any]]] = None, fresh_ttl: Optional[int] = None) -> List[Dict[str, Any]]:
        from bs4 import BeautifulSoup

        tabla: List[Dict[str, Any]] = []
        html_raw = ManyaHttp.fetch_text(AUF_TABLA_ANUAL_URL, timeout=12, retries=3, cache_key="auf_tabla_anual_html", fresh_ttl=fresh_ttl)
        if html_raw:
            try:
                try:
                    soup = BeautifulSoup(html_raw, "lxml")
                except Exception:
                    soup = BeautifulSoup(html_raw, "html.parser")
                for it in soup.find_all("div", class_="item-tabla_posiciones"):
                    if "titular" in (it.get("class") or []):
                        continue
                    cols = [c.get_text(strip=True) for c in it.find_all("div", class_=re.compile(r"col")) if c.get_text(strip=True)]
                    if len(cols) >= 9:
                        name = normalize_team_name(cols[0])
                        es_pen = "penarol" in strip_accents_lower(name)
                        if es_pen:
                            name = "Peñarol"
                        gf, gc = int(cols[6]), int(cols[7])
                        tabla.append({
                            "pos": len(tabla) + 1, "equipo": name, "escudo": resolve_team_crest(name),
                            "es_penarol": es_pen, "pts": int(cols[1]), "pj": int(cols[2]),
                            "pg": int(cols[3]), "pe": int(cols[4]), "pp": int(cols[5]),
                            "gf": gf, "gc": gc, "dg": _fmt_dg(gf - gc),
                        })
            except Exception as e:
                logger.warning(f"[MatchEngine] Aviso procesando HTML AUF: {e}")

        if not tabla:
            return cls._load_cached_table("tabla_anual")

        if tabla_clausura:
            clau_pj = {r["equipo"]: r["pj"] for r in tabla_clausura}
            if any(r["equipo"] in clau_pj and r["pj"] < (22 + clau_pj[r["equipo"]]) for r in tabla):
                recent = cls._fetch_recent_espn_league_results(days_back=12, fresh_ttl=fresh_ttl)
                tabla = cls.reconcile_auf_lag(tabla, tabla_clausura, recent)

        return sort_standings_rows(tabla)

    @classmethod
    def fetch_libertadores_standings(cls, fresh_ttl: Optional[int] = None) -> Dict[str, Any]:
        data = ManyaHttp.fetch_json(LIBERTADORES_STANDINGS_URL, timeout=12, cache_key="espn_standings_libertadores", fresh_ttl=fresh_ttl) or {}
        group_rows: List[Dict[str, Any]] = []
        group_name = "Copa CONMEBOL Libertadores • Grupo E"
        try:
            for c in data.get("children", []):
                entries = (c.get("standings") or {}).get("entries", [])
                if any("penarol" in strip_accents_lower((e.get("team") or {}).get("displayName", "")) for e in entries):
                    group_name = f"Copa CONMEBOL Libertadores • {c.get('name', 'Grupo E').replace('Group ', 'Grupo ')}"
                    group_rows = cls._parse_espn_standings_entries(entries, include_logo=True)
                    break
        except Exception as e:
            logger.warning(f"[MatchEngine] Aviso Libertadores: {e}")

        if not group_rows:
            group_rows = cls._load_cached_table("tabla_libertadores") or [
                {"pos": 1, "equipo": "Corinthians", "escudo": "assets/img/escudos/escudo_corinthians.webp", "es_penarol": False, "pj": 6, "pg": 3, "pe": 2, "pp": 1, "gf": 8, "gc": 4, "dg": "+4", "pts": 11},
                {"pos": 2, "equipo": "Platense", "escudo": "assets/img/escudos/escudo_platense.webp", "es_penarol": False, "pj": 6, "pg": 3, "pe": 1, "pp": 2, "gf": 8, "gc": 7, "dg": "+1", "pts": 10},
                {"pos": 3, "equipo": "Independiente Santa Fe", "escudo": "assets/img/escudos/escudo_independiente_santa_fe.webp", "es_penarol": False, "pj": 6, "pg": 2, "pe": 2, "pp": 2, "gf": 6, "gc": 7, "dg": "-1", "pts": 8},
                {"pos": 4, "equipo": "Peñarol", "escudo": "assets/img/escudos/escudo_penarol.webp", "es_penarol": True, "pj": 6, "pg": 0, "pe": 3, "pp": 3, "gf": 4, "gc": 8, "dg": "-4", "pts": 3},
            ]
        return {"nombre": group_name, "datos": sort_standings_rows(group_rows)}

    @staticmethod
    def _safe_idx(arr: Any, idx: int, default: Any) -> Any:
        if isinstance(arr, list) and 0 <= idx < len(arr) and arr[idx] is not None:
            return arr[idx]
        return default

    @classmethod
    def compute_weather_payload(cls, data: Dict[str, Any], next_match: Optional[Dict[str, Any]] = None, now_uy: Optional[datetime] = None) -> Dict[str, Any]:
        now = now_uy or datetime.now(UY_TZ)
        curr = (data or {}).get("current") or {}
        temp = float(curr.get("temperature_2m") if curr.get("temperature_2m") is not None else 19.0)
        sens = float(curr.get("apparent_temperature") if curr.get("apparent_temperature") is not None else temp)
        wind = float(curr.get("wind_speed_10m") if curr.get("wind_speed_10m") is not None else 12.0)
        hum = curr.get("relative_humidity_2m") if curr.get("relative_humidity_2m") is not None else 65
        wcode = int(curr.get("weather_code") or 1)

        pronostico: Dict[str, Any] = {"disponible": False}
        if next_match and next_match.get("fecha_iso"):
            try:
                m_dt = datetime.fromisoformat(next_match["fecha_iso"].replace("Z", "+00:00")).astimezone(UY_TZ)
                delta_h = (m_dt - now).total_seconds() / 3600.0
                delta_d = (m_dt.date() - now.date()).days
                hourly = (data or {}).get("hourly") or {}
                times = hourly.get("time") or []
                if -2 <= delta_h <= 168 and times:
                    target = m_dt.strftime("%Y-%m-%dT%H:00")
                    idx = times.index(target) if target in times else None
                    if idx is None:
                        day_pfx = m_dt.strftime("%Y-%m-%dT")
                        day_idxs = [i for i, t in enumerate(times) if isinstance(t, str) and t.startswith(day_pfx) and len(t) >= 13]
                        if day_idxs:
                            idx = min(day_idxs, key=lambda i: abs(int(times[i][11:13]) - m_dt.hour))
                    if idx is not None:
                        ht = float(cls._safe_idx(hourly.get("temperature_2m"), idx, temp))
                        hs = float(cls._safe_idx(hourly.get("apparent_temperature"), idx, ht))
                        hp = int(cls._safe_idx(hourly.get("precipitation_probability"), idx, 0))
                        hw = float(cls._safe_idx(hourly.get("wind_speed_10m"), idx, wind))
                        hc = int(cls._safe_idx(hourly.get("weather_code"), idx, wcode))
                        pronostico = {
                            "disponible": True, "partido": next_match.get("nombre", ""),
                            "estadio": next_match.get("estadio", "Estadio Campeón del Siglo"),
                            "hora_objetivo": times[idx], "fecha_legible": next_match.get("fecha_legible", ""),
                            "temperatura_c": ht, "sensacion_c": hs, "prob_lluvia_pct": hp, "viento_kmh": hw,
                            "weather_code": hc, "condicion": WMO_WEATHER_MAP.get(hc, "Templado para el partido"),
                            "recomendacion_hincha": _build_fan_weather_tip(ht, hc, hw, hp),
                        }
                elif delta_d > 7:
                    pronostico = {
                        "disponible": False, "dias_faltantes": delta_d,
                        "motivo": f"Pronóstico horario Open-Meteo disponible a partir de 7 días antes del partido (faltan {delta_d} días).",
                    }
            except Exception as ex_w:
                logger.debug(f"[Weather] Aviso: {ex_w}")

        return {
            "estadio": "Estadio Campeón del Siglo (Ruta 102 Km 23.500)", "coordenadas": "-34.7969, -56.0672",
            "temperatura_c": temp, "sensacion_c": sens, "viento_kmh": wind, "humedad_pct": hum,
            "weather_code": wcode, "condicion": WMO_WEATHER_MAP.get(wcode, "Templado en el Campeón del Siglo"),
            "recomendacion_hincha": _build_fan_weather_tip(temp, wcode, wind),
            "pronostico_partido": pronostico, "actualizado": now.strftime("%d/%m/%Y %H:%M"),
        }

    @classmethod
    def fetch_campeon_del_siglo_weather(cls, next_match: Optional[Dict[str, Any]] = None, fresh_ttl: Optional[int] = None) -> Dict[str, Any]:
        url = (
            "https://api.open-meteo.com/v1/forecast?latitude=-34.7969&longitude=-56.0672"
            "&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m"
            "&hourly=temperature_2m,apparent_temperature,precipitation_probability,weather_code,wind_speed_10m"
            "&forecast_days=7&timezone=America%2FMontevideo"
        )
        data = ManyaHttp.fetch_json(url, timeout=10, retries=3, cache_key="open_meteo_cds", fresh_ttl=fresh_ttl) or {}
        return cls.compute_weather_payload(data, next_match=next_match)

    @classmethod
    def fetch_match_summary_details(cls, event_id: str, fresh_ttl: Optional[int] = None) -> Dict[str, Any]:
        if not event_id or not str(event_id).isdigit():
            return {}
        summary = ManyaHttp.fetch_json(f"{SUMMARY_BASE_URL}{event_id}", timeout=10, retries=2, cache_key=f"espn_summary_{event_id}", fresh_ttl=fresh_ttl)
        if not summary:
            return {}
        detalles: Dict[str, Any] = {"goles": [], "tarjetas": [], "estadisticas": {}, "titulares_penarol": [], "suplentes_penarol": [], "titulares_rival": []}
        for ke in summary.get("keyEvents", []):
            ev_type = (ke.get("type") or {}).get("text", "").lower()
            entry = {"minuto": (ke.get("clock") or {}).get("displayValue", ""), "texto": _normalize_espn_event_text(ke.get("text", "")), "equipo": normalize_team_name((ke.get("team") or {}).get("displayName", ""))}
            if "goal" in ev_type or "gol" in ev_type:
                detalles["goles"].append(entry)
            elif "card" in ev_type or "tarjeta" in ev_type:
                detalles["tarjetas"].append(entry)
        for r in summary.get("rosters", []):
            es_pen = str((r.get("team") or {}).get("id", "")) in PENAROL_IDS or "penarol" in strip_accents_lower((r.get("team") or {}).get("displayName", ""))
            for ath in r.get("roster", []):
                raw_p = (ath.get("athlete") or {}).get("displayName", "")
                p_name = ESPN_PLAYER_ALIAS_DISPLAY.get(raw_p.lower().strip(), raw_p)
                is_sub = ath.get("subbedIn", False) or ath.get("starter", True) is False
                p_entry = f"#{ath.get('jersey', '')} {p_name} ({(ath.get('position') or {}).get('abbreviation', '')})".strip()
                if es_pen:
                    (detalles["suplentes_penarol"] if is_sub else detalles["titulares_penarol"]).append(p_entry)
                elif not is_sub:
                    detalles["titulares_rival"].append(p_entry)
        for ts in (summary.get("boxscore") or {}).get("teams", []):
            stats_dict = {s.get("label"): s.get("displayValue") for s in ts.get("statistics", []) if s.get("label")}
            if stats_dict:
                detalles["estadisticas"][normalize_team_name((ts.get("team") or {}).get("displayName", ""))] = stats_dict
        return detalles

    @staticmethod
    def _timeline_sort_key(e: Dict[str, Any]) -> Tuple[int, int]:
        if e.get("tipo") == "inicio":
            return (0, 0)
        if e.get("tipo") == "final":
            return (999, 0)
        nums = re.findall(r"\d+", str(e.get("minuto", "")))
        if not nums:
            return (50, 0)
        return (int(nums[0]), int(nums[1]) if len(nums) > 1 else 0)

    @classmethod
    def build_match_timeline(cls, match: Dict[str, Any], summary_adv: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not match:
            return []
        loc, vis = match.get("local") or {}, match.get("visitante") or {}
        marcador = f"{loc.get('nombre', 'Peñarol')} {loc.get('goles', '0')} - {vis.get('goles', '0')} {vis.get('nombre', 'Rival')}"
        estadio = match.get("estadio", "Estadio Campeón del Siglo")
        juez = match.get("juez", "")
        eventos: List[Dict[str, Any]] = [{
            "minuto": "1'", "icono": "🟢", "tipo": "inicio",
            "titulo": f"Comenzó el partido en {estadio}",
            "descripcion": f"Rueda la pelota para {loc.get('nombre')} vs {vis.get('nombre')} por {match.get('torneo', 'Campeonato Uruguayo')}" + (f" (Árbitro: {juez})." if juez else "."),
        }]
        goles_espn = (summary_adv or {}).get("goles", [])
        if goles_espn:
            for g in goles_espn:
                txt_g = _normalize_espn_event_text(g.get("texto", ""))
                es_pen_g = "penarol" in strip_accents_lower(txt_g) or "penarol" in strip_accents_lower(g.get("equipo", ""))
                eventos.append({
                    "minuto": g.get("minuto", ""), "icono": "⚽",
                    "tipo": "gol_penarol" if es_pen_g else "gol_rival",
                    "titulo": "¡GOOOL DE PEÑAROL!" if es_pen_g else f"Gol de {g.get('equipo', 'Rival')}",
                    "descripcion": txt_g,
                })
        elif match.get("goles_texto"):
            eventos.append({"minuto": "GOLES", "icono": "⚽", "tipo": "gol_penarol", "titulo": "Goles del encuentro (1891 BD)", "descripcion": match["goles_texto"]})

        for c in match.get("cambios_1891", [])[:5]:
            eventos.append({"minuto": c["minuto"], "icono": "🔄", "tipo": "cambio", "titulo": "Variante en Peñarol", "descripcion": f"Ingresó {c['entra']} en lugar de {c['sale']}."})

        if match.get("completado") or match.get("state") == "post":
            eventos.append({
                "minuto": "90'", "icono": "🏁", "tipo": "final",
                "titulo": f"Final del partido: {marcador}",
                "descripcion": match.get("observacion_oficial") or f"Pitazo final en {estadio}. Resultado definitivo: {marcador}.",
            })
        eventos.sort(key=cls._timeline_sort_key)
        return eventos

    @classmethod
    def _load_1891_season_stats_and_dobs(cls, year: int, fresh_ttl: Optional[int] = None) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str]]:
        stats_by_norm: Dict[str, Dict[str, Any]] = {}
        dob_cache: Dict[str, str] = ManyaHttp.read_cache("1891_player_dobs") or {}
        if not isinstance(dob_cache, dict):
            dob_cache = {}
        tp = ManyaHttp.call_1891_mcp("get_tournament_players", {"tournamentId": 1, "year": year, "limit": 50}, timeout=12, retries=2, cache_key=f"1891_tournament_players_{year}", fresh_ttl=fresh_ttl)
        missing_pids = []
        for r in (tp or {}).get("data", {}).get("results", []) or []:
            nom = str(r.get("nombre") or "").replace("\u00a0", " ").strip()
            if not nom:
                continue
            nk = strip_accents_lower(nom)
            entry = {
                "id_1891": r.get("id_jugador"), "nombre_1891": nom,
                "pj_2026": int(r.get("partidos_jugados") or 0), "minutos_2026": int(r.get("minutos") or 0),
                "goles_2026": int(r.get("goles") or 0), "amarillas_2026": int(r.get("amarilla") or 0), "rojas_2026": int(r.get("roja") or 0),
            }
            stats_by_norm[nk] = entry
            if nk == "luis angulo":
                stats_by_norm["luis miguel angulo"] = entry
            if entry["id_1891"] and nk not in dob_cache and entry["minutos_2026"] > 0:
                missing_pids.append((nk, int(entry["id_1891"])))

        if missing_pids:
            with ThreadPoolExecutor(max_workers=6) as ex:
                futs = {ex.submit(ManyaHttp.call_1891_mcp, "get_player", {"id": pid}, 8, 1): nk for nk, pid in missing_pids}
                for fut, nk in futs.items():
                    perf = ((fut.result() or {}).get("data") or {}).get("player", {}).get("perfil", {}) or {}
                    dob_raw = (perf.get("fecha_nacimiento") or "")[:10]
                    if _DOB_RE.match(dob_raw):
                        dob_cache[nk] = dob_raw
                        if nk == "luis angulo":
                            dob_cache["luis miguel angulo"] = dob_raw
            ManyaHttp.write_cache("1891_player_dobs", dob_cache)
        return stats_by_norm, dob_cache

    @classmethod
    def _compute_player_rating_and_status(
        cls, linea: str, titular_ideal: bool, titular_ultimo_1891: bool, pj: int, minutos: int, goles: int, edad: int,
    ) -> Tuple[float, str]:
        minutos = max(0, int(minutos))
        goles = max(0, int(goles))
        score = 6.9 + min(0.95, (minutos / 3000.0) * 0.95)
        score += min(0.60, goles * (0.08 if linea in ("defensa", "volante") else 0.045))
        if titular_ultimo_1891:
            score += 0.25
        if titular_ideal:
            score += 0.20
        rating = round(max(6.8, min(8.9, score)), 1)
        if titular_ultimo_1891:
            estatus = "Titular último 11"
        elif titular_ideal or minutos >= 1800:
            estatus = "Referente del plantel"
        elif edad <= 21 and pj < 12:
            estatus = "Juvenil proyectado"
        else:
            estatus = "Relevo / Rotación"
        return rating, estatus

    @classmethod
    def sync_squad_2026_from_espn(cls, last_match: Optional[Dict[str, Any]] = None, fresh_ttl: Optional[int] = None) -> bool:
        now_uy = datetime.now(UY_TZ)
        today_date = now_uy.date()
        with ThreadPoolExecutor(max_workers=2) as ex:
            f_roster = ex.submit(ManyaHttp.fetch_json, TEAM_ROSTER_URL, 12, 3, "espn_roster_2683", fresh_ttl)
            f_1891 = ex.submit(cls._load_1891_season_stats_and_dobs, now_uy.year, fresh_ttl)
            athletes = (f_roster.result() or {}).get("athletes", [])
            stats_1891, dob_1891 = f_1891.result()
        if len(athletes) < 15:
            return False

        raw_ultimo = (last_match or {}).get("alineacion_1891", []) or []
        if len(raw_ultimo) != 11:
            prev_squad = read_json(DATA_DIR / "squad_2026.json", {})
            prev_ult = prev_squad.get("ultimo_once_1891", []) if isinstance(prev_squad, dict) else []
            if len(prev_ult) == 11:
                raw_ultimo = prev_ult
        ultimo_set = {strip_accents_lower(n) for n in raw_ultimo if n}
        pos_map = {"G": ("ARQ", "portero"), "D": ("DFC", "defensa"), "M": ("MC", "volante"), "F": ("DC", "ataque")}
        pref_set = set(_PREFERRED_11)
        players_by_name, used_jerseys, next_free = {}, set(), 50

        for ath in athletes:
            raw_name = (ath.get("displayName") or "").replace("\u00a0", " ").strip()
            if not raw_name:
                continue
            clean_name = ESPN_PLAYER_ALIAS_DISPLAY.get(raw_name.lower(), raw_name)
            key_clean, norm_clean = clean_name.lower(), strip_accents_lower(clean_name)
            pos_es, linea = pos_map.get((ath.get("position") or {}).get("abbreviation", "M"), ("MC", "volante"))
            j_raw = str(ath.get("jersey", ""))
            jersey = int(j_raw) if j_raw.isdigit() else 0
            if key_clean in _FINE_ROLES:
                pos_es, linea, def_num = _FINE_ROLES[key_clean]
                jersey = jersey or def_num
            if jersey <= 0 or jersey in used_jerseys:
                while next_free in used_jerseys:
                    next_free += 1
                jersey = next_free
            used_jerseys.add(jersey)

            espn_dob = (ath.get("dateOfBirth") or "")[:10]
            auth_dob = dob_1891.get(norm_clean) or VERIFIED_DOB_OVERRIDES.get(norm_clean) or (espn_dob if _DOB_RE.match(espn_dob) else "")
            edad_calc = _calc_age_from_dob(auth_dob, ref_date=today_date)
            if edad_calc is None:
                try:
                    edad_calc = max(16, min(45, int(ath.get("age") or 26)))
                except Exception:
                    edad_calc = 26

            st = stats_1891.get(norm_clean, {})
            pj, mins, gols = int(st.get("pj_2026", 0)), int(st.get("minutos_2026", 0)), int(st.get("goles_2026", 0))
            es_tit_1891 = norm_clean in ultimo_set
            rating, estatus = cls._compute_player_rating_and_status(linea, key_clean in pref_set, es_tit_1891, pj, mins, gols, edad_calc)
            players_by_name[key_clean] = {
                "id": _SLUG_RE.sub("_", norm_clean).strip("_"), "numero": jersey, "nombre": clean_name,
                "posicion": pos_es, "linea": linea, "titular": False, "titular_ultimo_1891": es_tit_1891,
                "edad": edad_calc, "fecha_nacimiento": auth_dob, "pj_2026": pj, "minutos_2026": mins,
                "goles_2026": gols, "estatus": estatus, "rating": rating,
            }

        titulares = [{**players_by_name[k], "titular": True} for k in _PREFERRED_11 if k in players_by_name]
        used_keys = {k for k in _PREFERRED_11 if k in players_by_name}
        suplentes = []
        for bk in _BENCH_PRIORITY:
            if bk in players_by_name and bk not in used_keys:
                suplentes.append({**players_by_name[bk], "titular": False})
                used_keys.add(bk)
        for k, p in players_by_name.items():
            if k not in used_keys and len(suplentes) < 15:
                suplentes.append({**p, "titular": False})
        if len(titulares) < 11:
            return False

        norm_disp = {strip_accents_lower(p["nombre"]): p["nombre"] for p in (titulares + suplentes)}
        resolved_ultimo = [norm_disp[strip_accents_lower(n)] for n in raw_ultimo if strip_accents_lower(n) in norm_disp]
        if len(resolved_ultimo) != 11:
            resolved_ultimo = [p["nombre"] for p in titulares[:11]]
            res_set = {strip_accents_lower(n) for n in resolved_ultimo}
            for p in titulares + suplentes:
                p["titular_ultimo_1891"] = strip_accents_lower(p["nombre"]) in res_set
        write_json(DATA_DIR / "squad_2026.json", {
            "actualizado": now_uy.strftime("%d/%m/%Y %H:%M"),
            "schema_version": "11.0",
            "fuente": "ESPN Official Roster API + 1891 BD (Estadísticas 2026, DOB verificadas y Último 11 oficial)",
            "director_tecnico": {
                "nombre": "Diego Aguirre", "apodo": "La Fiera", "esquema_preferido": "4-2-3-1",
                "hitos": "Campeón de América como jugador (1987, gol en el min. 120), finalista de América (2011), semifinalista (2024) y Campeón de la Tabla Anual 2026.",
            },
            "ultimo_once_1891": resolved_ultimo,
            "jugadores": titulares + suplentes,
        })
        return True

    @classmethod
    def descomponer_horario_partido(cls, match_data: dict) -> Tuple[str, str]:
        if not match_data:
            return "20:00 hs", "Próxima fecha"
        f_iso = match_data.get("fecha_iso", "")
        if f_iso:
            try:
                dt = datetime.fromisoformat(f_iso.replace("Z", "+00:00")).astimezone(UY_TZ)
                return dt.strftime("%H:%M hs"), f"{DIAS_SEMANA[dt.weekday()]} {dt.strftime('%d/%m/%Y')}"
            except Exception:
                pass
        return "20:00 hs", match_data.get("fecha_legible", "A confirmar")

    @classmethod
    def generate_updated_live_status(cls, fresh_ttl: Optional[int] = None) -> Dict[str, Any]:
        """Generates data/live_status.json (schema v11.0) using parallel HTTP waves."""
        now_uy = datetime.now(UY_TZ)
        with ThreadPoolExecutor(max_workers=6) as ex:
            f_sched = ex.submit(cls.fetch_penarol_schedule, fresh_ttl)
            f_clau = ex.submit(cls.fetch_standings, fresh_ttl)
            f_lib = ex.submit(cls.fetch_libertadores_standings, fresh_ttl)
            f_weather_raw = ex.submit(
                ManyaHttp.fetch_json,
                "https://api.open-meteo.com/v1/forecast?latitude=-34.7969&longitude=-56.0672"
                "&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m"
                "&hourly=temperature_2m,apparent_temperature,precipitation_probability,weather_code,wind_speed_10m"
                "&forecast_days=7&timezone=America%2FMontevideo",
                10, 3, "open_meteo_cds", fresh_ttl,
            )
            schedule = f_sched.result()
            tabla_clausura = f_clau.result()
            libertadores_info = f_lib.result()
            weather_raw = f_weather_raw.result() or {}

        recent_completed = cls.get_recent_completed_matches(schedule=schedule, limit=5)
        last_match = recent_completed[0] if recent_completed else {}
        clau_lider = tabla_clausura[0]["equipo"] if tabla_clausura else "Liverpool"
        clau_lider_id = str(tabla_clausura[0].get("team_id", "")) if tabla_clausura else ""
        apertura_lider = "Racing"

        with ThreadPoolExecutor(max_workers=5) as ex:
            f_next = ex.submit(cls.get_today_or_next_match, schedule, fresh_ttl)
            f_anual = ex.submit(cls.fetch_tabla_anual_auf, tabla_clausura, fresh_ttl)
            f_enrich = ex.submit(cls._enrich_match_with_1891, last_match, fresh_ttl) if last_match else None
            f_semi = ex.submit(cls._detect_playoff_semifinal_espn, apertura_lider, clau_lider, clau_lider_id, (last_match.get("fecha_iso") or "2026-11-20")[:10], fresh_ttl)
            match_today_or_next, raw_fase = f_next.result()
            tabla_anual = f_anual.result()
            if f_enrich is not None:
                last_match = f_enrich.result()
                recent_completed[0] = last_match
            semifinal_info = f_semi.result()

        # Infer semifinal winner from Peñarol's official final opponent if ESPN didn't flag winner
        if not semifinal_info.get("ganador") and match_today_or_next and match_today_or_next.get("es_partido_oficial_espn"):
            opp = match_today_or_next["visitante"]["nombre"] if match_today_or_next["local"]["es_penarol"] else match_today_or_next["local"]["nombre"]
            if strip_accents_lower(opp) in {strip_accents_lower(apertura_lider), strip_accents_lower(clau_lider)}:
                semifinal_info["ganador"] = opp

        try:
            cls.sync_squad_2026_from_espn(last_match=last_match, fresh_ttl=fresh_ttl)
        except Exception as ex_sq:
            logger.warning(f"[MatchEngine] Aviso sincronizando plantel: {ex_sq}")

        pen_anual = next((r for r in tabla_anual if r.get("es_penarol")), {"pts": 69, "dg": "+27", "pj": 37, "pos": 1})
        pen_clausura = next((r for r in tabla_clausura if r.get("es_penarol")), {"pts": 26, "dg": "+11", "pj": 15, "pos": 4})

        horas_desde_ultimo = 999.0
        if last_match and last_match.get("fecha_iso"):
            try:
                fin_dt = datetime.fromisoformat(last_match["fecha_iso"].replace("Z", "+00:00")).astimezone(UY_TZ) + timedelta(hours=2)
                horas_desde_ultimo = max(0.0, (now_uy - fin_dt).total_seconds() / 3600.0)
            except Exception:
                pass

        final_completada = cls._is_season_final_completed(last_match)
        if match_today_or_next and not match_today_or_next.get("completado"):
            proximo_partido = dict(match_today_or_next)
            if "final" in (proximo_partido.get("torneo") or "").lower():
                proximo_partido["es_definicion_final"] = True
        elif final_completada and last_match:
            proximo_partido = cls._build_offseason_horizon_match(last_match, tabla_anual, now_uy=now_uy)
        else:
            proximo_partido = cls._build_playoff_horizon_match(tabla_anual, tabla_clausura, semifinal_info=semifinal_info, now_uy=now_uy)

        weather = cls.compute_weather_payload(weather_raw, next_match=proximo_partido, now_uy=now_uy)
        fase, estado_ciclo = compute_match_phase(raw_fase, bool(match_today_or_next), horas_desde_ultimo, bool(last_match))

        if fase == "EN_VIVO":
            partido_activo = {**match_today_or_next, "es_hoy": True, "fase": "EN_VIVO"}
            summary_adv = cls.fetch_match_summary_details(partido_activo.get("event_id", ""), fresh_ttl=fresh_ttl)
            partido_activo["detalles_avanzados"] = summary_adv
            alerta_banner = f"🔴 EN VIVO AHORA: {partido_activo['local']['nombre']} {partido_activo['local']['goles']} - {partido_activo['visitante']['goles']} {partido_activo['visitante']['nombre']} ({partido_activo.get('minuto_reloj', '1T')})"
        elif fase == "POST_PARTIDO":
            partido_activo = {**last_match, "es_hoy": False, "fase": "POST_PARTIDO"}
            summary_adv = cls.fetch_match_summary_details(partido_activo.get("event_id", ""), fresh_ttl=fresh_ttl)
            partido_activo["detalles_avanzados"] = summary_adv
            goles_str = f" • ⚽ {last_match['goles_texto']}" if last_match.get("goles_texto") else ""
            obs_tag = " • 🏆 CAMPEÓN DE LA TABLA ANUAL" if "anual" in last_match.get("observacion_oficial", "").lower() else ""
            alerta_banner = f"🏁 FINALIZADO: {last_match['local']['nombre']} {last_match['local']['goles']} - {last_match['visitante']['goles']} {last_match['visitante']['nombre']}{obs_tag} ({pen_anual['pts']} pts){goles_str}"
        else:
            es_hoy_prox = False
            if proximo_partido.get("fecha_iso"):
                try:
                    es_hoy_prox = datetime.fromisoformat(proximo_partido["fecha_iso"].replace("Z", "+00:00")).astimezone(UY_TZ).date() == now_uy.date()
                except Exception:
                    es_hoy_prox = False
            proximo_partido["es_hoy"] = es_hoy_prox
            partido_activo = {**proximo_partido, "es_hoy": es_hoy_prox, "fase": "PREVIA"}
            summary_adv = cls.fetch_match_summary_details(partido_activo.get("event_id", ""), fresh_ttl=fresh_ttl)
            partido_activo["detalles_avanzados"] = summary_adv
            hora_str, dia_str = cls.descomponer_horario_partido(proximo_partido)
            tv_ch = proximo_partido.get("tv") or "VTV Plus / Disney+ Premium"
            est_nom = proximo_partido.get("estadio") or "Estadio Campeón del Siglo"
            if es_hoy_prox:
                alerta_banner = f"🟡⚫ ¡HOY JUEGA PEÑAROL! {proximo_partido.get('nombre')} a las {hora_str} en {est_nom} • {tv_ch}."
            elif proximo_partido.get("es_temporada_cerrada"):
                if proximo_partido.get("campeon_uruguayo"):
                    alerta_banner = f"🏆 ¡PEÑAROL CAMPEÓN URUGUAYO {now_uy.year}! ({proximo_partido.get('marcador_final')}) • Campeón Anual ({pen_anual['pts']} pts) • Clasificado directo a Fase de Grupos Copa Libertadores {now_uy.year + 1}."
                else:
                    alerta_banner = f"🏆 Temporada {now_uy.year} finalizada (Tabla Anual #{pen_anual['pos']} • {pen_anual['pts']} pts) • Clasificado directo a Fase de Grupos Copa Libertadores {now_uy.year + 1}."
            elif proximo_partido.get("es_definicion_final") and not proximo_partido.get("es_partido_oficial_espn"):
                semi_desc = semifinal_info.get("ganador") or f"ganador de {semifinal_info.get('equipos', f'{apertura_lider} vs {clau_lider}')}"
                alerta_banner = f"🏆 ¡PEÑAROL CAMPEÓN DE LA TABLA ANUAL ({pen_anual['pts']} PTS)! Clasificado directo a la Gran Final del Uruguayo 2026 (rival: {semi_desc})."
            else:
                alerta_banner = f"⚡ PRÓXIMO PARTIDO: {proximo_partido.get('nombre')} el {dia_str} a las {hora_str} ({est_nom}) • {tv_ch}."

        timeline_src = partido_activo if fase in ("EN_VIVO", "POST_PARTIDO") else last_match
        timeline_sum = summary_adv if fase in ("EN_VIVO", "POST_PARTIDO") else cls.fetch_match_summary_details((last_match or {}).get("event_id", ""), fresh_ttl=fresh_ttl)
        minuto_a_minuto = cls.build_match_timeline(timeline_src, timeline_sum)

        loc_a, vis_a = partido_activo.get("local") or {}, partido_activo.get("visitante") or {}
        rival_nom = loc_a.get("nombre") if not loc_a.get("es_penarol") else vis_a.get("nombre")
        if not rival_nom or "ganador" in rival_nom.lower():
            rival_nom = semifinal_info.get("ganador") or clau_lider
        try:
            from manya_rival_intelligence import resolver_meta_rival
            rival_slug = resolver_meta_rival(rival_nom).get("slug", _SLUG_RE.sub("_", strip_accents_lower(rival_nom)).strip("_"))
        except Exception:
            rival_slug = _SLUG_RE.sub("_", strip_accents_lower(rival_nom)).strip("_")

        campeon_anual = bool(pen_clausura.get("pj", 0) >= 15 and pen_anual.get("pos") == 1)
        torneo_defecto = "anual" if campeon_anual else "clausura"
        tablas_camp = [
            {"id": "anual", "nombre": "Tabla Anual Acumulada Oficial (AUF)", "nombre_corto": "Tabla Anual", "icono": "🏆", "badge": f"Campeón Anual • {pen_anual['pts']} pts" if campeon_anual else f"#{pen_anual['pos']} • {pen_anual['pts']} pts", "es_proximo": torneo_defecto == "anual", "datos": tabla_anual},
            {"id": "clausura", "nombre": "Torneo Clausura 2026", "nombre_corto": "Torneo Clausura", "icono": "⚽", "badge": f"Fecha {pen_clausura.get('pj', 15)} • {pen_clausura.get('pts', 26)} pts", "es_proximo": torneo_defecto == "clausura", "datos": tabla_clausura},
            {"id": "libertadores", "nombre": libertadores_info.get("nombre", "Copa CONMEBOL Libertadores"), "nombre_corto": "Copa Libertadores", "icono": "🌎", "badge": "CONMEBOL 2026", "es_proximo": False, "datos": libertadores_info.get("datos", [])},
        ]
        semi_lbl = f"{semifinal_info['marcador']} ({'Finalizado' if semifinal_info.get('completado') else 'En juego'})" if semifinal_info.get("marcador") else f"{apertura_lider} (Campeón Apertura) vs {clau_lider} (Campeón Clausura)"
        if final_completada and last_match:
            loc_l, vis_l = last_match.get("local") or {}, last_match.get("visitante") or {}
            finales_lbl = f"FINALIZADO: {loc_l.get('nombre', 'Peñarol')} {loc_l.get('goles', '1')} - {vis_l.get('goles', '0')} {vis_l.get('nombre', rival_nom)} ({last_match.get('fecha_legible', '06/12/2026')})"
        else:
            finales_lbl = f"{proximo_partido['nombre']} • {proximo_partido['fecha_legible']}" if proximo_partido.get("es_partido_oficial_espn") else f"Peñarol (Campeón Tabla Anual) vs {semifinal_info.get('ganador') or 'Ganador Semifinal'} — Ida: Jueves 3/12 • Vuelta: Domingo 6/12"

        doc_live = {
            "actualizado": now_uy.strftime("%d/%m/%Y %H:%M"), "schema_version": "11.0",
            "fase_partido": fase, "estado_ciclo_vida": estado_ciclo, "ventana_post_partido_horas": 48,
            "horas_desde_ultimo_partido": round(horas_desde_ultimo, 1),
            "rival_activo_nombre": rival_nom, "rival_activo_slug": rival_slug,
            "historial_file": "data/historial_activo.json", "alerta_banner": alerta_banner,
            "resumen_temporada": {
                "penarol_anual_pts": pen_anual.get("pts", 69), "penarol_anual_pos": pen_anual.get("pos", 1),
                "penarol_anual_pj": pen_anual.get("pj", 37), "penarol_anual_dg": pen_anual.get("dg", "+27"),
                "penarol_clausura_pts": pen_clausura.get("pts", 26), "penarol_clausura_pos": pen_clausura.get("pos", 4),
                "penarol_clausura_pj": pen_clausura.get("pj", 15), "campeon_anual": campeon_anual,
                "libertadores_2027": "Clasificado directo a Fase de Grupos (Uruguay 1)",
                "definicion_uruguayo": {
                    "semifinal": semi_lbl, "fecha_semifinal": semifinal_info.get("fecha_tentativa", "Domingo 29/11/2026"),
                    "semifinal_espn_event_id": semifinal_info.get("event_id", ""), "ganador_semifinal": semifinal_info.get("ganador", ""),
                    "finales": finales_lbl,
                },
            },
            "partido_activo": partido_activo, "proximo_partido": proximo_partido, "ultimo_partido": last_match or {},
            "ultimos_resultados": recent_completed, "proximos_partidos": [proximo_partido] if proximo_partido else [],
            "torneo_activo_id": torneo_defecto, "tabla_posiciones": tabla_anual if torneo_defecto == "anual" else tabla_clausura,
            "tabla_anual": tabla_anual, "tabla_clausura": tabla_clausura, "tabla_libertadores": libertadores_info.get("datos", []),
            "tablas_campeonatos": tablas_camp, "clima_campeon_del_siglo": weather,
            "minuto_a_minuto": minuto_a_minuto, "minuto_a_minuto_event_id": (timeline_src or {}).get("event_id", ""),
            "blogger_live_url": "https://www.servicioti.com.uy/p/penarol-proximo-partido-radiografia.html",
        }
        write_json(DATA_DIR / "live_status.json", doc_live)
        logger.info(f"[MatchEngine] ✓ live_status.json ({fase} | Anual #{pen_anual.get('pos')} {pen_anual.get('pts')} pts | Activo: {partido_activo.get('nombre')})")
        return doc_live


if __name__ == "__main__":
    s = ManyaMatchEngine.generate_updated_live_status()
    print(f"OK | Fase={s['fase_partido']} | Anual={s['resumen_temporada']['penarol_anual_pts']}pts | Activo={s['partido_activo']['nombre']}")
