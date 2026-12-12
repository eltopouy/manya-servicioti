# Especificación Técnica y Arquitectura del Sistema (SPEC.md)
## Manya ServicioTI • Portal Integral y Match Center Oficial del Club Atlético Peñarol

**URL Pública:** [manya.servicioti.com.uy](https://manya.servicioti.com.uy/)  
**Ecosistema Blogger:** [www.servicioti.com.uy](https://www.servicioti.com.uy/)  
**Autor:** Andrés Franchi Ugartemendía (ServicioTI / eltopouy)  
**Versión:** 11.0 (Motor Ultra-Rápido SWAR/SSR, Bundle Único, Base Depurada -54%, PBT & Verificación Formal Z3)  
**Última Actualización:** 12 de Diciembre de 2026  

---

## 1. Arquitectura v11.0 ("Zero-Hardcode, Ultra-Fast & Formalmente Verificada")

La versión 11.0 consolida todo el ecosistema eliminando 31 scripts obsoletos/huérfanos/redundantes (**-59.9% LOC en código de producción**, **-54.4% LOC total incluyendo pruebas basadas en propiedades y verificación formal Z3**) y acelerando en >100× los caminos críticos de cómputo, SSR y deduplicación, sin romper ninguna interfaz pública, tarea programada de Windows ni flujo de GitHub Actions.

### Pilares Arquitectónicos
1. **Núcleo Unificado HTTP/Caché (`automation/manya_core.py`):**
   - `requests.Session` con HTTP Keep-Alive/connection pooling, reintentos exponenciales con jitter (5xx/429/timeouts) y caché de dos niveles (memoria + disco en `~/.manya_cache/`) con soporte `--ttl`.
   - `strip_accents_lower` con vía rápida ASCII, `ManyaHttp.call_1891_mcp` y `ManyaDirectoryRegistry` (con guarda estricta contra consultas vacías).
2. **Logging Aislado (`automation/manya_logging.py`):**
   - Todos los módulos usan `get_manya_logger()` con `propagate = False`, UTF-8 seguro en Windows y handlers deduplicados (`0` llamadas a `logging.basicConfig()`).
3. **Motor Deportivo Concurrente (`automation/manya_match_engine.py`):**
   - Resolución de escudos memoizada (`resolve_team_crest`, >7,500×) y normalización idempotente (`normalize_team_name`) con aislamiento de clubes extranjeros (Libertadores / tags país `(ARG)`, `(ENG)`, etc.).
   - Descarga paralela con `ThreadPoolExecutor` (ESPN Schedule/Roster/Standings/Libertadores, AUF Tabla Anual, 1891 BD MCP, Open-Meteo `hourly`).
   - Reconciliación pura `reconcile_auf_lag()` que excluye partidos de playoff/semifinal y garantiza conservación matemática (`pj == pg + pe + pp`, `pts == 3*pg + pe`, `dg == gf - gc`).
   - Resolución de llaves eliminatorias `resolve_knockout_winner()` incluyendo tandas de penales (`shootout_score`), ordenamiento de línea de tiempo con adición `(base, added)` y fecha dinámica del horizonte de finales.
4. **Prensa Deportiva Paralela y SWAR Bit-Parallel LCS (`automation/manya_sports_press.py`):**
   - Recolección concurrente de 7 feeds RSS en `UY_TZ` (`<= 10 días`), lista negra normalizada sin tildes y limpiador idempotente `_clean_google_title_and_source()` que no trunca subtítulos futbolísticos.
   - Deduplicador estrictamente simétrico acelerado con **SWAR multi-lane bit-parallel LCS** (1 bit guarda entre carriles, probado sin acarreo cruzado en Z3 BitVector), logrando **>120× de aceleración** con equivalencia bit-exacta respecto al oráculo por pares.
5. **Orquestador Maestro, SSR Single-Pass y Bundle Único (`automation/sync_manya_hub.py`):**
   - Pipeline concurrente por etapas (`MatchEngine + Efemérides + Prensa` -> `Rival + Fotos 1891` -> `Editorial + Bundle + SSR`), con paridad exacta `mode="hoy-juega" -> "full"`.
   - **`render_ssr_html()`**: escáner de una sola pasada sobre `id="..."` (**>120× más rápido** que `BeautifulSoup`), alternando explícitamente visibilidad `PREVIA` vs `POST_PARTIDO`/`EN_VIVO` en `#hero-countdown-grid`, `#hero-live-score-container` y `#hero-scorers-strip`.
   - **`build_portal_bundle()`**: empaqueta todos los datasets JSON activos (incluyendo `escudos_clubes.json`) en `data/portal_bundle.json`, reduciendo la carga inicial del navegador de **12 requests HTTP a 1**.
   - Hash semántico SHA-256 cacheado por `(mtime_ns, size)` ignorando claves volátiles (timestamps y clima ambiente instantáneo).
6. **Publicación Blogger Consolidada (`automation/blogger_manya_publisher.py`) y Anti-Colisión (`automation/manya_anti_collision.py`):**
   - Unifica publicación de artículos, cierre histórico y páginas estáticas en un solo módulo con escape estricto HTML (`html.escape`) y escape OWASP `\u003c/\u003e/\u0026` en JSON-LD.
   - Lock atómico `O_CREAT|O_EXCL` que lanza `LockAcquisitionError` ante contención real (`strict=True`) y limpia locks corruptos/huérfanos; ventana segura `ScheduleSafety` (`[05:25..07:15]`) y catálogo SQLite que rechaza `match_id` vacío para `PREVIA`/`HOY_JUEGA`/`CRONICA`.
7. **Frontend, CSS Compacto y PWA v11.0 (`index.html`, `css/styles.css`, `js/app.js`, `sw.js`, `manifest.json`):**
   - `css/styles.css` depurado de 55 clases muertas y reglas duplicadas (**4,389 -> 505 LOC, -88.5%**).
   - `js/app.js` unificado (**2,558 -> 1,373 LOC**) con carga single-bundle `portal_bundle.json`, `isMatchToday()` exacto en UTC-3 independiente de DST/zona horaria del cliente, `safeUrl()` blindado contra `%2e%2e`, zero-width y userinfo phishing, actualización incremental del DOM táctico, delegación de eventos, búsqueda de prensa pre-indexada, Fisher-Yates exacto + `computeTriviaPct() ∈ [0, 100]` y `applyStandingsSimulation()` con `pj_calc` exacto.
   - `sw.js` Network-First (`manya-servicioti-v11.0-unified`, 47 LOC) precacheando `data/portal_bundle.json`.

---

## 2. Máquina de Estados del Match Center

```mermaid
stateDiagram-v2
    [*] --> PREVIA: Próximo partido oficial / >48h tras pitazo final
    PREVIA --> HOY_JUEGA: 07:35 hs UY del día exacto del partido (es_hoy = true)
    HOY_JUEGA --> EN_VIVO: Partido en curso (state = in)
    EN_VIVO --> POST_PARTIDO: Pitazo final (completed = true)
    POST_PARTIDO --> PREVIA: Expiración automática (>48 horas post-partido)
```

---

## 3. Ecosistema de Actualización Diaria Resiliente

### Programador de Tareas de Windows (`registrar_tareas_programadas_resilientes.ps1`)
Configurado con una única ejecución diaria (sin repetición intradía) usando `-StartWhenAvailable`, `-WakeToRun`, `-AllowStartIfOnBatteries`, `-MultipleInstances IgnoreNew` y `$env:USERPROFILE`:
1. **`Manya_Vigilante_Partidos_Y_Prensa` (diario 07:35 hs UY):** `python automation/manya_partidos_daemon.py --once` — ejecuta el pipeline completo (`sync_manya_hub.py --mode full`), limpia automáticamente locks huérfanos vía `CentralAutomationLock`, detecta `es_hoy = true` para la edición `HOY_JUEGA`, publica en Blogger fuera de la ventana protegida `ScheduleSafety` (`05:25–07:15`) y tras el cronograma matutino de Noticias (`07:27`), y sincroniza con GitHub Pages solo ante cambios semánticos.
- *Tareas removidas:* `Manya_Guardian_Autocorreccion` (antes cada 60 min) y `Manya_Madrugada_0005_Hoy_Juega` (antes 00:05 UY).

### GitHub Actions (`.github/workflows/actualizar_partidos.yml` v11.0)
Solo ejecución manual bajo demanda (`workflow_dispatch`, sin cron automático): `py_compile` -> `sync_manya_hub.py --mode ci` -> `test_tactical_board.py`, `test_editorial_coherence.py`, `test_manya_ecosystem.py` -> commit/push anti-spam.

---

## 4. Verificación Multicapa: QA + Property-Based Testing + Pruebas Formales Z3

1. **Suites QA de Ecosistema (14/14 OPTIMO, 100%):**
   - `automation/test_tactical_board.py`: plantilla 2026 verificada 1891 BD, 3 formaciones sin solapamiento móvil, `node --check js/app.js`.
   - `automation/test_editorial_coherence.py`: coherencia editorial, temporal `es_hoy`, prensa difusa y frescura fotográfica.
   - `automation/test_manya_ecosystem.py`: 14 auditorías integrales (UY_TZ, tablas, rival/H2H, 11 JSON, locks, HTTP 200, PWA/CSS, XSS/A11y, logging/compilación, escudos Libertadores, fotos, editorial/SSR, pizarra).
2. **Pruebas Basadas en Propiedades (40 propiedades ejecutables):**
   - `automation/test_properties.py` (`pytest` + `hypothesis`, 34 propiedades cubriendo todos los bugs históricos y contraejemplos backend).
   - `automation/test_frontend_properties.mjs` (`node --test`, 6 propiedades fuzzeadas sobre funciones reales exportadas por `js/app.js`).
3. **Verificación Formal SMT (`automation/verify_invariants_z3.py`):**
   - 11 teoremas probados formalmente con **Z3 SMT Solver** (`UNSAT` de la negación): máquina de estados, ventana `ScheduleSafety`, orden estricto de tablas, acotación/monotonicidad de ratings, leyes de conservación H2H/AUF, orden de adición en línea de tiempo, aislamiento de acarreo SWAR BitVector + solidez sin falsos negativos del pruning LCS, biyección y geometría táctica, invarianza `UY_TZ` y acotación de Trivia/Simulador.
   - 6 contraejemplos `SAT` mínimos que demuestran las fallas pre-corrección y verifican su eliminación.
