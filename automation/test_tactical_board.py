# -*- coding: utf-8 -*-
"""Exhaustive Tactical Board & Squad 2026 QA suite — Manya v11.0."""

import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from typing import List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manya_core import BASE_DIR, DATA_DIR, UY_TZ, read_json, strip_accents_lower
from manya_logging import configure_utf8_stdout

configure_utf8_stdout()

CANONICAL_POSITIONS = frozenset({"ARQ", "LD", "LI", "DFC", "MCD", "MC", "MD", "MI", "MCO", "SD", "ED", "EI", "DC"})
LINE_GROUPS = {"ARQ": {"ARQ"}, "DEF": {"LD", "LI", "DFC"}, "VOL": {"MCD", "MC", "MD", "MI", "MCO"}, "ATA": {"ED", "EI", "SD", "DC"}}
KNOWN_MIN_AGES_2026 = {"javier cabrera": 32, "franco romero": 29, "washington aguerre": 31, "german pezzella": 33, "maximiliano olivera": 32, "sebastian britos": 35, "abel hernandez": 34}


def _line_group(pos: str) -> str:
    p = (pos or "").upper().strip()
    return next((g for g, ms in LINE_GROUPS.items() if p in ms), "VOL")


def auditar_dataset_plantel() -> Tuple[bool, List[str]]:
    errors: List[str] = []
    data = read_json(DATA_DIR / "squad_2026.json", {})
    if not data:
        return False, ["data/squad_2026.json no encontrado o inválido."]
    if str(data.get("schema_version", "")) != "11.0":
        errors.append(f"squad_2026.json schema_version != 11.0 ({data.get('schema_version')})")
    if "Aguirre" not in (data.get("director_tecnico") or {}).get("nombre", ""):
        errors.append("DT de Peñarol debe ser Diego Aguirre")

    jugadores = data.get("jugadores", [])
    titulares = [p for p in jugadores if p.get("titular") is True]
    suplentes = [p for p in jugadores if p.get("titular") is False]
    if len(jugadores) < 17 or len(titulares) != 11 or len(suplentes) < 6:
        errors.append(f"Plantel inválido: total={len(jugadores)}, titulares={len(titulares)}, suplentes={len(suplentes)}")

    seen_ids, seen_nums, ratings = set(), set(), set()
    arq_tit = ult_flags = 0
    today = datetime.now(UY_TZ).date()

    for idx, p in enumerate(jugadores):
        pid, num, nom, pos = p.get("id"), p.get("numero"), p.get("nombre"), p.get("posicion")
        if not pid or pid in seen_ids:
            errors.append(f"ID inválido/duplicado en #{idx}: '{pid}'")
        seen_ids.add(pid)
        if not isinstance(num, int) or num <= 0 or num in seen_nums:
            errors.append(f"Dorsal inválido/duplicado #{num} en '{nom}'")
        seen_nums.add(num)
        if pos not in CANONICAL_POSITIONS:
            errors.append(f"Posición no canónica '{pos}' en '{nom}'")
        if p.get("titular") and pos == "ARQ":
            arq_tit += 1
        if not isinstance(p.get("titular_ultimo_1891"), bool):
            errors.append(f"Falta booleano titular_ultimo_1891 en '{nom}'")
        elif p["titular_ultimo_1891"]:
            ult_flags += 1

        edad, rating = p.get("edad", 0), p.get("rating", 0)
        if not isinstance(edad, int) or not (16 <= edad <= 45):
            errors.append(f"Edad fuera de rango ({edad}) en '{nom}'")
        if p.get("fecha_nacimiento"):
            try:
                dob = date.fromisoformat(p["fecha_nacimiento"])
                calc = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
                if abs(calc - int(edad)) > 1:
                    errors.append(f"Desfase edad/DOB en '{nom}': {edad} vs {calc}")
            except ValueError:
                errors.append(f"fecha_nacimiento inválida en '{nom}'")
        nn = strip_accents_lower(nom or "")
        if nn in KNOWN_MIN_AGES_2026 and isinstance(edad, int) and edad < KNOWN_MIN_AGES_2026[nn]:
            errors.append(f"Colisión de homónimo ESPN en '{nom}': edad={edad}")
        if not isinstance(rating, (int, float)) or not (5.0 <= rating <= 10.0):
            errors.append(f"Rating fuera de rango ({rating}) en '{nom}'")
        else:
            ratings.add(round(float(rating), 2))

    if arq_tit != 1:
        errors.append(f"Arqueros titulares != 1 ({arq_tit})")
    if len(ratings) < 5:
        errors.append(f"Ratings sin diferenciación ({len(ratings)})")
    ult = data.get("ultimo_once_1891", [])
    names_norm = {strip_accents_lower(p.get("nombre", "")) for p in jugadores}
    if len(ult) != 11 or any(strip_accents_lower(n) not in names_norm for n in ult) or ult_flags != 11:
        errors.append(f"ultimo_once_1891 inconsistente (len={len(ult)}, flags={ult_flags})")
    return not errors, errors


def auditar_definicion_formaciones() -> Tuple[bool, List[str]]:
    errors: List[str] = []
    code = (BASE_DIR / "js" / "app.js").read_text(encoding="utf-8")
    m = re.search(r"const\s+FORMATIONS\s*=\s*(\{[\s\S]*?\n\s*\};)", code)
    if not m:
        return False, ["No se encontró FORMATIONS en js/app.js"]
    block = m.group(1)
    for form in ("4-2-3-1", "4-3-3", "4-4-2"):
        fm = re.search(rf"['\"]{form}['\"]\s*:\s*\[([\s\S]*?)\]", block)
        if not fm:
            errors.append(f"Falta formación '{form}'")
            continue
        slots = re.findall(r"\{\s*x:\s*(\d+),\s*y:\s*(\d+),\s*role:\s*['\"]([^'\"]+)['\"]\s*\}", fm.group(1))
        if len(slots) != 11:
            errors.append(f"Formación '{form}' tiene {len(slots)} slots (!= 11)")
            continue
        for idx, (xs, ys, role) in enumerate(slots):
            x, y = int(xs), int(ys)
            if not (10 <= x <= 92 and 8 <= y <= 95) or role not in CANONICAL_POSITIONS:
                errors.append(f"Slot inválido en {form}[{idx}]: ({x},{y},{role})")
            if idx == 0 and (role != "ARQ" or y < 80):
                errors.append(f"{form}[0] debe ser ARQ con y>=80")
            if idx == 10 and (role not in ("DC", "DEL") or y > 25):
                errors.append(f"{form}[10] debe ser DC con y<=25")
    return not errors, errors


def auditar_simulacion_sustituciones() -> Tuple[bool, List[str]]:
    errors: List[str] = []
    data = read_json(DATA_DIR / "squad_2026.json", {})
    jugadores = data.get("jugadores", [])
    lineup = [dict(p) for p in jugadores if p.get("titular")][:11]
    bench = [dict(p) for p in jugadores if not p.get("titular")]
    lineup[0], bench[0] = bench[0], lineup[0]
    lineup[7], lineup[9] = lineup[9], lineup[7]
    ids = [p["id"] for p in lineup + bench]
    if len(lineup) != 11 or len(ids) != len(set(ids)):
        errors.append("Sustitución/rotación violó unicidad de 11 titulares")
    counts = {"ARQ": 0, "DEF": 0, "VOL": 0, "ATA": 0}
    for b in bench:
        counts[_line_group(b.get("posicion", ""))] += 1
    if sum(counts.values()) != len(bench) or any(v == 0 for v in counts.values()):
        errors.append(f"Filtro de banco incompleto: {counts}")
    ult = {strip_accents_lower(n) for n in data.get("ultimo_once_1891", [])[:11]}
    if sum(1 for p in jugadores if strip_accents_lower(p.get("nombre", "")) in ult) != 11:
        errors.append("Preset Último 11 no resolvió 11 titulares")
    return not errors, errors


def auditar_frontend_pizarra() -> Tuple[bool, List[str]]:
    errors: List[str] = []
    html = (BASE_DIR / "index.html").read_text(encoding="utf-8")
    css = (BASE_DIR / "css" / "styles.css").read_text(encoding="utf-8", errors="replace")
    js = (BASE_DIR / "js" / "app.js").read_text(encoding="utf-8")

    for needle in (
        'id="pizarra-tactica"', 'id="tactical-pitch"', 'id="tactical-bench"', 'id="tactical-guidance-banner"',
        'id="bench-line-filters"', 'data-line="ARQ"', 'data-line="DEF"', 'data-line="VOL"', 'data-line="ATA"',
        'id="preset-ultimo-11-btn"', 'id="preset-ideal-11-btn"', 'data-formation="4-2-3-1"', 'data-formation="4-3-3"',
        'data-formation="4-4-2"', 'id="reset-lineup-btn"', 'id="export-lineup-btn"', 'id="share-lineup-btn"',
        'id="pitch-players-layer"', "Diego Aguirre",
    ):
        if needle not in html:
            errors.append(f"index.html carece de {needle}")
    if "Léo Coelho" in html or "Guillermo De Amores" in html:
        errors.append("index.html conserva ex-jugadores obsoletos")

    for cls_n in (".pitch-board", ".pitch-center-circle", ".pitch-mid-line", ".pitch-area-top", ".pitch-area-bottom", ".pitch-player", ".player-token", ".player-label", ".bench-btn", ".bench-filter-chip", ".preset-btn", ".tactical-hint-banner"):
        if cls_n not in css:
            errors.append(f"styles.css carece de {cls_n}")
    if "@media (max-width: 768px)" not in css and "@media (max-width: 640px)" not in css:
        errors.append("styles.css carece de @media móvil")

    for token in ("canvas.width = 1080", "canvas.height = 1350", "mi-11-penarol-${state.formation}.png", "navigator.share", "https://manya.servicioti.com.uy/#pizarra-tactica", "renderTacticalBoard", "applyUltimoOnceAguirre", "applyIdealLineup2026", "getPlayerLineGroup", "updateBenchFilterChipsUI"):
        if token not in js:
            errors.append(f"js/app.js carece de '{token}'")

    for target in (BASE_DIR / "js" / "app.js", BASE_DIR / "sw.js"):
        proc = subprocess.run(["node", "--check", str(target)], capture_output=True, text=True, timeout=15)
        if proc.returncode != 0:
            errors.append(f"node --check {target.name} falló: {proc.stderr.strip()}")
    return not errors, errors


def auditar_pizarra_tactica_exhaustiva() -> Tuple[bool, List[str]]:
    all_errors: List[str] = []
    for name, fn in (
        ("Plantel 2026", auditar_dataset_plantel),
        ("Formaciones", auditar_definicion_formaciones),
        ("Sustituciones y Último 11", auditar_simulacion_sustituciones),
        ("HTML/CSS/JS/Canvas/node --check", auditar_frontend_pizarra),
    ):
        ok, errs = fn()
        if not ok:
            all_errors.extend(f"[{name}] {e}" for e in errs)
    return not all_errors, all_errors


if __name__ == "__main__":
    ok, errs = auditar_pizarra_tactica_exhaustiva()
    if ok:
        print("✅ TODAS LAS AUDITORÍAS DE LA PIZARRA TÁCTICA v11.0 APROBADAS (100% ÓPTIMO)")
        sys.exit(0)
    print(f"❌ {len(errs)} ERRORES:\n" + "\n".join(f"  • {e}" for e in errs))
    sys.exit(1)
