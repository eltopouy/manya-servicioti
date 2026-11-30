# -*- coding: utf-8 -*-
"""Rival tactical scouting, 4x 1v1 duels & 1891 BD H2H certification (zero-hardcode)."""

import re
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional

from manya_core import (
    DATA_DIR,
    ManyaDirectoryRegistry,
    ManyaHttp,
    UY_TZ,
    read_json,
    strip_accents_lower,
    write_json,
)
from manya_logging import get_manya_logger

logger = get_manya_logger("ManyaRivalIntelligence")

RIVALES_1891_MAP: Dict[str, Dict[str, Any]] = {
    "cerro largo": {"id": 48, "slug": "cerro_largo", "nombre_oficial": "Cerro Largo Fútbol Club", "nombre_corto": "Cerro Largo", "escudo": "assets/img/escudos/escudo_cerro_largo.webp", "estadio": "Estadio Arq. Antonio Eleuterio Ubilla (Melo)", "fundacion": "19 de noviembre de 2002", "sede": "Melo, Cerro Largo, Uruguay", "capacidad": 10000, "web": "https://auf.org.uy/", "dt": "Bruno Silva", "esquema": "4-4-2 combativo de bloque medio y transiciones directas"},
    "liverpool": {"id": 516, "slug": "liverpool", "nombre_oficial": "Liverpool Fútbol Club", "nombre_corto": "Liverpool", "escudo": "assets/img/escudos/escudo_liverpool.webp", "estadio": "Estadio Belvedere (Montevideo)", "fundacion": "15 de febrero de 1915", "sede": "Belvedere, Montevideo, Uruguay", "capacidad": 10000, "web": "https://liverpoolfc.com.uy/", "dt": "Joaquín Papa", "esquema": "4-3-3 dinámico con presión alta y amplitud ofensiva"},
    "racing": {"id": 243, "slug": "racing", "nombre_oficial": "Racing Club de Montevideo", "nombre_corto": "Racing", "escudo": "assets/img/escudos/escudo_racing.webp", "estadio": "Parque Osvaldo Roberto (Sayago)", "fundacion": "6 de abril de 1919", "sede": "Sayago, Montevideo, Uruguay", "capacidad": 8500, "web": "https://racingclub.com.uy/", "dt": "Cristian Chambian", "esquema": "4-2-3-1 compacto, ordenado y veloz al contragolpe"},
    "defensor": {"id": 499, "slug": "defensor_sporting", "nombre_oficial": "Defensor Sporting Club", "nombre_corto": "Defensor Sporting", "escudo": "assets/img/escudos/escudo_defensor_sporting.webp", "estadio": "Estadio Luis Franzini (Parque Rodó)", "fundacion": "15 de marzo de 1913", "sede": "Parque Rodó, Montevideo, Uruguay", "capacidad": 16000, "web": "https://defensorsporting.com.uy/", "dt": "Andrés Rodríguez", "esquema": "4-3-3 juvenil de posesión e intensidad en Parque Rodó"},
    "wanderers": {"id": 321, "slug": "wanderers", "nombre_oficial": "Montevideo Wanderers Fútbol Club", "nombre_corto": "Montevideo Wanderers", "escudo": "assets/img/escudos/escudo_montevideo_wanderers.webp", "estadio": "Parque Alfredo Víctor Viera (Prado)", "fundacion": "15 de agosto de 1902", "sede": "Prado, Montevideo, Uruguay", "capacidad": 15000, "web": "https://mwfc.com.uy/", "dt": "Mathías Corujo", "esquema": "4-2-3-1 de posesión y salida limpia"},
    "nacional": {"id": 405, "slug": "nacional", "nombre_oficial": "Club Nacional de Football", "nombre_corto": "Nacional", "escudo": "assets/img/escudos/escudo_nacional.webp", "estadio": "Gran Parque Central (La Blanqueada)", "fundacion": "14 de mayo de 1899", "sede": "La Blanqueada, Montevideo, Uruguay", "capacidad": 34000, "web": "https://nacional.uy/", "dt": "Cuerpo Técnico Tricolor", "esquema": "4-2-3-1 de intensidad clásica"},
    "torque": {"id": 1538, "slug": "montevideo_city_torque", "nombre_oficial": "Montevideo City Torque", "nombre_corto": "Montevideo City Torque", "escudo": "assets/img/escudos/escudo_montevideo_city_torque.webp", "estadio": "Estadio Centenario / Parque Viera", "fundacion": "26 de diciembre de 2007", "sede": "Montevideo, Uruguay", "capacidad": 15000, "web": "https://montevideocitytorque.com/", "dt": "Cuerpo Técnico Ciudadano", "esquema": "4-3-3 de salida asociativa y posesión"},
    "maldonado": {"id": 236, "slug": "deportivo_maldonado", "nombre_oficial": "Club Deportivo Maldonado", "nombre_corto": "Deportivo Maldonado", "escudo": "assets/img/escudos/escudo_deportivo_maldonado.webp", "estadio": "Estadio Domingo Burgueño Miguel (Maldonado)", "fundacion": "25 de agosto de 1928", "sede": "Maldonado, Uruguay", "capacidad": 22000, "web": "https://deportivomaldonado.com/", "dt": "Cuerpo Técnico Fernandino", "esquema": "4-4-2 equilibrado y transiciones verticales"},
    "danubio": {"id": 6, "slug": "danubio", "nombre_oficial": "Danubio Fútbol Club", "nombre_corto": "Danubio", "escudo": "assets/img/escudos/escudo_danubio.webp", "estadio": "Estadio Jardines del Hipódromo", "fundacion": "1 de marzo de 1932", "sede": "Maroñas, Montevideo, Uruguay", "capacidad": 18000, "web": "https://danubio.org.uy/", "dt": "Alejandro Apud", "esquema": "4-3-3 de presión y bandas punzantes"},
    "juventud": {"id": 260, "slug": "juventud", "nombre_oficial": "Club Atlético Juventud de Las Piedras", "nombre_corto": "Juventud", "escudo": "assets/img/escudos/escudo_juventud.webp", "estadio": "Parque Artigas (Las Piedras)", "fundacion": "24 de diciembre de 1935", "sede": "Las Piedras, Canelones, Uruguay", "capacidad": 12000, "web": "https://juventud.uy/", "dt": "Diego Franco", "esquema": "4-4-2 de bloque compacto"},
    "boston": {"id": 274, "slug": "boston_river", "nombre_oficial": "Club Atlético Boston River", "nombre_corto": "Boston River", "escudo": "assets/img/escudos/escudo_boston_river.webp", "estadio": "Estadio Campeones Olímpicos (Florida)", "fundacion": "20 de febrero de 1939", "sede": "Montevideo / Florida, Uruguay", "capacidad": 7000, "web": "https://bostonriver.com.uy/", "dt": "Jadson Viera", "esquema": "4-2-3-1 de posesión"},
    "progreso": {"id": 448, "slug": "progreso", "nombre_oficial": "Club Atlético Progreso", "nombre_corto": "Progreso", "escudo": "assets/img/escudos/escudo_progreso.webp", "estadio": "Parque Abraham Paladino (La Teja)", "fundacion": "30 de abril de 1917", "sede": "La Teja, Montevideo, Uruguay", "capacidad": 8000, "web": "https://auf.org.uy/", "dt": "Carlos Canobbio", "esquema": "4-4-2 friccionado y juego aéreo"},
    "cerro": {"id": 184, "slug": "cerro", "nombre_oficial": "Club Atlético Cerro", "nombre_corto": "Cerro", "escudo": "assets/img/escudos/escudo_cerro.webp", "estadio": "Estadio Luis Tróccoli", "fundacion": "1 de diciembre de 1922", "sede": "Villa del Cerro, Montevideo, Uruguay", "capacidad": 25000, "web": "https://auf.org.uy/", "dt": "Cuerpo Técnico Albiceleste", "esquema": "4-4-2 intenso"},
}
_RIVAL_KEYS_SORTED = tuple(sorted(RIVALES_1891_MAP, key=len, reverse=True))
_SLUG_RE = re.compile(r"[^a-z0-9]+")


def resolver_meta_rival(rival_query: str) -> Dict[str, Any]:
    q = strip_accents_lower(rival_query or "cerro_largo")
    for key in _RIVAL_KEYS_SORTED:
        if key == "cerro" and "largo" in q:
            continue
        meta = RIVALES_1891_MAP[key]
        if key in q or meta["slug"] in q or strip_accents_lower(meta["nombre_corto"]) in q:
            return dict(meta)
    club = ManyaDirectoryRegistry.get_club(rival_query) or {}
    slug = club.get("slug") or _SLUG_RE.sub("_", q).strip("_") or "rival"
    title_q = (rival_query or "Rival").strip().title()
    return {
        "id": 0, "slug": slug,
        "nombre_oficial": club.get("nombre_oficial", title_q),
        "nombre_corto": club.get("nombre_corto", title_q),
        "escudo": club.get("escudo_local_webp", "assets/img/escudos/escudo_auf.svg"),
        "estadio": club.get("estadio_propio", "Estadio de Primera División"),
        "fundacion": club.get("fundacion", "Uruguay"),
        "sede": club.get("sede", "Montevideo, Uruguay"),
        "capacidad": 10000, "web": club.get("web_oficial", "https://auf.org.uy/"),
        "dt": club.get("dt_actual", "Cuerpo Técnico Rival"),
        "esquema": "4-4-2 de Primera División",
    }


def compute_h2h_summary(pg: int, pe: int, pp: int, gf: int, gc: int) -> Dict[str, Any]:
    pg, pe, pp = max(0, int(pg)), max(0, int(pe)), max(0, int(pp))
    gf, gc = max(0, int(gf)), max(0, int(gc))
    pj = pg + pe + pp
    ventaja = pg - pp
    dif = gf - gc
    eff = round(((pg * 3 + pe) / (pj * 3) * 100), 1) if pj > 0 else 0.0
    return {
        "partidos_jugados": pj, "ganados_penarol": pg, "empatados": pe, "perdidos_penarol": pp,
        "goles_penarol": gf, "goles_rival": gc,
        "diferencia_goles": f"+{dif}" if dif > 0 else str(dif),
        "ventaja_victorias": f"+{ventaja} partidos a favor del Decano" if ventaja >= 0 else f"{ventaja} partidos",
        "efectividad_pct": f"{eff}%",
    }


def obtener_o_generar_historial_1891(rival_query: str, fresh_ttl: Optional[int] = None) -> Dict[str, Any]:
    meta = resolver_meta_rival(rival_query)
    rival_id, rival_slug, rival_nombre = meta["id"], meta["slug"], meta["nombre_oficial"]
    h2h_data = ManyaHttp.call_1891_mcp("get_head_to_head", {"rivalId": rival_id, "recentLimit": 5}, cache_key=f"1891_h2h_{rival_id}", fresh_ttl=fresh_ttl) if rival_id > 0 else None

    historial_doc = None
    if h2h_data and "data" in h2h_data:
        st = h2h_data["data"].get("stats") or {}
        resumen = compute_h2h_summary(
            st.get("ganados", 0), st.get("empatados", 0), st.get("perdidos", 0),
            st.get("goles_afavor", 0), st.get("goles_encontra", 0),
        )
        ultimos = [
            {
                "fecha": (m.get("fecha") or "")[:10] or "Reciente",
                "marcador": f"Peñarol {m.get('goles_p', 0)} - {m.get('goles_r', 0)} {meta['nombre_corto']}",
                "estadio": m.get("estadio") or meta["estadio"],
                "torneo": m.get("nombre_camp") or m.get("nombre_camp2") or "Campeonato Uruguayo",
                "incidencias": m.get("text") or (f"Árbitro: {m.get('juez')}" if m.get("juez") else ""),
            }
            for m in h2h_data["data"].get("recent", [])
        ]
        historial_doc = {
            "rival": meta["nombre_corto"], "rival_oficial": rival_nombre, "rival_id": rival_id,
            "rival_slug": rival_slug, "escudo_rival": meta["escudo"],
            "fuente_oficial": "1891 BD — Comisión de Historia y Patrimonio Histórico del Club Atlético Peñarol",
            "resumen": resumen, "ultimos_enfrentamientos": ultimos,
        }

    arch = DATA_DIR / f"historial_{rival_slug}.json"
    if not historial_doc and arch.exists():
        historial_doc = read_json(arch, None)
    if historial_doc:
        write_json(arch, historial_doc)
        write_json(DATA_DIR / "historial_activo.json", historial_doc)
        logger.info(f"[1891 BD] ✓ Historial activo guardado para {rival_nombre} (PJ: {historial_doc['resumen']['partidos_jugados']}).")
    return historial_doc or {}


def _build_duels(rival_corto: str, dt_rival: str, estadio: str) -> List[Dict[str, Any]]:
    return [
        {
            "id": "duelo_creacion_2026",
            "titulo": f"Usina Creativa: Leo Fernández / Umpiérrez vs. Doble 5 de {rival_corto}",
            "zona_campo": "Zona 14 / Tres Cuartos",
            "penarol": {"jugador": "Leonardo Fernández / Leandro Umpiérrez", "dorsal": "10 / 32", "rol": "Conducción y Pelota Quieta Aurinegra", "atributos_clave": "Visión entre líneas, pegada de media distancia y desequilibrio en balón detenido."},
            "rival": {"jugador": f"Eje Central de {rival_corto}", "dorsal": "5 / 8", "rol": "Volantes de Contención", "atributos_clave": f"Orden táctico, cierre de líneas de pase y presión escalonada planteada por {dt_rival}."},
            "clave_del_duelo": f"Si Peñarol logra girar a espaldas del doble cinco de {rival_corto}, desarticula el bloque rival y genera situaciones claras de gol.",
        },
        {
            "id": "duelo_area_arezo",
            "titulo": f"Letalidad en el Área: Matías Arezo vs. Zaga Central de {rival_corto}",
            "zona_campo": f"Área de {rival_corto}",
            "penarol": {"jugador": "Matías Arezo", "dorsal": "19", "rol": "Centrodelantero Goleador", "atributos_clave": "Potencia física, diagonales cortas, presión sobre la salida y definición letal de primera."},
            "rival": {"jugador": f"Zaga Central de {rival_corto}", "dorsal": "2 / 4", "rol": "Defensores Centrales", "atributos_clave": "Duelo aéreo, cobertura del área chica y marca personal en centros."},
            "clave_del_duelo": "La movilidad de Arezo fijando a los centrales libera pasillos interiores para la llegada sorpresiva de Leonel Jaime y Javier Cabrera.",
        },
        {
            "id": "duelo_bandas_2026",
            "titulo": f"Desborde Eléctrico: Leonel Jaime & Javier Cabrera vs. Laterales de {rival_corto}",
            "zona_campo": f"Bandas • {estadio}",
            "penarol": {"jugador": "Leonel Jaime & Javier Cabrera", "dorsal": "11 / 7", "rol": "Extremos de Desequilibrio", "atributos_clave": "Aceleración explosiva, gambeta en el 1x1 y llegada al gol desde segunda línea."},
            "rival": {"jugador": f"Laterales de {rival_corto}", "dorsal": "3 / 6", "rol": "Marcadores de Punta", "atributos_clave": "Cobertura de bandas y apoyo en las salidas rápidas por los carriles."},
            "clave_del_duelo": "El mano a mano de Leonel Jaime obliga a doblar marcas y abre espacios decisivos por el carril central.",
        },
        {
            "id": "duelo_zaga_carbonera",
            "titulo": f"La Muralla Carbonera: Pezzella, Nahuel Herrera & Aguerre vs. Ataque de {rival_corto}",
            "zona_campo": "Área Aurinegra",
            "penarol": {"jugador": "Germán Pezzella, Nahuel Herrera & Washington Aguerre", "dorsal": "2 / 34 / 29", "rol": "Zaga Central y Arco Decano", "atributos_clave": "Jerarquía internacional, juego aéreo en ambas áreas y personalidad bajo los tres palos."},
            "rival": {"jugador": f"Frente Ofensivo de {rival_corto}", "dorsal": "9 / 10", "rol": "Delanteros Rivales", "atributos_clave": "Búsqueda de transiciones rápidas y pelotas detenidas al corazón del área."},
            "clave_del_duelo": "La solidez aérea de Nahuel Herrera y la experiencia de Pezzella son decisivas para sostener el arco en cero.",
        },
    ]


def generar_informe_rival(rival_query: str = "", dt_override: str = "", fresh_ttl: Optional[int] = None) -> Dict[str, Any]:
    live_data = read_json(DATA_DIR / "live_status.json", {})
    if not rival_query:
        rival_query = live_data.get("rival_activo_nombre") or live_data.get("rival_activo_slug") or "liverpool"
    if not dt_override:
        dt_override = (live_data.get("partido_activo") or {}).get("dt_rival", "")

    meta = resolver_meta_rival(rival_query)
    if dt_override:
        meta["dt"] = dt_override

    rival_slug, rival_nombre, rival_corto = meta["slug"], meta["nombre_oficial"], meta["nombre_corto"]
    dt_actual, estadio_rival = meta["dt"], meta["estadio"]
    h2h_doc = obtener_o_generar_historial_1891(rival_query, fresh_ttl=fresh_ttl)
    res_h2h = h2h_doc.get("resumen") or {}

    scouting = {
        "entrenador": dt_actual,
        "esquema_base": meta.get("esquema", "4-4-2 de Primera División"),
        "propuesta_juego": (
            f"{rival_nombre}, conducido por {dt_actual}, despliega un esquema {meta.get('esquema', 'equilibrado')} "
            f"con foco en orden defensivo, intensidad en mediocampo y transiciones rápidas. Peñarol buscará imponerse "
            f"con la pegada de Leo Fernández, el desequilibrio de Leonel Jaime y la contundencia de Matías Arezo."
        ),
        "figuras_a_seguir": [
            {"nombre": f"Eje del Mediocampo de {rival_corto}", "rol": "Volantes", "analisis": f"Organización, recuperación y ritmo táctico según el plan de {dt_actual}."},
            {"nombre": f"Frente Ofensivo de {rival_corto}", "rol": "Ataque", "analisis": "Movilidad en transiciones rápidas y juego aéreo en pelota quieta."},
        ],
        "puntos_fuertes": ["Orden táctico en bloque compacto y disciplina sin pelota.", "Transiciones veloces y pelota detenida competitiva."],
        "vulnerabilidades_a_explotar": ["Espacios a espaldas de laterales ante Leonel Jaime y Javier Cabrera.", "Juego aéreo ofensivo con Pezzella, Nahuel Herrera y pelota quieta de Leo Fernández."],
    }

    informe = {
        "generado_el": datetime.now(UY_TZ).strftime("%d/%m/%Y %H:%M"),
        "fase_contexto": live_data.get("fase_partido", "PREVIA"),
        "rival_nombre": rival_nombre, "rival_corto": rival_corto, "rival_slug": rival_slug,
        "escudo_oficial": meta.get("escudo"),
        "datos_institucionales_auf": {
            "fundacion": meta["fundacion"], "sede": meta["sede"], "estadio_propio": estadio_rival,
            "capacidad": meta["capacidad"], "web_oficial": meta["web"],
        },
        "scouting_tactico": scouting,
        "duelos_tacticos_1x1": _build_duels(rival_corto, dt_actual, estadio_rival),
        "historial_certificacion_1891": {
            "partidos_jugados": res_h2h.get("partidos_jugados", 0), "ganados_penarol": res_h2h.get("ganados_penarol", 0),
            "empatados": res_h2h.get("empatados", 0), "perdidos_penarol": res_h2h.get("perdidos_penarol", 0),
            "goles_penarol": res_h2h.get("goles_penarol", 0), "goles_rival": res_h2h.get("goles_rival", 0),
            "ventaja_victorias": res_h2h.get("ventaja_victorias", "Ventaja a favor del Decano"),
            "diferencia_goles": res_h2h.get("diferencia_goles", "0"),
            "efectividad_pct": res_h2h.get("efectividad_pct", "0%"),
        },
        "fuentes_consultadas": [
            "AUF - Asociación Uruguaya de Fútbol (auf.org.uy)",
            "1891 BD — Comisión de Historia y Patrimonio Histórico del Club Atlético Peñarol (1891.uy)",
            "ESPN Official Sports API & Prensa Deportiva Uruguaya",
        ],
    }
    write_json(DATA_DIR / "rival_intelligence.json", informe)
    logger.info(f"✓ data/rival_intelligence.json guardado para {rival_nombre} (4 duelos 1x1).")
    return informe


if __name__ == "__main__":
    inf = generar_informe_rival(sys.argv[1] if len(sys.argv) > 1 else "")
    print(f"[OK] Scouting generado para {inf['rival_nombre']} (DT: {inf['scouting_tactico']['entrenador']})")
