# -*- coding: utf-8 -*-
"""
Property-Based Testing Suite (Hypothesis + Pytest) — Manya ServicioTI v11.0
Maps every historical production bug & formally discovered counterexample to executable invariants.
"""

import html
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

AUTOMATION_DIR = Path(__file__).resolve().parent
if str(AUTOMATION_DIR) not in sys.path:
    sys.path.insert(0, str(AUTOMATION_DIR))

from blogger_manya_publisher import build_article_html, build_historic_page_html
from generar_cronica_gemini_narrativa import (
    _passes_editorial_guards,
    construir_cronica_certificada_determinista,
)
from manya_anti_collision import (
    CentralAutomationLock,
    LockAcquisitionError,
    ManyaBloggerCatalog,
    ScheduleSafety,
)
from manya_core import ManyaDirectoryRegistry, UY_TZ, strip_accents_lower
from manya_logging import get_manya_logger
from manya_match_engine import (
    ManyaMatchEngine,
    _build_fan_weather_tip,
    _calc_age_from_dob,
    _fmt_dg,
    _parse_int_dg,
    compute_match_phase,
    normalize_team_name,
    resolve_team_crest,
    sort_standings_rows,
)
from manya_rival_intelligence import _build_duels, compute_h2h_summary
from manya_sports_press import ManyaSportsPressService
from sync_manya_hub import _strip_volatile_keys, render_ssr_html

SETTINGS = settings(max_examples=80, deadline=None, suppress_health_check=[HealthCheck.too_slow])
WEEKDAYS_ES = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")
MEDIA_SUFFIXES = ["Ovación", "El País", "Referí", "El Observador", "Tenfield", "FútbolUy", "ESPN", "ESPN Deportes"]
SAFE_TEXT = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), min_size=0, max_size=80)


# 1. UY_TZ & es_hoy temporal shield (Bugs: efc829e, c141d6a, 34ca04a + Counterexample #4)
@SETTINGS
@given(
    offset_hours=st.integers(min_value=-12, max_value=14),
    delta_hours=st.integers(min_value=-96, max_value=96),
)
def test_prop_es_hoy_exact_uy_calendar_equivalence(offset_hours, delta_hours):
    now_uy = datetime(2026, 11, 30, 12, 0, tzinfo=UY_TZ)
    ev_utc = (now_uy + timedelta(hours=delta_hours)).astimezone(timezone(timedelta(hours=offset_hours)))
    ev = {
        "id": "999", "date": ev_utc.isoformat(),
        "competitions": [{"competitors": [
            {"homeAway": "home", "team": {"id": "7633", "displayName": "Peñarol"}, "score": "0"},
            {"homeAway": "away", "team": {"id": "7635", "displayName": "Liverpool"}, "score": "0"},
        ], "status": {"type": {"state": "pre", "description": "Scheduled"}}}],
    }
    parsed = ManyaMatchEngine._parse_espn_event(ev, now_uy=now_uy)
    expected = (ev_utc.astimezone(UY_TZ).date() == now_uy.date())
    assert parsed["es_hoy"] is expected


@SETTINGS
@given(bad_date=st.one_of(st.none(), st.just(""), st.text(min_size=1, max_size=20).filter(lambda s: "2026" not in s)))
def test_prop_es_hoy_never_true_on_missing_or_invalid_date(bad_date):
    ev = {"id": "bad", "date": bad_date or "", "competitions": [{"competitors": [
        {"homeAway": "home", "team": {"id": "7633", "displayName": "Peñarol"}},
        {"homeAway": "away", "team": {"id": "1", "displayName": "Rival"}},
    ], "status": {"type": {"state": "pre"}}}]}
    parsed = ManyaMatchEngine._parse_espn_event(ev, now_uy=datetime(2026, 11, 30, 12, 0, tzinfo=UY_TZ))
    assert parsed["es_hoy"] is False


# 2. Match lifecycle state machine totality, determinism & 48h window (Bugs: 2f12c86, f0d44d2)
@SETTINGS
@given(
    raw_fase=st.sampled_from(["EN_VIVO", "PREVIA", "POST_PARTIDO", "SIN_PARTIDO", "UNKNOWN"]),
    has_next=st.booleans(),
    hours=st.floats(min_value=-10.0, max_value=500.0, allow_nan=False, allow_infinity=False),
    has_last=st.booleans(),
)
def test_prop_match_phase_state_machine(raw_fase, has_next, hours, has_last):
    fase, ciclo = compute_match_phase(raw_fase, has_next, hours, has_last)
    assert fase in {"EN_VIVO", "POST_PARTIDO", "PREVIA"}
    assert ciclo in {"EN_VIVO", "POST_48H", "PREVIA"}
    assert compute_match_phase(raw_fase, has_next, hours, has_last) == (fase, ciclo)
    if raw_fase == "EN_VIVO" and has_next:
        assert (fase, ciclo) == ("EN_VIVO", "EN_VIVO")
    elif has_last and 0.0 <= hours <= 48.0:
        assert (fase, ciclo) == ("POST_PARTIDO", "POST_48H")
    else:
        assert (fase, ciclo) == ("PREVIA", "PREVIA")


# 3. Standings sorting & DG formatting (Bugs: 9ba874e, 8488521)
@SETTINGS
@given(
    rows=st.lists(
        st.fixed_dictionaries({
            "equipo": st.text(min_size=2, max_size=20),
            "pts": st.integers(min_value=0, max_value=110),
            "dg_num": st.integers(min_value=-60, max_value=80),
            "gf": st.integers(min_value=0, max_value=120),
        }),
        min_size=1, max_size=20,
    )
)
def test_prop_standings_sorting_and_ranks(rows):
    prepared = [{"equipo": r["equipo"], "pts": r["pts"], "dg": _fmt_dg(r["dg_num"]), "gf": r["gf"]} for r in rows]
    out = sort_standings_rows(prepared)
    assert [r["pos"] for r in out] == list(range(1, len(out) + 1))
    for a, b in zip(out, out[1:]):
        ka = (a["pts"], _parse_int_dg(a["dg"]), a["gf"])
        kb = (b["pts"], _parse_int_dg(b["dg"]), b["gf"])
        assert ka >= kb


@SETTINGS
@given(v=st.integers(min_value=-200, max_value=200))
def test_prop_fmt_dg_roundtrip(v):
    s = _fmt_dg(v)
    assert _parse_int_dg(s) == v
    assert s.startswith("+") if v > 0 else not s.startswith("+")


# 4. AUF lag reconciliation & playoff exclusion (Counterexample #5)
@SETTINGS
@given(
    gh=st.integers(min_value=0, max_value=6),
    ga=st.integers(min_value=0, max_value=6),
    is_playoff=st.booleans(),
)
def test_prop_reconcile_auf_lag_conservation_and_playoff_exclusion(gh, ga, is_playoff):
    ev = {"name": "Liverpool vs Racing", "season": {"slug": "playoffs" if is_playoff else "clausura"}, "competitions": [{"notes": [{"headline": "Semifinal" if is_playoff else "Fecha 15"}]}]}
    assert ManyaMatchEngine._is_regular_season_event(ev) is (not is_playoff)
    pj_start = 37 if is_playoff else 36
    tabla = [
        {"pos": 1, "equipo": "Peñarol", "pj": pj_start, "pg": 20, "pe": 6, "pp": pj_start - 26, "gf": 52, "gc": 25, "dg": "+27", "pts": 66, "es_penarol": True},
        {"pos": 2, "equipo": "Liverpool", "pj": pj_start, "pg": 18, "pe": 8, "pp": pj_start - 26, "gf": 45, "gc": 28, "dg": "+17", "pts": 62, "es_penarol": False},
    ]
    clausura = [{"equipo": "Peñarol", "pj": 15}, {"equipo": "Liverpool", "pj": 15}]
    recent = [{"event_id": "ev1", "t1": "Peñarol", "t2": "Liverpool", "g1": gh, "g2": ga}]
    out = ManyaMatchEngine.reconcile_auf_lag(tabla, clausura, recent)
    for row in out:
        assert row["pj"] == row["pg"] + row["pe"] + row["pp"]
        assert row["pts"] == 3 * row["pg"] + row["pe"]
        assert _parse_int_dg(row["dg"]) == row["gf"] - row["gc"]
        assert row["pj"] == 37


# 5. Knockout winner incl. penalties & dynamic weekday (Counterexamples #6 & #7)
@SETTINGS
@given(
    gl=st.integers(min_value=0, max_value=5),
    gv=st.integers(min_value=0, max_value=5),
    pl=st.integers(min_value=0, max_value=10),
    pv=st.integers(min_value=0, max_value=10),
)
def test_prop_knockout_winner_penalties(gl, gv, pl, pv):
    m = {
        "completado": True,
        "local": {"nombre": "Liverpool", "goles": str(gl), "shootout_score": pl},
        "visitante": {"nombre": "Racing", "goles": str(gv), "shootout_score": pv},
    }
    w = ManyaMatchEngine.resolve_knockout_winner(m)
    if gl > gv:
        assert w == "Liverpool"
    elif gv > gl:
        assert w == "Racing"
    elif pl > pv:
        assert w == "Liverpool"
    elif pv > pl:
        assert w == "Racing"
    else:
        assert w == ""


@SETTINGS
@given(day_offset=st.integers(min_value=18, max_value=365))
def test_prop_playoff_horizon_dynamic_weekday(day_offset):
    now_uy = datetime(2026, 11, 20, 12, 0, tzinfo=UY_TZ) + timedelta(days=day_offset)
    horizon = ManyaMatchEngine._build_playoff_horizon_match([], [], semifinal_info={}, now_uy=now_uy)
    expected_dt = now_uy + timedelta(days=7)
    assert WEEKDAYS_ES[expected_dt.weekday()] in horizon["fecha_legible"]


# 6. Team normalization idempotence, foreign club isolation & crest safety (Bugs: 2556f47, d04336c + Counterexample #8)
@SETTINGS
@given(name=st.text(min_size=0, max_size=60))
def test_prop_normalize_team_name_idempotent_and_crest_safe(name):
    n1 = normalize_team_name(name)
    n2 = normalize_team_name(n1)
    assert n1 == n2
    crest = resolve_team_crest(name)
    assert isinstance(crest, str) and len(crest) > 0
    assert crest.startswith(("assets/", "https://", "http://"))


@pytest.mark.parametrize("foreign,forbidden", [
    ("Cerro Porteño", "Cerro"),
    ("Club Cerro Porteño", "Cerro"),
    ("Atlético Nacional", "Nacional"),
    ("Racing Club de Avellaneda", "Racing"),
    ("River Plate (ARG)", "River Plate"),
    ("Liverpool FC (ENG)", "Liverpool"),
])
def test_prop_foreign_clubs_never_collide_with_uruguayan_clubs(foreign, forbidden):
    assert normalize_team_name(foreign) != forbidden


@SETTINGS
@given(variant=st.sampled_from(["Peñarol", "PEÑAROL", "Club Atlético Peñarol", "Penarol", "C.A. Peñarol"]))
def test_prop_penarol_crest_invariant(variant):
    assert resolve_team_crest(variant) == "assets/img/escudos/escudo_penarol.webp"


# 7. Rival isolation, 4 duels & H2H arithmetic (Bugs: bf53d66, 39015de, 544a663, e5b6af5)
@SETTINGS
@given(
    rival=st.text(alphabet=st.characters(whitelist_categories=("L", "Nd", "Zs")), min_size=3, max_size=25),
    pg=st.integers(min_value=0, max_value=300),
    pe=st.integers(min_value=0, max_value=200),
    pp=st.integers(min_value=0, max_value=200),
    gf=st.integers(min_value=0, max_value=800),
    gc=st.integers(min_value=0, max_value=800),
)
def test_prop_rival_duels_and_h2h_arithmetic(rival, pg, pe, pp, gf, gc):
    duels = _build_duels(rival.strip() or "Rival", "DT Test", "Estadio Test")
    assert len(duels) == 4
    assert len({d["zona_campo"] for d in duels}) == 4
    h2h = compute_h2h_summary(pg, pe, pp, gf, gc)
    assert h2h["partidos_jugados"] == pg + pe + pp
    assert _parse_int_dg(h2h["diferencia_goles"]) == gf - gc
    eff = float(h2h["efectividad_pct"].rstrip("%"))
    assert 0.0 <= eff <= 100.0


# 8. Player age (incl. leap day) & rating bounds/monotonicity (Bug: f8a4964 + Counterexample #20)
@SETTINGS
@given(
    year=st.integers(min_value=1950, max_value=2025),
    month=st.integers(min_value=1, max_value=12),
    day=st.integers(min_value=1, max_value=28),
)
def test_prop_calc_age_bounds_and_leap_day(year, month, day):
    ref = date(2026, 11, 30)
    age = _calc_age_from_dob(f"{year:04d}-{month:02d}-{day:02d}", ref_date=ref)
    raw = ref.year - year - ((ref.month, ref.day) < (month, day))
    assert age == (raw if 15 <= raw <= 48 else None)
    assert _calc_age_from_dob("2004-02-29", ref_date=date(2026, 2, 28)) == 21
    assert _calc_age_from_dob("2004-02-29", ref_date=date(2026, 3, 1)) == 22


@SETTINGS
@given(
    linea=st.sampled_from(["portero", "defensa", "volante", "ataque"]),
    tit_id=st.booleans(), tit_1891=st.booleans(),
    pj=st.integers(0, 50), mins=st.integers(0, 4500), goles=st.integers(0, 40), edad=st.integers(15, 45),
)
def test_prop_player_rating_bounds_and_monotonicity(linea, tit_id, tit_1891, pj, mins, goles, edad):
    r1, st1 = ManyaMatchEngine._compute_player_rating_and_status(linea, tit_id, tit_1891, pj, mins, goles, edad)
    r2, _ = ManyaMatchEngine._compute_player_rating_and_status(linea, tit_id, tit_1891, pj, mins + 400, goles + 2, edad)
    assert 6.8 <= r1 <= 8.9
    assert 6.8 <= r2 <= 8.9
    assert r2 >= r1
    assert isinstance(st1, str) and len(st1) > 0


# 9, 10, 11, 12. Press suffix cleaning, symmetry, SWAR==DP exactness & blacklist (Bug: f8a4964 + Counterexamples #9, #10)
@SETTINGS
@given(
    base=st.text(alphabet="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 áéíóúñ", min_size=12, max_size=50).filter(lambda s: s.strip() and " - " not in s and " | " not in s),
    suffixes=st.lists(st.sampled_from(MEDIA_SUFFIXES), min_size=0, max_size=5),
)
def test_prop_clean_google_title_idempotent_and_preserves_subtitles(base, suffixes):
    raw = base.strip() + "".join(f" - {s}" for s in suffixes)
    t1, src1 = ManyaSportsPressService._clean_google_title_and_source(raw, "Prensa")
    t2, _ = ManyaSportsPressService._clean_google_title_and_source(t1, src1)
    assert t1 == t2
    # Non-media editorial subtitle must NOT be destroyed
    with_sub = f"{base.strip()} - Doblete de Arezo"
    kept, _ = ManyaSportsPressService._clean_google_title_and_source(with_sub, "Prensa")
    assert "Doblete de Arezo" in kept


@SETTINGS
@given(
    a=st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789 ", min_size=5, max_size=60),
    b=st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789 ", min_size=5, max_size=60),
)
def test_prop_similarity_strict_symmetry_and_reflexivity(a, b):
    na = ManyaSportsPressService._normalize_title_for_dedup(a)
    nb = ManyaSportsPressService._normalize_title_for_dedup(b)
    ta = ManyaSportsPressService._title_tokens_for_dedup(na)
    tb = ManyaSportsPressService._title_tokens_for_dedup(nb)
    assert ManyaSportsPressService._is_similar_title(na, ta, nb, tb) == ManyaSportsPressService._is_similar_title(nb, tb, na, ta)
    if na:
        assert ManyaSportsPressService._is_similar_title(na, ta, na, ta) is True


@SETTINGS
@given(
    titles=st.lists(
        st.text(alphabet="penarol aguirre arezo fernandez liverpool racing final anual 2026 ", min_size=15, max_size=55),
        min_size=1, max_size=18,
    )
)
def test_prop_swar_dedup_matches_bruteforce_oracle_and_is_idempotent(titles):
    items = [
        {"titulo": t, "url": f"https://example.com/{i}", "timestamp": 1000 + i, "peso": 1.0}
        for i, t in enumerate(titles)
    ]
    fast = ManyaSportsPressService.deduplicar_noticias(items, similarity_threshold=0.72)

    # Brute-force reference oracle using pairwise _is_similar_title
    ordered = sorted(items, key=lambda x: (x["timestamp"], x["peso"]), reverse=True)
    oracle, seen_u, seen_n, kept_meta = [], set(), set(), []
    for it in ordered:
        uk = it["url"].strip().lower()
        if uk in seen_u:
            continue
        nt = ManyaSportsPressService._normalize_title_for_dedup(it["titulo"])
        if not nt or nt in seen_n:
            continue
        tk = ManyaSportsPressService._title_tokens_for_dedup(nt)
        if any(ManyaSportsPressService._is_similar_title(nt, tk, pn, pt, 0.72) for pn, pt in kept_meta):
            continue
        seen_u.add(uk); seen_n.add(nt); kept_meta.append((nt, tk)); oracle.append(it)

    assert [x["url"] for x in fast] == [x["url"] for x in oracle]
    assert len(fast) <= len(items)
    # Idempotence
    assert [x["url"] for x in ManyaSportsPressService.deduplicar_noticias(fast, 0.72)] == [x["url"] for x in fast]


@SETTINGS
@given(bad=st.sampled_from(["básquetbol", "femenino", "sub-17", "rugby", "futsal", "handball"]))
def test_prop_press_blacklist_rejects_other_sports(bad):
    assert ManyaSportsPressService._es_noticia_valida_penarol(f"Peñarol ganó el clásico de {bad} en el Palacio") is False
    assert ManyaSportsPressService._es_noticia_valida_penarol("Peñarol ganó") is False


# 13. Editorial anti-disclaimer, ex-player & es_hoy guards (Bugs: 235595b, c725448)
@SETTINGS
@given(
    fase=st.sampled_from(["PREVIA", "POST_PARTIDO"]),
    es_hoy=st.booleans(),
    pts=st.integers(50, 95),
)
def test_prop_deterministic_editorial_always_passes_guards(fase, es_hoy, pts):
    live = {
        "fase_partido": fase,
        "resumen_temporada": {"penarol_anual_pts": pts, "penarol_anual_dg": "+27", "penarol_anual_pos": 1, "campeon_anual": True},
        "partido_activo": {"nombre": "Liverpool vs Peñarol", "es_hoy": es_hoy, "fecha_legible": "Jueves 3 de Diciembre • 20:00 hs", "estadio": "Estadio Campeón del Siglo", "local": {"nombre": "Liverpool", "goles": "1"}, "visitante": {"nombre": "Peñarol", "goles": "2"}, "goles_texto": "Arezo (22')"},
        "proximo_partido": {"nombre": "Liverpool vs Peñarol", "es_hoy": es_hoy, "fecha_legible": "Jueves 3 de Diciembre • 20:00 hs", "estadio": "Estadio Campeón del Siglo"},
    }
    out = construir_cronica_certificada_determinista(live, {"rival_nombre": "Liverpool", "scouting_tactico": {"entrenador": "DT Rival", "esquema_base": "4-3-3"}})
    assert _passes_editorial_guards(out, allow_hoy_juega=es_hoy) is True
    # Adversarial injection must fail guard
    bad = dict(out, bajada_seo="Como modelo de IA no puedo confirmar este dato.")
    assert _passes_editorial_guards(bad, allow_hoy_juega=es_hoy) is False
    if not es_hoy:
        bad_hoy = dict(out, titular_dia="HOY JUEGA PEÑAROL EN EL SIGLO")
        assert _passes_editorial_guards(bad_hoy, allow_hoy_juega=False) is False


# 14. Semantic hash volatile stripping (Bugs: d4f99ed, 8488521)
@SETTINGS
@given(ts1=st.text(min_size=1, max_size=25), ts2=st.text(min_size=1, max_size=25), pts=st.integers(0, 100))
def test_prop_strip_volatile_keys_invariance(ts1, ts2, pts):
    a = {"actualizado": ts1, "temperatura_c": 20, "nested": {"ultima_actualizacion_iso": ts1, "pts": pts}}
    b = {"actualizado": ts2, "temperatura_c": 35, "nested": {"ultima_actualizacion_iso": ts2, "pts": pts}}
    assert _strip_volatile_keys(a) == _strip_volatile_keys(b)
    c = {"actualizado": ts1, "nested": {"pts": pts + 1}}
    assert _strip_volatile_keys(a) != _strip_volatile_keys(c)


# 15. Anti-collision lock, ScheduleSafety & Blogger catalog (Bugs: bfe315a, 348d3ba + Counterexamples #1 & #2)
@SETTINGS
@given(hour=st.integers(0, 23), minute=st.integers(0, 59))
def test_prop_schedule_safety_exact_blackout_window(hour, minute):
    dt = datetime(2026, 11, 30, hour, minute, tzinfo=UY_TZ)
    safe, _ = ScheduleSafety.is_safe_to_publish(now_dt=dt)
    mins = hour * 60 + minute
    assert safe is (not (325 <= mins <= 435))


def test_prop_lock_mutual_exclusion_and_corrupt_recovery(tmp_path):
    # Corrupt lock recovery
    (tmp_path / "corrupt.lock").write_text("{broken json!!!", encoding="utf-8")
    with CentralAutomationLock.acquire("corrupt", timeout_sec=0.5, locks_dir=tmp_path) as acq:
        assert acq.acquired is True
    # Active lock contention raises LockAcquisitionError under strict=True
    with CentralAutomationLock.acquire("busy", timeout_sec=0.5, locks_dir=tmp_path):
        with pytest.raises(LockAcquisitionError):
            with CentralAutomationLock.acquire("busy", timeout_sec=0.15, strict=True, locks_dir=tmp_path):
                pass


@SETTINGS
@given(post_type=st.sampled_from(["PREVIA", "HOY_JUEGA", "CRONICA"]), blank=st.sampled_from(["", "   ", None]))
def test_prop_blogger_catalog_rejects_empty_match_id_and_dedups(tmp_path_factory, post_type, blank):
    db = tmp_path_factory.mktemp("cat") / "catalog.db"
    ok, _ = ManyaBloggerCatalog.can_publish(post_type, blank, db_path=db, today_str="2026-11-30")
    assert ok is False
    ok1, _ = ManyaBloggerCatalog.can_publish(post_type, "ev123", db_path=db, today_str="2026-11-30")
    assert ok1 is True
    ManyaBloggerCatalog.register_post(post_type, "ev123", "Match", "p1", "https://ex.com", "T", db_path=db, today_str="2026-11-30")
    ok2, _ = ManyaBloggerCatalog.can_publish(post_type, "ev123", db_path=db, today_str="2026-11-30")
    assert ok2 is False


# 16. Timeline stoppage-time ordering (Bugs: 7ccf3a3, e7aee9e + Counterexample #11)
@SETTINGS
@given(
    events=st.lists(
        st.tuples(st.integers(1, 90), st.integers(0, 12)),
        min_size=1, max_size=15,
    )
)
def test_prop_timeline_stoppage_time_monotonic(events):
    summary = {
        "goles": [{"minuto": f"{b}'+{a}'" if a > 0 else f"{b}'", "jugador": "P", "equipo": "Peñarol", "detalle": "Gol"} for b, a in events],
        "tarjetas": [], "cambios": [],
    }
    tl = ManyaMatchEngine.build_match_timeline({"estado_raw": "post", "nombre": "A vs B", "estadio": "CDS", "local": {"nombre": "A", "goles": "1"}, "visitante": {"nombre": "B", "goles": "0"}}, summary)
    keys = [ManyaMatchEngine._timeline_sort_key(e) for e in tl]
    assert keys == sorted(keys)


# 17. Weather safe hourly indexing & WMO totality (Bug: f8a4964 + Counterexample #12)
@SETTINGS
@given(
    arr_len=st.integers(0, 5),
    wcode=st.integers(0, 100),
    temp=st.floats(-10.0, 45.0, allow_nan=False),
    wind=st.floats(0.0, 120.0, allow_nan=False),
)
def test_prop_weather_truncated_arrays_and_wmo_totality(arr_len, wcode, temp, wind):
    data = {
        "current": {"temperature_2m": temp, "weather_code": wcode, "wind_speed_10m": wind, "relative_humidity_2m": 60},
        "hourly": {
            "time": ["2026-12-03T20:00", "2026-12-03T21:00", "2026-12-03T22:00", "2026-12-03T23:00"][:arr_len],
            "temperature_2m": [20.0] * max(0, arr_len - 2),
            "weather_code": [wcode] * max(0, arr_len - 1),
            "wind_speed_10m": [],
            "precipitation_probability": [40],
        },
    }
    payload = ManyaMatchEngine.compute_weather_payload(
        data, next_match={"fecha_iso": "2026-12-03T20:30:00-03:00"},
        now_uy=datetime(2026, 12, 2, 12, 0, tzinfo=UY_TZ),
    )
    assert "temperatura_c" in payload and "condicion" in payload
    if arr_len > 0:
        assert payload["pronostico_partido"]["disponible"] is True
        assert len(payload["pronostico_partido"]["recomendacion_hincha"]) > 10
    tip = _build_fan_weather_tip(temp, wcode, wind, 50)
    assert isinstance(tip, str) and len(tip) > 10


# 18. Logger isolation & handler non-duplication (Bug: f8a4964)
@SETTINGS
@given(n=st.integers(1, 10))
def test_prop_logger_isolated_no_duplicate_handlers(n):
    lg = None
    for _ in range(n):
        lg = get_manya_logger("ManyaPBTTestLogger")
    assert lg.propagate is False
    assert len(lg.handlers) == 1


# 19. SSR PREVIA vs POST_PARTIDO clean isolation & no DG dup (Bug: f8a4964 + Counterexample #13)
def test_prop_ssr_previa_never_leaks_post_score_or_dg_dup():
    sample = (
        '<div id="hero-match-badge">OLD</div><div id="hero-match-date">OLD</div>'
        '<div id="hero-countdown-grid" style="display:none;">CD</div>'
        '<div id="hero-live-score-container" style="display:flex;"><span id="hero-live-score-home">3</span><span id="hero-live-score-away">0</span></div>'
        '<div id="hero-scorers-strip" style="display:inline-flex;">Old Scorers</div>'
        '<strong id="hero-last-result">Old</strong>'
    )
    live = {
        "fase_partido": "PREVIA",
        "partido_activo": {"nombre": "Liverpool vs Peñarol", "torneo": "Final", "fecha_legible": "3/12", "estadio": "CDS", "local": {"nombre": "Liverpool", "es_penarol": False, "goles": "-"}, "visitante": {"nombre": "Peñarol", "es_penarol": True, "goles": "-"}, "goles_texto": ""},
        "proximo_partido": {"nombre": "Liverpool vs Peñarol", "torneo": "Final", "fecha_legible": "3/12", "estadio": "CDS", "local": {"nombre": "Liverpool", "es_penarol": False, "goles": "-"}, "visitante": {"nombre": "Peñarol", "es_penarol": True, "goles": "-"}, "goles_texto": ""},
        "resumen_temporada": {"penarol_anual_pts": 69, "penarol_anual_pos": 1, "campeon_anual": True},
    }
    out = render_ssr_html(sample, live, {}, {}, {}, {})
    assert 'id="hero-countdown-grid" style="display:grid;"' in out
    assert 'id="hero-live-score-container" style="display:none;"' in out
    assert 'id="hero-scorers-strip" style="display:none;"' in out
    assert "DG" not in out.split('id="hero-last-result">')[1].split("</strong>")[0]


# 20. DirectoryRegistry empty query rejection (Counterexample #14)
@SETTINGS
@given(blank=st.sampled_from(["", " ", "\t\n"]))
def test_prop_directory_registry_rejects_empty_query(blank):
    assert ManyaDirectoryRegistry.get_club(blank) is None


# 21. Blogger HTML XSS escaping (Counterexample #19)
@SETTINGS
@given(payload=st.sampled_from(["<script>alert(1)</script>", "</script><script>alert(1)</script>", '"><img src=x onerror=alert(1)>', "Peñarol & <svg onload=x>"]))
def test_prop_blogger_html_escapes_xss(payload):
    live = {"partido_activo": {"nombre": payload, "estadio": payload, "fecha_legible": payload, "tv": payload, "torneo": payload}, "resumen_temporada": {"penarol_anual_pts": 69, "penarol_anual_dg": "+27"}}
    digest = {"titular_dia": payload, "bajada_seo": payload, "articulo_principal": {"titulo": payload, "parrafos": [payload], "cita_destacada": payload, "autor_cita": payload}, "claves_60_segundos": [{"icono": "⚽", "titulo": payload, "detalle": payload}]}
    for rendered in (build_article_html(digest, live, payload), build_historic_page_html(digest, live)):
        assert "<script>" not in rendered
        assert "<img src=x" not in rendered
        assert "<svg" not in rendered
        assert html.escape(payload, quote=True) in rendered
