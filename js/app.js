/* -*- coding: utf-8 -*-
 * MOTOR INTERACTIVO MANYA SERVICIOTI v11.0 (Single-Bundle Fast Load, XSS-Safe & Full UX Pro)
 */
(function (root) {
  'use strict';

  const APP_VERSION = '11.0';
  const UY_OFFSET_MS = 3 * 3600000;
  const $ = id => (typeof document !== 'undefined' ? document.getElementById(id) : null);
  const setText = (id, v) => { const el = $(id); if (el && v !== undefined && v !== null) el.textContent = String(v); };

  const state = {
    live: null, digest: null, galleries: [], galleryFilter: 'all', galleryLimit: 6,
    tattoos: [], tattooFilter: 'all', squad: null, escudosCatalog: null,
    formation: '4-2-3-1', selectedSlotIndex: null, selectedBenchIndex: null,
    benchLineFilter: 'all', activeLineupPreset: 'ideal',
    lineup: [], bench: [], initialLineup: [], initialBench: [],
    simPointsDelta: 0, simPlayedMatches: 0, standingsTab: 'anual',
    pressArticles: [], pressSourceFilter: 'all', pressSearchQuery: '', pressExpanded: false
  };

  const lightboxState = { items: [], index: 0, triggerEl: null, isOpen: false };

  const FORMATIONS = {
    '4-2-3-1': [
      { x: 50, y: 88, role: 'ARQ' }, { x: 82, y: 70, role: 'LD' }, { x: 62, y: 74, role: 'DFC' }, { x: 38, y: 74, role: 'DFC' }, { x: 18, y: 70, role: 'LI' },
      { x: 38, y: 53, role: 'MCD' }, { x: 62, y: 53, role: 'MC' },
      { x: 80, y: 33, role: 'ED' }, { x: 50, y: 35, role: 'MCO' }, { x: 20, y: 33, role: 'EI' },
      { x: 50, y: 15, role: 'DC' }
    ],
    '4-3-3': [
      { x: 50, y: 88, role: 'ARQ' }, { x: 82, y: 70, role: 'LD' }, { x: 62, y: 74, role: 'DFC' }, { x: 38, y: 74, role: 'DFC' }, { x: 18, y: 70, role: 'LI' },
      { x: 50, y: 56, role: 'MCD' }, { x: 68, y: 44, role: 'MC' }, { x: 80, y: 22, role: 'ED' }, { x: 32, y: 44, role: 'MCO' }, { x: 20, y: 22, role: 'EI' },
      { x: 50, y: 14, role: 'DC' }
    ],
    '4-4-2': [
      { x: 50, y: 88, role: 'ARQ' }, { x: 82, y: 70, role: 'LD' }, { x: 62, y: 74, role: 'DFC' }, { x: 38, y: 74, role: 'DFC' }, { x: 18, y: 70, role: 'LI' },
      { x: 38, y: 52, role: 'MCD' }, { x: 62, y: 52, role: 'MC' }, { x: 82, y: 42, role: 'MD' }, { x: 38, y: 20, role: 'SD' }, { x: 18, y: 42, role: 'MI' },
      { x: 62, y: 16, role: 'DC' }
    ]
  };

  const DEFAULT_LINEUP = [
    { id: 'washington_aguerre', numero: 29, nombre: 'Washington Aguerre', posicion: 'ARQ', linea: 'portero', titular: true },
    { id: 'ignacio_alegre', numero: 28, nombre: 'Ignacio Alegre', posicion: 'LD', linea: 'defensa', titular: true },
    { id: 'german_pezzella', numero: 2, nombre: 'Germán Pezzella', posicion: 'DFC', linea: 'defensa', titular: true },
    { id: 'nahuel_herrera', numero: 34, nombre: 'Nahuel Herrera', posicion: 'DFC', linea: 'defensa', titular: true },
    { id: 'maximiliano_olivera', numero: 15, nombre: 'Maximiliano Olivera', posicion: 'LI', linea: 'defensa', titular: true },
    { id: 'eric_remedi', numero: 5, nombre: 'Eric Remedi', posicion: 'MCD', linea: 'volante', titular: true },
    { id: 'eduardo_darias', numero: 13, nombre: 'Eduardo Darias', posicion: 'MC', linea: 'volante', titular: true },
    { id: 'javier_cabrera', numero: 7, nombre: 'Javier Cabrera', posicion: 'ED', linea: 'ataque', titular: true },
    { id: 'leonardo_fernandez', numero: 10, nombre: 'Leonardo Fernández', posicion: 'MCO', linea: 'ataque', titular: true },
    { id: 'leonel_jaime', numero: 11, nombre: 'Leonel Jaime', posicion: 'EI', linea: 'ataque', titular: true },
    { id: 'matias_arezo', numero: 19, nombre: 'Matías Arezo', posicion: 'DC', linea: 'ataque', titular: true }
  ];

  const DEFAULT_BENCH = [
    { id: 'sebastian_britos', numero: 1, nombre: 'Sebastián Britos', posicion: 'ARQ', linea: 'portero', titular: false },
    { id: 'mauricio_lemos', numero: 3, nombre: 'Mauricio Lemos', posicion: 'DFC', linea: 'defensa', titular: false },
    { id: 'lucas_ferreira', numero: 6, nombre: 'Lucas Ferreira', posicion: 'DFC', linea: 'defensa', titular: false },
    { id: 'diego_laxalt', numero: 93, nombre: 'Diego Laxalt', posicion: 'LI', linea: 'defensa', titular: false },
    { id: 'thiago_espinosa', numero: 26, nombre: 'Thiago Espinosa', posicion: 'LI', linea: 'defensa', titular: false },
    { id: 'lucas_hernandez', numero: 27, nombre: 'Lucas Hernández', posicion: 'LI', linea: 'defensa', titular: false },
    { id: 'jesus_trindade', numero: 21, nombre: 'Jesús Trindade', posicion: 'MCD', linea: 'volante', titular: false },
    { id: 'nicolas_fernandez', numero: 8, nombre: 'Nicolás Fernández', posicion: 'MC', linea: 'volante', titular: false },
    { id: 'leandro_umpierrez', numero: 32, nombre: 'Leandro Umpiérrez', posicion: 'MCO', linea: 'ataque', titular: false },
    { id: 'luis_miguel_angulo', numero: 77, nombre: 'Luis Miguel Angulo', posicion: 'EI', linea: 'ataque', titular: false },
    { id: 'abel_hernandez', numero: 99, nombre: 'Abel Hernández', posicion: 'DC', linea: 'ataque', titular: false },
    { id: 'facundo_batista', numero: 9, nombre: 'Facundo Batista', posicion: 'DC', linea: 'ataque', titular: false }
  ];

  const TRIVIA_QUESTIONS = [
    { cat: 'general', catName: 'Fundación & Raíces', q: '¿En qué fecha exacta y en qué histórico enclave se fundó nuestra institución (CURCC / Club Atlético Peñarol)?', opts: ['28 de septiembre de 1891 en la Villa Peñarol', '14 de mayo de 1899 en La Blanqueada', '18 de julio de 1900 en el Centro de Montevideo', '25 de agosto de 1891 en Pocitos'], ans: 0, exp: 'El 28 de septiembre de 1891 los trabajadores ferroviarios fundaron el CURCC en la Villa Peñarol, decano del fútbol uruguayo.' },
    { cat: 'libertadores', catName: 'Copas Libertadores', q: '¿Quién convirtió el gol agónico en el minuto 120 en Santiago de Chile para ganar la quinta Copa Libertadores en 1987?', opts: ['Diego "La Fiera" Aguirre', 'Fernando Morena', 'Alberto Spencer', 'Jorge Cabrera'], ans: 0, exp: 'Diego Aguirre cruzó un remate de zurda a los 120 minutos ante América de Cali en Santiago, sellando la quinta Libertadores.' },
    { cat: 'libertadores', catName: 'Copas Libertadores', q: '¿Quién es el máximo goleador histórico de toda la Copa CONMEBOL Libertadores con 54 goles?', opts: ['Alberto "Cabeza Mágica" Spencer', 'Fernando Morena', 'Pedro Virgilio Rocha', 'Juan Alberto Schiaffino'], ans: 0, exp: 'Alberto Spencer ostenta el récord absoluto de la Libertadores con 54 goles (48 con Peñarol).' },
    { cat: 'libertadores', catName: 'Copas Libertadores', q: '¿Contra qué tres gigantes de Europa conquistó Peñarol sus 3 Copas Intercontinentales?', opts: ['Benfica (1961), Real Madrid (1966) y Aston Villa (1982)', 'Milan (1961), Real Madrid (1966) y Liverpool (1982)', 'Benfica (1960), Inter (1966) y Hamburgo (1982)', 'Ajax (1961), Real Madrid (1966) y Juventus (1982)'], ans: 0, exp: 'Tricampeón mundial venciendo a Benfica (1961), Real Madrid (1966) y Aston Villa (1982).' },
    { cat: 'idolos', catName: 'Ídolos Eternos', q: '¿Qué legendario capitán disputó 574 partidos oficiales jugando exclusivamente en Peñarol?', opts: ['Néstor "Tito" Gonçalves', 'Obdulio Varela', 'William Martínez', 'Walter Olivera'], ans: 0, exp: 'Néstor "Tito" Gonçalves jugó solo en Peñarol (1957–1970): 3 Libertadores, 2 Intercontinentales y 9 Uruguayos.' },
    { cat: 'records', catName: 'Récords & Hazañas', q: '¿Qué récord imbatible estableció Fernando Morena el 16 de julio de 1978 ante Huracán Buceo?', opts: ['Anotó 7 goles en un mismo partido oficial', 'Convirtió 5 goles de cabeza en un solo tiempo', 'Marcó 3 goles en menos de 4 minutos', 'Anotó 4 goles de tiro libre en un partido'], ans: 0, exp: 'Fernando Morena anotó 7 goles en el 7-0 ante Huracán Buceo, récord absoluto de Primera División uruguaya.' },
    { cat: 'records', catName: 'Récords & Hazañas', q: '¿Cuántos minutos con valla invicta consecutiva acumuló Ladislao Mazurkiewicz en 1968?', opts: ['987 minutos', '720 minutos', '840 minutos', '1040 minutos'], ans: 0, exp: 'Ladislao Mazurkiewicz mantuvo su arco invicto 987 minutos en el Uruguayo 1968.' },
    { cat: 'clasicos', catName: 'Clásicos Inolvidables', q: '¿Por qué se conoce al clásico del 23 de abril de 1987 como "El Clásico de los 8 contra 11"?', opts: ['Peñarol sufrió 3 expulsiones y aun así ganó 2-1 con gol de Diego Aguirre', 'Nacional jugó con 8 futbolistas por lesión', 'Peñarol defendió un 0-0 con 8 jugadores durante 85 minutos', 'El partido terminó con 8 jugadores aurinegros festejando'], ans: 0, exp: 'Con 3 expulsados, Peñarol atacó y Diego Aguirre anotó el 2-1 definitivo a los 82 minutos.' },
    { cat: 'clasicos', catName: 'Clásicos Inolvidables', q: '¿Qué hecho originó el célebre "Clásico de la Fuga" el 9 de octubre de 1949?', opts: ['Nacional perdía 2-0 ante la Máquina del 49 y no salió a jugar el 2° tiempo', 'Peñarol ganó 5-0 escapándose en la Tabla Anual', 'Se suspendió por un apagón en el Centenario', 'El arquero rival se retiró por el túnel'], ans: 0, exp: 'Peñarol ganaba 2-0 (Ghiggia y Míguez) y Nacional no salió a jugar el complemento.' },
    { cat: 'clasicos', catName: 'Clásicos Inolvidables', q: '¿Cuál fue el marcador del histórico clásico del 27 de abril de 2014?', opts: ['Peñarol 5 - 0 Nacional', 'Peñarol 4 - 0 Nacional', 'Peñarol 5 - 1 Nacional', 'Peñarol 6 - 0 Nacional'], ans: 0, exp: 'Goleada 5-0 con tantos de Zalayeta, Macaluso, Japo Rodríguez y doblete de Aguiar.' },
    { cat: 'records', catName: 'Récords & Hazañas', q: '¿Cuántos goles oficiales convirtió Fernando Morena en Peñarol según 1891 BD?', opts: ['350 goles', '280 goles', '310 goles', '215 goles'], ans: 0, exp: 'Fernando Morena es el máximo artillero histórico del Decano con 350 goles oficiales.' },
    { cat: 'cds', catName: 'Estadio Campeón del Siglo', q: '¿Cuándo se inauguró el Estadio Campeón del Siglo y quién convirtió el primer gol?', opts: ['28 de marzo de 2016 — Diego Forlán', '28 de septiembre de 2015 — Marcelo Zalayeta', '19 de abril de 2016 — Leonardo Fernández', '31 de octubre de 2016 — Diego Aguirre'], ans: 0, exp: 'Inaugurado el 28/03/2016 con triunfo 4-1 ante River Plate argentino; Diego Forlán hizo el primer gol.' },
    { cat: 'records', catName: 'Récords & Hazañas', q: '¿En qué años conquistó Peñarol sus dos Quinquenios de Oro?', opts: ['1958-1962 y 1993-1997', '1960-1964 y 1995-1999', '1955-1959 y 1990-1994', '1965-1969 y 1980-1984'], ans: 0, exp: 'Peñarol es el único club uruguayo con dos Quinquenios de Oro: 1958-1962 y 1993-1997.' },
    { cat: 'general', catName: 'Distinciones Mundiales', q: '¿Qué distinción otorgó la IFFHS a Peñarol en septiembre de 2009?', opts: ['Club Campeón del Siglo XX de Sudamérica (531 puntos)', 'Mejor club de la década de 1980', 'Club con mayor hinchada proporcional', 'Institución más laureada de América'], ans: 0, exp: 'La IFFHS proclamó oficialmente a Peñarol como el Mejor Club del Siglo XX de Sudamérica.' },
    { cat: 'libertadores', catName: 'Copas Libertadores', q: '¿Quién anotó el gol agónico en el minuto 89 en Santiago para ganar la Libertadores 1982 ante Cobreloa?', opts: ['Fernando Morena', 'Venancio Ramos', 'Jair Gonçalves', 'Ernesto Vargas'], ans: 0, exp: 'Morena conectó de derecha un centro de Ramos a los 89 minutos en el Nacional de Santiago.' },
    { cat: 'idolos', catName: 'Ídolos Eternos', q: '¿Quién fue el capitán y emblema del Segundo Quinquenio (1993-1997)?', opts: ['Pablo Javier Bengoechea', 'Gabriel Cedrés', 'Antonio Pacheco', 'Darío Silva'], ans: 0, exp: 'Pablo "El Profesor" Bengoechea fue el capitán y arquitecto del Quinquenio 93-97.' },
    { cat: 'idolos', catName: 'Ídolos Eternos', q: '¿Qué ídolo disputó 475 partidos oficiales con Peñarol y conquistó 8 Campeonatos Uruguayos?', opts: ['Antonio "Tony" Pacheco', 'Marcelo Zalayeta', 'Darío Rodríguez', 'Cristian "Cebolla" Rodríguez'], ans: 0, exp: 'Antonio "Tony" Pacheco vistió la aurinegra en 475 encuentros oficiales.' },
    { cat: 'libertadores', catName: 'Copas Libertadores', q: '¿Quién anotó el primer gol de la historia de la Copa Libertadores el 19 de abril de 1960?', opts: ['Carlos "Lucho" Borges', 'Alberto Spencer', 'Luis Cubilla', 'José Sasía'], ans: 0, exp: 'Carlos "Lucho" Borges abrió la cuenta a los 13 minutos en el 7-1 ante Jorge Wilstermann.' },
    { cat: 'records', catName: 'Récords & Hazañas', q: '¿Cuál es el récord histórico de partidos invicto en el Campeonato Uruguayo que ostenta Peñarol?', opts: ['56 partidos consecutivos invicto (1966-1969)', '42 partidos consecutivos invicto', '34 partidos consecutivos invicto', '62 partidos consecutivos invicto'], ans: 0, exp: 'Entre 1966 y 1969 Peñarol hilvanó 56 partidos invicto en el Campeonato Uruguayo.' },
    { cat: 'libertadores', catName: 'Copas Libertadores', q: '¿En qué final de Copa Libertadores Peñarol remontó un 0-2 para ganar 4-2 a River Plate argentino?', opts: ['Final de 1966 en Santiago de Chile', 'Final de 1961 en San Pablo', 'Final de 1982 en Santiago', 'Final de 1960 en Asunción'], ans: 0, exp: 'El 20/05/1966 en Santiago Peñarol remontó 0-2 y venció 4-2 con goles de Spencer (2), Abbadie y Rocha.' }
  ];

  // ==================== SEGURIDAD XSS & UTILIDADES PURAS ====================
  function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function safeUrl(rawUrl, fallback = '#') {
    if (typeof rawUrl !== 'string') return fallback;
    // Strip standard whitespace + zero-width/BOM invisible characters before validation
    const trimmed = rawUrl.replace(/[\u200B-\u200D\uFEFF]/g, '').trim();
    if (!trimmed || /[\u0000-\u001F\u007F]/.test(trimmed)) return fallback;
    if (/^(javascript|vbscript|data|file|blob):/i.test(trimmed) || trimmed.startsWith('//')) return fallback;
    if (trimmed.startsWith('#')) return /^#[a-zA-Z0-9_-]+$/.test(trimmed) ? trimmed : fallback;
    if (/^https?:\/\//i.test(trimmed)) {
      try {
        const u = new URL(trimmed);
        if ((u.protocol === 'https:' || u.protocol === 'http:') && !u.username && !u.password) return u.href;
      } catch (_) {}
      return fallback;
    }
    // Block both raw and percent-encoded path traversal (.. / %2e%2e) and enforce directory boundary
    const decoded = (() => { try { return decodeURIComponent(trimmed); } catch (_) { return trimmed; } })();
    if (trimmed.includes('..') || decoded.includes('..') || trimmed.includes('\\') || decoded.includes('\\')) return fallback;
    if (/^\/?(?:(?:assets|data|css|js)\/[a-zA-Z0-9._/?=&%-]+|(?:index\.html|llms\.txt|manifest\.json)(?:[?#][a-zA-Z0-9._/?=&%-]*)?)$/i.test(trimmed)) {
      return trimmed;
    }
    return fallback;
  }

  function safeImgSrc(rawSrc, fallback = 'assets/img/escudo_penarol_oficial.svg') {
    return safeUrl(rawSrc, fallback);
  }

  function normalizeText(value) {
    return String(value || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
  }

  function parseDgInt(dg) {
    const n = parseInt(String(dg || '0').replace('+', ''), 10);
    return Number.isNaN(n) ? 0 : n;
  }

  // Exact timezone-independent UTC-3 calendar comparison (invariant across client DST & timezones)
  function isMatchToday(fechaIso, nowMs) {
    if (!fechaIso) return false;
    const matchMs = Date.parse(fechaIso);
    if (Number.isNaN(matchMs)) return false;
    const refMs = typeof nowMs === 'number' ? nowMs : Date.now();
    const nowUy = new Date(refMs - UY_OFFSET_MS);
    const matchUy = new Date(matchMs - UY_OFFSET_MS);
    return nowUy.getUTCFullYear() === matchUy.getUTCFullYear() &&
           nowUy.getUTCMonth() === matchUy.getUTCMonth() &&
           nowUy.getUTCDate() === matchUy.getUTCDate();
  }

  function fisherYatesShuffle(arr, rng = Math.random) {
    const out = arr.slice();
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(rng() * (i + 1));
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  }

  function prepareTriviaQuestion(q, rng = Math.random) {
    const paired = fisherYatesShuffle(q.opts.map((text, idx) => ({ text, isCorrect: idx === q.ans })), rng);
    return Object.assign({}, q, { opts: paired.map(p => p.text), ans: paired.findIndex(p => p.isCorrect) });
  }

  function getTriviaQuestionsPool(cat, rng = Math.random) {
    const list = (!cat || cat === 'all') ? TRIVIA_QUESTIONS : TRIVIA_QUESTIONS.filter(q => q.cat === cat);
    return fisherYatesShuffle(list.length ? list : TRIVIA_QUESTIONS, rng).map(q => prepareTriviaQuestion(q, rng));
  }

  function computeTriviaPct(correctCount, total) {
    if (!total || total <= 0) return 0;
    return Math.max(0, Math.min(100, Math.round((correctCount / total) * 100)));
  }

  function applyStandingsSimulation(sourceData, standingsTab, simPointsDelta, simPlayedMatches) {
    const rows = (sourceData || []).map(r => {
      const isPen = Boolean(r.es_penarol || (r.equipo && r.equipo.toLowerCase().includes('peñarol')));
      const apply = isPen && standingsTab !== 'libertadores';
      return Object.assign({}, r, {
        es_penarol: isPen,
        pts_calc: (r.pts || 0) + (apply ? (simPointsDelta || 0) : 0),
        pj_calc: (r.pj || 0) + (apply ? (simPlayedMatches || 0) : 0)
      });
    });
    rows.sort((a, b) => (b.pts_calc - a.pts_calc) || (parseDgInt(b.dg) - parseDgInt(a.dg)) || ((b.gf || 0) - (a.gf || 0)));
    return rows;
  }

  const CREST_MAP = [
    ['cerro largo', 'escudo_cerro_largo.webp'], ['cerro porteno', 'escudo_cerro_porteno.webp'], ['cerro', 'escudo_cerro.webp'],
    ['defensor', 'escudo_defensor_sporting.webp'], ['wanderers', 'escudo_montevideo_wanderers.webp'], ['liverpool', 'escudo_liverpool.webp'],
    ['racing', 'escudo_racing.webp'], ['nacional', 'escudo_nacional.webp'], ['danubio', 'escudo_danubio.webp'],
    ['boston', 'escudo_boston_river.webp'], ['progreso', 'escudo_progreso.webp'], ['maldonado', 'escudo_deportivo_maldonado.webp'],
    ['torque', 'escudo_montevideo_city_torque.webp'], ['albion', 'escudo_albion.webp'], ['central', 'escudo_central_espanol.webp'],
    ['juventud', 'escudo_juventud.webp'], ['miramar', 'escudo_miramar_misiones.webp'], ['corinthians', 'escudo_corinthians.webp'],
    ['platense', 'escudo_platense.webp'], ['santa fe', 'escudo_independiente_santa_fe.webp'], ['flamengo', 'escudo_flamengo.webp'],
    ['palmeiras', 'escudo_palmeiras.webp'], ['boca', 'escudo_boca_juniors.webp'], ['estudiantes', 'escudo_estudiantes.webp']
  ];

  function resolveClubCrest(team) {
    if (!team) return 'assets/img/escudos/escudo_auf.svg';
    const rawName = (team.nombre || team.equipo || '').toLowerCase();
    if (team.es_penarol || rawName.includes('peñarol') || rawName.includes('penarol')) return 'assets/img/escudos/escudo_penarol.webp';
    if (team.escudo && (team.escudo.startsWith('assets/img/escudos/') || /\.(webp|png|svg)$/i.test(team.escudo))) {
      return safeImgSrc(team.escudo, 'assets/img/escudos/escudo_auf.svg');
    }
    const norm = normalizeText(rawName).replace(/[^a-z0-9 ]/g, '').trim();
    if (state.escudosCatalog?.alias_index) {
      const slug = state.escudosCatalog.alias_index[norm];
      const entry = slug && state.escudosCatalog.clubes?.[slug];
      if (entry) return safeImgSrc(entry.ruta_webp || entry.escudo, 'assets/img/escudos/escudo_auf.svg');
    }
    for (const [kw, file] of CREST_MAP) {
      if (norm.includes(kw)) return 'assets/img/escudos/' + file;
    }
    if (team.logo && /^https?:\/\//i.test(team.logo)) return safeImgSrc(team.logo, 'assets/img/escudos/escudo_auf.svg');
    return 'assets/img/escudos/escudo_auf.svg';
  }

  function getPlayerLineGroup(player) {
    if (!player) return 'VOL';
    const pos = String(player.posicion || '').toUpperCase().trim();
    if (pos === 'ARQ' || pos === 'GK') return 'ARQ';
    if (['LD', 'LI', 'DFC', 'DF', 'DEF', 'CAR'].includes(pos)) return 'DEF';
    if (['MCD', 'MC', 'MD', 'MI', 'MCO', 'VOL', 'MED'].includes(pos)) return 'VOL';
    if (['ED', 'EI', 'SD', 'DC', 'DEL', 'ATA', 'EXT'].includes(pos)) return 'ATA';
    const linea = normalizeText(player.linea);
    if (linea.includes('portero') || linea.includes('arq')) return 'ARQ';
    if (linea.includes('def')) return 'DEF';
    if (linea.includes('vol') || linea.includes('med')) return 'VOL';
    return 'ATA';
  }

  function orderLineupForPitch(players11) {
    const slotOrder = [
      p => p.posicion === 'ARQ', p => p.posicion === 'LD', p => p.posicion === 'DFC', p => p.posicion === 'DFC', p => p.posicion === 'LI',
      p => p.posicion === 'MCD', p => p.posicion === 'MC', p => p.posicion === 'ED' || p.posicion === 'MD',
      p => p.posicion === 'MCO' || p.posicion === 'SD', p => p.posicion === 'EI' || p.posicion === 'MI', p => p.posicion === 'DC'
    ];
    const remaining = players11.slice(0, 11);
    const ordered = new Array(11).fill(null);
    slotOrder.forEach((pred, idx) => {
      const i = remaining.findIndex(pred);
      if (i !== -1) ordered[idx] = remaining.splice(i, 1)[0];
    });
    for (let i = 0; i < 11; i++) if (!ordered[i] && remaining.length) ordered[i] = remaining.shift();
    return ordered.filter(Boolean);
  }

  // Export pure helpers when running in Node (for property-based tests & verification)
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
      APP_VERSION, FORMATIONS, DEFAULT_LINEUP, DEFAULT_BENCH, TRIVIA_QUESTIONS,
      escapeHtml, safeUrl, safeImgSrc, normalizeText, parseDgInt, isMatchToday,
      fisherYatesShuffle, prepareTriviaQuestion, getTriviaQuestionsPool, computeTriviaPct,
      applyStandingsSimulation, resolveClubCrest, getPlayerLineGroup, orderLineupForPitch
    };
  }
  if (typeof document === 'undefined' || typeof window === 'undefined') return;

  // ==================== UI HELPERS: TOASTS, LAZY SHIMMER, FETCH ====================
  function showToast(message, type = 'gold') {
    if (!message) return;
    let region = $('manya-toast-region');
    if (!region) {
      region = document.createElement('div');
      region.id = 'manya-toast-region';
      region.className = 'manya-toast-region';
      region.setAttribute('role', 'status');
      region.setAttribute('aria-live', 'polite');
      region.setAttribute('aria-atomic', 'true');
      document.body.appendChild(region);
    }
    while (region.children.length >= 3) region.removeChild(region.firstChild);
    const toast = document.createElement('div');
    const variant = ['success', 'warning', 'info', 'gold'].includes(type) ? type : 'gold';
    toast.className = `manya-toast toast-${variant}`;
    toast.textContent = String(message);
    region.appendChild(toast);
    setTimeout(() => {
      toast.classList.add('is-hiding');
      setTimeout(() => { if (toast.parentNode) toast.parentNode.removeChild(toast); }, 260);
    }, 3200);
  }

  function enhanceLazyImages(rootEl) {
    if (!rootEl) return;
    rootEl.querySelectorAll('img').forEach(img => {
      const wrap = img.closest('.ig-img-wrap, .ig-post-media-wrap, .tattoo-img-wrap');
      const fb = img.getAttribute('data-fallback-src');
      const applyFb = () => {
        if (fb && !img.dataset.fallbackApplied) {
          img.dataset.fallbackApplied = '1';
          img.src = safeImgSrc(fb);
          return true;
        }
        return false;
      };
      if (fb) img.addEventListener('error', applyFb);
      if (img.getAttribute('loading') !== 'lazy' && !img.classList.contains('manya-lazy-img')) return;
      img.classList.add('manya-lazy-img');
      const done = () => {
        img.classList.remove('is-loading');
        img.classList.add('is-loaded');
        if (wrap) wrap.classList.remove('is-loading');
      };
      if (img.complete && img.naturalWidth > 0) done();
      else {
        img.classList.add('is-loading');
        if (wrap) wrap.classList.add('is-loading');
        img.addEventListener('load', done, { once: true });
        img.addEventListener('error', () => { if (!applyFb()) done(); }, { once: true });
      }
    });
  }

  async function loadJsonSafe(path) {
    try {
      const r = await fetch(`${path}?v=${APP_VERSION}_${Math.floor(Date.now() / 300000)}`);
      return r.ok ? await r.json() : null;
    } catch (_) {
      return null;
    }
  }

  function startCountdown(isoString) {
    const target = Date.parse(isoString || '');
    if (Number.isNaN(target)) return;
    if (window._manyaCountdownInterval) clearInterval(window._manyaCountdownInterval);
    const els = { d: $('cd-days'), h: $('cd-hours'), m: $('cd-mins'), s: $('cd-secs') };
    const tick = () => {
      const diff = Math.max(0, target - Date.now());
      if (els.d) els.d.textContent = String(Math.floor(diff / 86400000)).padStart(2, '0');
      if (els.h) els.h.textContent = String(Math.floor((diff % 86400000) / 3600000)).padStart(2, '0');
      if (els.m) els.m.textContent = String(Math.floor((diff % 3600000) / 60000)).padStart(2, '0');
      if (els.s) els.s.textContent = String(Math.floor((diff % 60000) / 1000)).padStart(2, '0');
    };
    tick();
    window._manyaCountdownInterval = setInterval(tick, 1000);
  }

  // ==================== MATCH CENTER ====================
  function renderMatchHero(live) {
    if (!live) return;
    const fase = live.fase_partido || 'PREVIA';
    const act = live.partido_activo || {};
    const prox = live.proximo_partido || {};
    const resTemp = live.resumen_temporada || {};
    const w = live.clima_campeon_del_siglo || {};
    const wm = w.pronostico_partido || {};
    const featured = (fase === 'EN_VIVO' || fase === 'POST_PARTIDO' || live.estado_ciclo_vida === 'POST_48H')
      ? (act.local ? act : prox) : (prox.local ? prox : act);

    if (wm.disponible && wm.temperatura_c !== undefined) {
      setText('hero-weather', `🌦️ Pronóstico Partido: ${wm.temperatura_c}°C • ${wm.condicion || ''} (Lluvia ${wm.prob_lluvia_pct ?? 0}% • Viento ${wm.viento_kmh ?? 12} km/h)`);
    } else if (w.temperatura_c !== undefined) {
      setText('hero-weather', `🌡️ Campeón del Siglo: ${w.temperatura_c}°C • ${w.condicion || 'Despejado'} (Viento ${w.viento_kmh || 12} km/h)`);
    }

    const loc = featured.local || { nombre: 'Peñarol', es_penarol: true, goles: '-' };
    const vis = featured.visitante || { nombre: 'Rival', es_penarol: false, goles: '-' };
    const paintSide = (side, team, roleTxt) => {
      const nm = $(`hero-${side}-name`), img = $(`hero-${side}-crest`), wr = $(`hero-${side}-crest-wrap`);
      if (nm) { nm.textContent = team.nombre; nm.className = 'match-team-name ' + (team.es_penarol ? 'is-penarol' : ''); }
      if (img) { img.src = resolveClubCrest(team); img.alt = 'Escudo Oficial de ' + team.nombre; }
      if (wr) wr.className = 'hero-crest-wrap ' + (team.es_penarol ? 'is-penarol' : 'is-rival');
      setText(`hero-${side}-tag`, team.es_penarol ? `${roleTxt} • El Decano 1891` : `${roleTxt} • Torneo Oficial AUF`);
    };
    paintSide('home', loc, 'Local');
    paintSide('away', vis, 'Visitante');

    const cdGrid = $('hero-countdown-grid'), liveBox = $('hero-live-score-container');
    const heroBadge = $('hero-match-badge'), tDate = $('hero-match-date');

    if (fase === 'EN_VIVO') {
      if (cdGrid) cdGrid.style.display = 'none';
      if (liveBox) liveBox.style.display = 'flex';
      setText('hero-score-status-pill', `🔴 EN VIVO • ${featured.minuto_reloj || '1T'}`);
      setText('hero-live-score-home', loc.goles ?? '0');
      setText('hero-live-score-away', vis.goles ?? '0');
      if (heroBadge) { heroBadge.textContent = `🔴 EN VIVO • ${(featured.torneo || 'CAMPEONATO URUGUAYO').toUpperCase()}`; heroBadge.style.cssText = 'background:#ef4444;color:#fff;font-weight:900;'; }
      if (tDate) { tDate.textContent = `🔴 EN DIRECTO (${featured.minuto_reloj || '1T'}) • ${featured.torneo || ''}`; tDate.style.color = '#f87171'; }
    } else if (fase === 'POST_PARTIDO' || live.estado_ciclo_vida === 'POST_48H') {
      if (cdGrid) cdGrid.style.display = 'none';
      if (liveBox) liveBox.style.display = 'flex';
      setText('hero-score-status-pill', resTemp.campeon_anual ? '🏁 FINAL • CAMPEÓN ANUAL' : '🏁 FINALIZADO');
      setText('hero-live-score-home', loc.goles ?? '-');
      setText('hero-live-score-away', vis.goles ?? '-');
      if (heroBadge) { heroBadge.textContent = `🏁 RESULTADO FINAL • ${(featured.torneo || 'CAMPEONATO URUGUAYO').toUpperCase()}`; heroBadge.style.cssText = 'background:#10b981;color:#052e16;font-weight:900;'; }
      if (tDate) { tDate.textContent = `🏁 FINALIZADO • ${featured.fecha_legible || ''} • ${featured.torneo || ''}`; tDate.style.color = '#34d399'; }
    } else {
      if (cdGrid) cdGrid.style.display = 'grid';
      if (liveBox) liveBox.style.display = 'none';
      const esHoyReal = featured.es_hoy === true && isMatchToday(featured.fecha_iso);
      if (heroBadge) { heroBadge.textContent = (esHoyReal ? '🟡⚫ ¡HOY JUEGA PEÑAROL! • ' : '★ PRÓXIMO PARTIDO • ') + (featured.torneo || 'CAMPEONATO URUGUAYO').toUpperCase(); heroBadge.style.cssText = 'background:#ffd100;color:#09090b;font-weight:900;'; }
      if (tDate) { tDate.textContent = `${esHoyReal ? '🟡⚫ HOY' : '★ PRÓXIMO'} • ${featured.fecha_legible || ''} • ${featured.torneo || ''}`; tDate.style.color = 'var(--manya-gold)'; }
      startCountdown(featured.fecha_iso);
    }

    setText('hero-match-venue', `🏟️ ${featured.estadio || 'Estadio Campeón del Siglo'}${featured.juez ? ' • Árbitro: ' + featured.juez : ''}`);
    const tScorers = $('hero-scorers-strip');
    if (tScorers) {
      tScorers.style.display = featured.goles_texto ? 'inline-flex' : 'none';
      tScorers.textContent = featured.goles_texto ? `⚽ Goles: ${featured.goles_texto}` : '';
    }

    const pts = resTemp.penarol_anual_pts || 69, dg = resTemp.penarol_anual_dg || '+27', pj = resTemp.penarol_anual_pj || 37;
    const defInfo = resTemp.definicion_uruguayo || {};
    const m1 = $('hero-meta-box-1'), m2 = $('hero-meta-box-2'), m3 = $('hero-meta-box-3');
    if (m1) {
      m1.innerHTML = prox.es_definicion_final
        ? `<span>🏆 Próximo Horizonte • Gran Final</span><strong>${escapeHtml(prox.nombre)}</strong> — ${escapeHtml(prox.fecha_legible)}. Semifinal: ${escapeHtml(defInfo.semifinal || 'Racing vs Liverpool')}.`
        : `<span>🎟️ Próximo Compromiso &amp; Sede</span><strong>${escapeHtml(prox.nombre || featured.nombre)}</strong> en ${escapeHtml(prox.estadio || featured.estadio)} (${escapeHtml(prox.fecha_legible || '')}).`;
    }
    if (m2) {
      const ytUrl = safeUrl(featured.video_youtube_url, '');
      m2.innerHTML = ytUrl
        ? `<span>🎬 Resumen Oficial &amp; TV</span>Reviví los goles en <a href="${escapeHtml(ytUrl)}" target="_blank" rel="noopener noreferrer" style="color:var(--manya-gold);font-weight:800;text-decoration:underline;">YouTube (1891 BD) ↗</a> • TV: <strong>${escapeHtml(featured.tv || 'VTV Plus / Disney+')}</strong>.`
        : `<span>📺 Transmisión Oficial</span>En vivo por <strong>${escapeHtml(featured.tv || 'VTV Plus / Disney+ Premium')}</strong>.`;
    }
    if (m3) {
      const crown = resTemp.campeon_anual ? 'Campeón Tabla Anual' : `#${resTemp.penarol_anual_pos || 1} Tabla Anual`;
      m3.innerHTML = `<span>🏆 Tabla Anual Oficial AUF</span><strong id="hero-last-result">Peñarol ${escapeHtml(pts)} pts (${escapeHtml(crown)})</strong> • ${escapeHtml(dg)} DG (${escapeHtml(pj)} PJ) • Libertadores 2027.`;
    }

    const tickerEl = $('manya-live-ticker');
    if (tickerEl) {
      tickerEl.style.display = live.alerta_banner ? 'flex' : 'none';
      if (live.alerta_banner) { setText('ticker-text', live.alerta_banner); tickerEl.style.borderColor = fase === 'EN_VIVO' ? '#ef4444' : '#ffd100'; }
    }
    renderRecentFormStrip(live);
    renderLiveTimeline(live);
    const pTitle = $('pizarra-title'), pSub = $('pizarra-subtitle');
    if (pTitle && pSub) {
      pTitle.innerHTML = prox.es_definicion_final
        ? '👕 Pizarra Táctica: <span>Armá tu 11 para la Gran Final 2026</span>'
        : `👕 Pizarra Táctica: <span>Armá tu 11 • ${escapeHtml(prox.nombre || 'Peñarol')}</span>`;
      pSub.textContent = `Plantel vigente 2026 • Armá tu alineación ideal para ${prox.estadio || 'el próximo partido'} (${prox.fecha_legible || ''}).`;
    }
    if (live.actualizado) setText('footer-last-sync', `Última sincronización automática: ${live.actualizado} (UY)`);
  }

  function renderRecentFormStrip(live) {
    const summaryEl = $('recent-form-summary');
    const recent = live.ultimos_resultados || [];
    if (!summaryEl || !recent.length) return;
    const pills = recent.slice(0, 5).map(m => {
      const loc = m.local || {}, vis = m.visitante || {};
      const gLoc = parseInt(loc.goles, 10), gVis = parseInt(vis.goles, 10);
      const gPen = loc.es_penarol ? gLoc : gVis, gRiv = loc.es_penarol ? gVis : gLoc;
      const rivNom = loc.es_penarol ? vis.nombre : loc.nombre;
      const cls = (!Number.isNaN(gPen) && !Number.isNaN(gRiv)) ? (gPen > gRiv ? 'is-win' : (gPen < gRiv ? 'is-loss' : 'is-draw')) : 'is-draw';
      const code = cls === 'is-win' ? 'V' : (cls === 'is-loss' ? 'D' : 'E');
      return `<span class="form-pill ${cls}" title="${escapeHtml(`${m.fecha_legible || ''} • ${m.estadio || ''}`)}"><strong>${code}</strong> ${escapeHtml(Number.isNaN(gPen) ? '-' : gPen)}-${escapeHtml(Number.isNaN(gRiv) ? '-' : gRiv)} vs ${escapeHtml(rivNom)}</span>`;
    }).join('');
    summaryEl.innerHTML = `<div class="muted-sm" style="margin-bottom:6px;"><strong>Últimos 5 partidos oficiales (ESPN / 1891 BD):</strong></div><div class="recent-form-strip">${pills}</div>`;
  }

  function renderLiveTimeline(live) {
    const card = $('match-center-live-card'), feed = $('live-timeline-feed');
    const eventos = live.minuto_a_minuto || [];
    if (!card || !feed) return;
    card.style.display = eventos.length ? 'block' : 'none';
    if (!eventos.length) return;
    const act = live.partido_activo || live.ultimo_partido || {};
    if (act.nombre) setText('timeline-card-title', `⏱️ Minuto a Minuto & Síntesis: ${act.nombre}`);
    feed.innerHTML = eventos.slice().reverse().map(e => `
      <div class="tl-row">
        <div class="tl-min"><span>${escapeHtml(e.minuto || '•')}</span></div>
        <div class="tl-body">
          <div class="tl-title">${escapeHtml(e.icono || '⚡')} ${escapeHtml(e.titulo || 'Incidencia')}</div>
          <div class="tl-desc">${escapeHtml(e.descripcion || e.texto || '')}</div>
        </div>
      </div>`).join('');
  }

  // ==================== TABLAS OFICIALES & SIMULADOR ====================
  function renderStandingsTabs() {
    const box = $('standings-tabs-container');
    if (!box || !state.live) return;
    const tabs = state.live.tablas_campeonatos?.length ? state.live.tablas_campeonatos : [
      { id: 'anual', nombre: 'Tabla Anual Oficial (AUF)', nombre_corto: 'Tabla Anual', icono: '🏆', badge: 'Oficial AUF' },
      { id: 'clausura', nombre: 'Torneo Clausura 2026', nombre_corto: 'Torneo Clausura', icono: '⚽', badge: 'Clausura' },
      { id: 'libertadores', nombre: 'Copa CONMEBOL Libertadores', nombre_corto: 'Copa Libertadores', icono: '🌎', badge: 'CONMEBOL' }
    ];
    if (!tabs.some(t => t.id === state.standingsTab)) state.standingsTab = state.live.torneo_activo_id || 'anual';
    box.setAttribute('role', 'tablist');
    box.innerHTML = tabs.map(t => {
      const act = t.id === state.standingsTab;
      return `<button type="button" role="tab" aria-selected="${act}" class="standings-pill ${act ? 'active' : ''}" data-tab="${escapeHtml(t.id)}"><span>${escapeHtml(t.icono || '🏆')} ${escapeHtml(t.nombre_corto || t.nombre)}</span>${t.badge ? `<span class="pill-badge">${escapeHtml(t.badge)}</span>` : ''}</button>`;
    }).join('');
    box.onclick = e => {
      const btn = e.target.closest('.standings-pill');
      const tabId = btn?.getAttribute('data-tab');
      if (tabId && tabId !== state.standingsTab) { state.standingsTab = tabId; renderStandingsTabs(); renderStandings(); }
    };
  }

  function renderStandings() {
    const tbody = $('standings-tbody');
    if (!state.live || !tbody) return;
    const resTemp = state.live.resumen_temporada || {};
    const tabs = state.live.tablas_campeonatos || [];
    const active = tabs.find(t => t.id === state.standingsTab) || tabs[0] || { id: 'anual', nombre: 'Tabla Anual Oficial (AUF)', icono: '🏆' };
    setText('standings-table-title', `${active.icono || '🏆'} ${active.nombre}`);
    setText('standings-context-badge', active.id === 'anual' ? 'OFICIAL AUF' : (active.id === 'libertadores' ? 'CONMEBOL' : 'CLAUSURA 2026'));

    const sub = $('standings-sub-info');
    if (sub) {
      sub.innerHTML = active.id === 'anual'
        ? `<strong>🏆 TABLA ANUAL ACUMULADA (AUF):</strong> <strong style="color:var(--manya-gold);">Peñarol ${resTemp.campeon_anual ? 'CAMPEÓN ANUAL' : 'líder'} con ${escapeHtml(resTemp.penarol_anual_pts || 69)} pts (${escapeHtml(resTemp.penarol_anual_dg || '+27')} DG)</strong> — Clasificado directo a la Gran Final y Libertadores 2027.`
        : (active.id === 'clausura'
          ? `<strong>⚽ TORNEO CLAUSURA 2026:</strong> Peñarol cerró con ${escapeHtml(resTemp.penarol_clausura_pts || 26)} pts en ${escapeHtml(resTemp.penarol_clausura_pj || 15)} PJ.`
          : '<strong>🌎 COPA CONMEBOL LIBERTADORES:</strong> Tabla oficial ordenada por posición, puntos y DG.');
    }

    const src = active.datos?.length ? active.datos : (state.standingsTab === 'clausura' ? state.live.tabla_clausura : (state.standingsTab === 'libertadores' ? state.live.tabla_libertadores : state.live.tabla_anual)) || [];
    const rows = applyStandingsSimulation(src, state.standingsTab, state.simPointsDelta, state.simPlayedMatches);
    const fbCrest = state.standingsTab === 'libertadores' ? 'assets/img/escudos/escudo_conmebol.svg' : 'assets/img/escudos/escudo_auf.svg';

    tbody.innerHTML = rows.map((r, i) => `
      <tr class="${r.es_penarol ? 'row-penarol' : ''}">
        <td class="col-pos">${i + 1}</td>
        <td class="col-team"><div class="team-cell"><img src="${escapeHtml(resolveClubCrest({ nombre: r.equipo, es_penarol: r.es_penarol, logo: r.logo, escudo: r.escudo }))}" data-fallback-src="${escapeHtml(fbCrest)}" alt="${escapeHtml(r.equipo)}" width="18" height="18" /><span class="team-name-label">${escapeHtml(r.equipo)}</span>${r.es_penarol ? '<span style="color:var(--manya-gold);font-weight:900;">★</span>' : ''}</div></td>
        <td class="col-stat col-pj">${escapeHtml(r.pj_calc)}</td><td class="col-stat col-pg">${escapeHtml(r.pg)}</td>
        <td class="col-stat col-pe">${escapeHtml(r.pe)}</td><td class="col-stat col-pp">${escapeHtml(r.pp)}</td>
        <td class="col-stat col-dg">${escapeHtml(r.dg)}</td>
        <td class="col-pts"><span class="pts-pill ${r.es_penarol ? 'is-leader' : ''}">${escapeHtml(r.pts_calc)}</span></td>
      </tr>`).join('');
    enhanceLazyImages(tbody);

    const btnToggle = $('btn-toggle-cols'), tableEl = document.querySelector('.manya-table');
    if (btnToggle && tableEl) {
      btnToggle.onclick = () => {
        const exp = tableEl.classList.toggle('show-all-cols');
        btnToggle.innerHTML = exp ? '<span>◀ Vista Compacta (PJ/DG/PTS)</span>' : '<span>👁️ Ver Detalle (PG/PE/PP)</span>';
      };
    }
  }

  function initSimulator() {
    const box = $('sim-matches-box'), resetBtn = $('sim-reset-btn');
    if (!box || !state.live) return;
    const resTemp = state.live.resumen_temporada || {}, prox = state.live.proximo_partido || {};

    if (resTemp.campeon_anual || prox.es_definicion_final) {
      setText('sim-panel-title', '🏆 Definición del Campeonato Uruguayo 2026');
      setText('sim-panel-desc', `Peñarol ganó la Tabla Anual (${resTemp.penarol_anual_pts || 69} pts) y disputa la Gran Final. Proyectá tu definición:`);
      if (resetBtn) resetBtn.style.display = 'none';
      const def = resTemp.definicion_uruguayo || {};
      let rivalPick = def.ganador_semifinal || (() => { try { const v = localStorage.getItem('manya_final_rival_pick'); return (v === 'Racing' || v === 'Liverpool') ? v : 'Liverpool'; } catch (_) { return 'Liverpool'; } })();
      const renderBracket = () => {
        box.innerHTML = `
          <div class="playoff-bracket-card">
            <div style="font-size:11.5px;font-weight:900;color:var(--manya-gold);text-transform:uppercase;">✅ OBJETIVOS CUMPLIDOS POR PEÑAROL</div>
            <ul style="font-size:12.5px;color:#e4e4e7;margin:8px 0 0 18px;line-height:1.55;">
              <li><strong>Campeón Tabla Anual 2026</strong> (${escapeHtml(resTemp.penarol_anual_pts || 69)} pts • ${escapeHtml(resTemp.penarol_anual_dg || '+27')} DG).</li>
              <li><strong>Fase de Grupos Libertadores 2027</strong> (Uruguay 1) y <strong>pase directo a la Gran Final</strong>.</li>
            </ul>
          </div>
          <div class="playoff-step">
            <div style="font-size:11px;color:var(--manya-gold);font-weight:800;text-transform:uppercase;">1. SEMIFINAL • ${escapeHtml(def.fecha_semifinal || '29/11/2026')}</div>
            <div style="font-size:13.5px;font-weight:800;color:#fff;margin:4px 0;">${escapeHtml(def.semifinal || 'Racing vs Liverpool')}</div>
            <div class="sim-btns">
              <button type="button" class="sim-btn ${rivalPick === 'Racing' ? 'active' : ''}" aria-pressed="${rivalPick === 'Racing'}" data-pick="Racing">Racing (Apertura)</button>
              <button type="button" class="sim-btn ${rivalPick === 'Liverpool' ? 'active' : ''}" aria-pressed="${rivalPick === 'Liverpool'}" data-pick="Liverpool">Liverpool (Clausura)</button>
            </div>
          </div>
          <div class="playoff-step" style="border-left-color:#10b981;">
            <div style="font-size:11px;color:#34d399;font-weight:800;text-transform:uppercase;">2. GRAN FINAL DEL URUGUAYO (IDA Y VUELTA)</div>
            <div style="font-size:14px;font-weight:900;color:#fff;margin:4px 0;">★ Peñarol vs ${escapeHtml(rivalPick)}</div>
            <div style="font-size:12px;color:#d4d4d8;">${escapeHtml(def.finales || 'Ida 3/12 • Vuelta 6/12/2026')}</div>
          </div>`;
      };
      box.onclick = e => {
        const pick = e.target.closest('[data-pick]')?.getAttribute('data-pick');
        if (pick === 'Racing' || pick === 'Liverpool') {
          rivalPick = pick;
          try { localStorage.setItem('manya_final_rival_pick', pick); } catch (_) {}
          renderBracket();
          showToast(`🏆 Gran Final proyectada: Peñarol vs ${pick}`, 'info');
        }
      };
      renderBracket();
      return;
    }

    if (resetBtn) resetBtn.style.display = 'inline-flex';
    const proxList = (state.live.proximos_partidos?.length ? state.live.proximos_partidos.slice(0, 3) : [prox]).map((m, i) => ({ id: String(i + 1), label: `${m.nombre || 'Próximo Partido'} (${m.estadio || ''})` }));
    const picks = {};
    const updateSim = () => {
      const entries = Object.values(picks);
      state.simPointsDelta = entries.reduce((a, b) => a + b, 0);
      state.simPlayedMatches = entries.length;
      setText('sim-delta-label', state.simPlayedMatches > 0 ? `+${state.simPointsDelta} pts en ${state.simPlayedMatches} PJ simulado(s)` : 'Tabla actual oficial (sin proyección)');
      renderStandings();
    };
    box.innerHTML = proxList.map(f => `
      <div class="sim-row" data-fid="${escapeHtml(f.id)}">
        <span><strong>${escapeHtml(f.label)}</strong></span>
        <div class="sim-btns">
          <button type="button" class="sim-btn" data-pts="3">Gana (+3)</button>
          <button type="button" class="sim-btn" data-pts="1">Empata (+1)</button>
          <button type="button" class="sim-btn" data-pts="0">Pierde (0)</button>
        </div>
      </div>`).join('');
    box.onclick = e => {
      const btn = e.target.closest('.sim-btn[data-pts]');
      if (!btn) return;
      const row = btn.closest('.sim-row');
      row.querySelectorAll('.sim-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      picks[row.getAttribute('data-fid')] = parseInt(btn.getAttribute('data-pts'), 10);
      updateSim();
    };
    if (resetBtn) resetBtn.onclick = () => { Object.keys(picks).forEach(k => delete picks[k]); box.querySelectorAll('.sim-btn').forEach(b => b.classList.remove('active')); updateSim(); showToast('↺ Puntaje oficial restaurado', 'info'); };
  }

  // ==================== PIZARRA TÁCTICA PRO 2026 (INCREMENTAL DOM) ====================
  function updatePresetButtonsUI() {
    [['preset-ultimo-11-btn', 'ultimo1891'], ['preset-ideal-11-btn', 'ideal']].forEach(([id, key]) => {
      const btn = $(id);
      if (btn) { const on = state.activeLineupPreset === key; btn.classList.toggle('active', on); btn.setAttribute('aria-pressed', String(on)); }
    });
  }

  function showTacticalToast(message, isSuccess = true) {
    const b = $('tactical-guidance-banner');
    if (!b) return;
    b.classList.add('active-action');
    b.innerHTML = `<span style="font-size:15px;">${isSuccess ? '✅' : 'ℹ️'}</span> <strong>${escapeHtml(message)}</strong>`;
    setTimeout(() => {
      if (state.selectedSlotIndex === null && state.selectedBenchIndex === null) {
        b.classList.remove('active-action');
        b.textContent = '💡 Tocá un titular en la cancha para sustituirlo o moverlo, o tocá un suplente para que ingrese.';
      }
    }, 3500);
  }

  function applyIdealLineup2026(silent = false) {
    if (!state.initialLineup.length) {
      state.initialLineup = DEFAULT_LINEUP.map(p => Object.assign({}, p));
      state.initialBench = DEFAULT_BENCH.map(p => Object.assign({}, p));
    }
    state.lineup = state.initialLineup.map(p => Object.assign({}, p));
    state.bench = state.initialBench.map(p => Object.assign({}, p));
    state.selectedSlotIndex = state.selectedBenchIndex = null;
    state.activeLineupPreset = 'ideal';
    updatePresetButtonsUI();
    renderTacticalBoard();
    if (!silent) { showTacticalToast('⭐ 11 Ideal 2026 cargado en la cancha.'); showToast('⭐ 11 Ideal 2026 cargado', 'gold'); }
  }

  function applyUltimoOnceAguirre() {
    const names = (state.squad?.ultimo_once_1891?.length >= 11 ? state.squad.ultimo_once_1891 : state.live?.partido_activo?.alineacion_1891) || null;
    if (!names || names.length < 11) { showTacticalToast('Último 11 oficial no disponible aún.', false); return; }
    const pool = (state.squad?.jugadores?.length >= 11 ? state.squad.jugadores : DEFAULT_LINEUP.concat(DEFAULT_BENCH)).map(p => Object.assign({}, p));
    const matched = new Set(), starters = [];
    names.slice(0, 11).forEach(raw => {
      const norm = normalizeText(raw), last = norm.split(' ').slice(-1)[0];
      const found = pool.find(p => !matched.has(p.id) && normalizeText(p.nombre) === norm) || pool.find(p => !matched.has(p.id) && normalizeText(p.nombre).includes(last));
      if (found) { matched.add(found.id); starters.push(found); }
    });
    pool.forEach(p => { if (starters.length < 11 && !matched.has(p.id)) { matched.add(p.id); starters.push(p); } });
    state.lineup = orderLineupForPitch(starters);
    state.bench = pool.filter(p => !matched.has(p.id));
    state.selectedSlotIndex = state.selectedBenchIndex = null;
    state.activeLineupPreset = 'ultimo1891';
    updatePresetButtonsUI();
    renderTacticalBoard();
    showTacticalToast('📋 Último 11 de Diego Aguirre (1891 BD) cargado.');
    showToast('📋 Último 11 de Aguirre cargado', 'success');
  }

  function updateBenchFilterChipsUI() {
    const bar = $('bench-line-filters');
    if (!bar) return;
    const counts = { all: state.bench.length, ARQ: 0, DEF: 0, VOL: 0, ATA: 0 };
    state.bench.forEach(p => { const g = getPlayerLineGroup(p); if (counts[g] !== undefined) counts[g]++; });
    const labels = { all: 'Todos', ARQ: 'ARQ', DEF: 'DEF', VOL: 'VOL', ATA: 'ATA' };
    bar.querySelectorAll('.bench-filter-chip').forEach(btn => {
      const line = btn.getAttribute('data-line') || 'all', on = line === state.benchLineFilter;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-selected', String(on));
      btn.innerHTML = `${escapeHtml(labels[line] || line)} <span class="bench-chip-count">(${counts[line] ?? 0})</span>`;
    });
  }

  function handlePitchSlotActivate(idx) {
    if (state.selectedBenchIndex !== null) {
      const bp = state.bench[state.selectedBenchIndex], sp = state.lineup[idx];
      state.lineup[idx] = bp; state.bench[state.selectedBenchIndex] = sp;
      state.selectedSlotIndex = state.selectedBenchIndex = null; state.activeLineupPreset = 'custom';
      updatePresetButtonsUI(); renderTacticalBoard();
      showTacticalToast(`🔄 Entra #${bp.numero} ${bp.nombre}, sale #${sp.numero} ${sp.nombre}`);
    } else if (state.selectedSlotIndex === idx) {
      state.selectedSlotIndex = null; renderTacticalBoard();
    } else if (state.selectedSlotIndex !== null) {
      const p1 = state.lineup[state.selectedSlotIndex], p2 = state.lineup[idx];
      state.lineup[state.selectedSlotIndex] = p2; state.lineup[idx] = p1;
      state.selectedSlotIndex = null; state.activeLineupPreset = 'custom';
      updatePresetButtonsUI(); renderTacticalBoard();
      showTacticalToast(`↔ Rotación: #${p1.numero} ↔ #${p2.numero}`);
    } else {
      state.selectedSlotIndex = idx; state.selectedBenchIndex = null; renderTacticalBoard();
    }
  }

  function renderTacticalBoard() {
    const pitch = $('tactical-pitch'), benchBox = $('tactical-bench'), banner = $('tactical-guidance-banner');
    if (!pitch) return;
    if (!state.lineup.length) applyIdealLineup2026(true);
    let layer = $('pitch-players-layer');
    if (!layer) {
      layer = document.createElement('div');
      layer.id = 'pitch-players-layer';
      layer.className = 'pitch-players-layer';
      pitch.appendChild(layer);
    }
    const coords = FORMATIONS[state.formation] || FORMATIONS['4-2-3-1'];
    // Incremental update: only mutate #pitch-players-layer (never tears down static pitch markings)
    layer.innerHTML = state.lineup.slice(0, 11).map((p, idx) => {
      const c = coords[idx] || { x: 50, y: 50, role: p.posicion };
      const sel = state.selectedSlotIndex === idx;
      const last = String(p.nombre || '').split(' ').slice(-1)[0];
      const role = c.role || p.posicion;
      const title = `#${p.numero} ${p.nombre} (${role})`;
      return `<div class="pitch-player ${sel ? 'selected' : ''}" role="button" tabindex="0" aria-pressed="${sel}" aria-label="Titular ${escapeHtml(title)}" data-slot="${idx}" style="left:${c.x}%;top:${c.y}%;" title="${escapeHtml(title)}"><div class="player-token">${escapeHtml(p.numero)}</div><div class="player-label">${escapeHtml(last)} <span style="color:var(--manya-gold);font-weight:900;">${escapeHtml(role)}</span></div></div>`;
    }).join('');

    updateBenchFilterChipsUI();
    if (benchBox) {
      const entries = state.bench.map((player, realIdx) => ({ player, realIdx, grp: getPlayerLineGroup(player) }))
        .filter(e => state.benchLineFilter === 'all' || e.grp === state.benchLineFilter);
      benchBox.innerHTML = entries.length
        ? entries.map(({ player: b, realIdx }) => `<button type="button" class="bench-btn ${state.selectedBenchIndex === realIdx ? 'selected' : ''}" aria-pressed="${state.selectedBenchIndex === realIdx}" data-bidx="${realIdx}"><strong style="color:var(--manya-gold);">#${escapeHtml(b.numero)}</strong> ${escapeHtml(b.nombre)} <span style="opacity:0.75;font-size:11px;">(${escapeHtml(b.posicion)})</span></button>`).join('')
        : `<div style="width:100%;padding:12px;text-align:center;font-size:12.5px;color:var(--text-secondary);border:1px dashed rgba(255,209,0,0.28);border-radius:8px;">Sin relevos en <strong>${escapeHtml(state.benchLineFilter)}</strong>. <button type="button" id="bench-reset-filter-btn" style="background:none;border:none;color:var(--manya-gold);font-weight:800;cursor:pointer;text-decoration:underline;">Ver todos</button></div>`;
    }
    if (banner) {
      if (state.selectedSlotIndex !== null) {
        const s = state.lineup[state.selectedSlotIndex];
        banner.classList.add('active-action');
        banner.innerHTML = `🟡 <strong>Titular: #${escapeHtml(s.numero)} ${escapeHtml(s.nombre)}.</strong> Tocá un suplente para cambiarlo o un titular para rotar.`;
      } else if (state.selectedBenchIndex !== null) {
        const sb = state.bench[state.selectedBenchIndex];
        banner.classList.add('active-action');
        banner.innerHTML = `🟢 <strong>Suplente: #${escapeHtml(sb.numero)} ${escapeHtml(sb.nombre)}.</strong> Tocá al titular que querés sustituir.`;
      } else {
        banner.classList.remove('active-action');
        banner.textContent = '💡 Tocá un titular en la cancha para sustituirlo o moverlo, o tocá un suplente para que ingrese.';
      }
    }
  }

  function exportLineupPNG() {
    const canvas = document.createElement('canvas');
    canvas.width = 1080; canvas.height = 1350;
    const ctx = canvas.getContext('2d');
    const prox = state.live?.proximo_partido;
    const matchLbl = prox?.es_definicion_final ? 'Gran Final Campeonato Uruguayo 2026 • Campeón Tabla Anual' : (prox?.nombre ? `${prox.nombre} • ${prox.estadio || ''}` : 'Club Atlético Peñarol • 2026');
    ctx.fillStyle = '#09090b'; ctx.fillRect(0, 0, 1080, 1350);
    ctx.fillStyle = '#ffd100'; ctx.fillRect(0, 0, 1080, 16);
    ctx.textAlign = 'center';
    ctx.font = '900 42px Inter, sans-serif'; ctx.fillText('★ CLUB ATLÉTICO PEÑAROL • 11 TITULAR ★', 540, 80);
    ctx.fillStyle = '#f4f4f5'; ctx.font = '700 21px Inter, sans-serif'; ctx.fillText(matchLbl, 540, 118);
    ctx.fillStyle = '#ffd100'; ctx.font = '800 20px Inter, sans-serif'; ctx.fillText(`Esquema Táctico: ${state.formation} • DT: Diego Aguirre`, 540, 150);

    const px0 = 80, py0 = 175, pw = 920, ph = 980, midY = py0 + ph / 2, midX = px0 + pw / 2;
    ctx.fillStyle = '#14532d'; ctx.fillRect(px0, py0, pw, ph);
    ctx.fillStyle = 'rgba(255,255,255,0.035)';
    for (let i = 0; i < 8; i += 2) ctx.fillRect(px0, py0 + i * (ph / 8), pw, ph / 8);
    ctx.strokeStyle = 'rgba(255,255,255,0.9)'; ctx.lineWidth = 4;
    ctx.strokeRect(px0, py0, pw, ph);
    ctx.beginPath(); ctx.moveTo(px0, midY); ctx.lineTo(px0 + pw, midY); ctx.stroke();
    ctx.beginPath(); ctx.arc(midX, midY, 110, 0, Math.PI * 2); ctx.stroke();
    ctx.strokeRect(midX - 250, py0, 500, 160); ctx.strokeRect(midX - 120, py0, 240, 60);
    ctx.strokeRect(midX - 250, py0 + ph - 160, 500, 160); ctx.strokeRect(midX - 120, py0 + ph - 60, 240, 60);

    const coords = FORMATIONS[state.formation] || FORMATIONS['4-2-3-1'];
    state.lineup.slice(0, 11).forEach((p, idx) => {
      const c = coords[idx] || { x: 50, y: 50, role: p.posicion };
      const px = px0 + (c.x / 100) * pw, py = py0 + (c.y / 100) * ph;
      ctx.beginPath(); ctx.arc(px, py, 34, 0, Math.PI * 2); ctx.fillStyle = '#ffd100'; ctx.fill();
      ctx.lineWidth = 4; ctx.strokeStyle = '#09090b'; ctx.stroke();
      ctx.fillStyle = '#09090b'; ctx.font = '900 26px Inter, sans-serif'; ctx.fillText(String(p.numero), px, py + 9);
      const nameTxt = `${p.nombre.split(' ').slice(-1)[0]} (${c.role || p.posicion})`;
      ctx.font = '800 19px Inter, sans-serif';
      const tw = ctx.measureText(nameTxt).width + 18;
      ctx.fillStyle = 'rgba(9,9,11,0.92)'; ctx.fillRect(px - tw / 2, py + 42, tw, 26);
      ctx.fillStyle = '#fff'; ctx.fillText(nameTxt, px, py + 61);
    });
    ctx.fillStyle = 'rgba(17,17,21,0.95)'; ctx.fillRect(80, 1175, 920, 80);
    ctx.fillStyle = '#ffd100'; ctx.font = '800 17px Inter, sans-serif'; ctx.textAlign = 'left'; ctx.fillText('BANCO DE RELEVOS:', 100, 1205);
    ctx.fillStyle = '#e4e4e7'; ctx.font = '600 16px Inter, sans-serif'; ctx.fillText(state.bench.slice(0, 7).map(b => `#${b.numero} ${b.nombre.split(' ').slice(-1)[0]}`).join('  •  '), 100, 1235);
    ctx.fillStyle = '#ffd100'; ctx.font = '800 20px Inter, sans-serif'; ctx.textAlign = 'center'; ctx.fillText('Creado en https://manya.servicioti.com.uy • Pasión Aurinegra ServicioTI', 540, 1315);

    const download = href => {
      const link = document.createElement('a');
      link.download = `mi-11-penarol-${state.formation}.png`;
      link.href = href; document.body.appendChild(link); link.click(); document.body.removeChild(link);
      showTacticalToast('📥 ¡11 titular descargado en PNG 1080×1350!');
      showToast('📥 PNG 1080×1350 descargado', 'success');
    };
    if (canvas.toBlob) canvas.toBlob(b => { if (b) { const u = URL.createObjectURL(b); download(u); setTimeout(() => URL.revokeObjectURL(u), 2000); } }, 'image/png');
    else download(canvas.toDataURL('image/png'));
  }

  async function handleShareLineup() {
    const coords = FORMATIONS[state.formation] || FORMATIONS['4-2-3-1'];
    const list = state.lineup.slice(0, 11).map((p, i) => `${i + 1}. #${p.numero} ${p.nombre} (${coords[i]?.role || p.posicion})`).join('\n');
    const text = `⚽ Mi 11 Titular de Peñarol (${state.formation})\nDT: Diego Aguirre\n\n${list}\n\nArmá tu 11 en https://manya.servicioti.com.uy/#pizarra-tactica`;
    if (navigator.share) {
      try { await navigator.share({ title: 'Mi 11 Titular de Peñarol', text, url: 'https://manya.servicioti.com.uy/#pizarra-tactica' }); showToast('📤 ¡11 compartido!', 'success'); return; } catch (_) {}
    }
    try { await navigator.clipboard.writeText(text); showTacticalToast('📋 ¡11 copiado al portapapeles!'); showToast('📋 ¡11 copiado!', 'success'); } catch (_) {}
  }

  function initTacticalBoard() {
    applyIdealLineup2026(true);
    const pitch = $('tactical-pitch'), benchBox = $('tactical-bench');
    // Event delegation on pitch & bench (1 listener instead of 25+ recreated on every click!)
    if (pitch) {
      pitch.addEventListener('click', e => { const el = e.target.closest('.pitch-player'); if (el) handlePitchSlotActivate(parseInt(el.getAttribute('data-slot'), 10)); });
      pitch.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { const el = e.target.closest('.pitch-player'); if (el) { e.preventDefault(); handlePitchSlotActivate(parseInt(el.getAttribute('data-slot'), 10)); } } });
    }
    if (benchBox) {
      benchBox.addEventListener('click', e => {
        if (e.target.id === 'bench-reset-filter-btn') { state.benchLineFilter = 'all'; renderTacticalBoard(); return; }
        const btn = e.target.closest('button.bench-btn');
        if (!btn) return;
        const bIdx = parseInt(btn.getAttribute('data-bidx'), 10);
        if (state.selectedSlotIndex !== null) {
          const bp = state.bench[bIdx], sp = state.lineup[state.selectedSlotIndex];
          state.lineup[state.selectedSlotIndex] = bp; state.bench[bIdx] = sp;
          state.selectedSlotIndex = state.selectedBenchIndex = null; state.activeLineupPreset = 'custom';
          updatePresetButtonsUI(); renderTacticalBoard();
          showTacticalToast(`🔄 Entra #${bp.numero} ${bp.nombre}, sale #${sp.numero} ${sp.nombre}`);
        } else {
          state.selectedBenchIndex = state.selectedBenchIndex === bIdx ? null : bIdx;
          state.selectedSlotIndex = null;
          renderTacticalBoard();
        }
      });
    }
    document.querySelectorAll('[data-formation]').forEach(btn => {
      btn.onclick = () => {
        document.querySelectorAll('[data-formation]').forEach(b => { b.classList.remove('active'); b.setAttribute('aria-pressed', 'false'); });
        btn.classList.add('active'); btn.setAttribute('aria-pressed', 'true');
        state.formation = btn.getAttribute('data-formation') || '4-2-3-1';
        state.selectedSlotIndex = state.selectedBenchIndex = null;
        renderTacticalBoard();
        showToast(`⚽ Esquema cambiado a ${state.formation}`, 'info');
      };
    });
    const filterBar = $('bench-line-filters');
    if (filterBar) filterBar.onclick = e => { const b = e.target.closest('.bench-filter-chip'); if (b) { state.benchLineFilter = b.getAttribute('data-line') || 'all'; renderTacticalBoard(); } };
    if ($('preset-ultimo-11-btn')) $('preset-ultimo-11-btn').onclick = applyUltimoOnceAguirre;
    if ($('preset-ideal-11-btn')) $('preset-ideal-11-btn').onclick = () => applyIdealLineup2026(false);
    if ($('reset-lineup-btn')) $('reset-lineup-btn').onclick = () => { state.benchLineFilter = 'all'; applyIdealLineup2026(true); showTacticalToast('↺ 11 inicial restablecido.'); showToast('↺ Alineación restablecida', 'info'); };
    if ($('export-lineup-btn')) $('export-lineup-btn').onclick = exportLineupPNG;
    if ($('share-lineup-btn')) $('share-lineup-btn').onclick = handleShareLineup;
  }

  // ==================== RIVAL SCOUT, H2H & LIGHTBOX ====================
  function renderRivalIntelligence(rival) {
    if (!rival) return;
    const sc = rival.scouting_tactico || {}, inst = rival.datos_institucionales_auf || {};
    const fase = state.live?.fase_partido || rival.fase_contexto || 'PREVIA';
    const pref = fase === 'POST_PARTIDO' ? 'Radiografía Táctica del Último Rival' : 'Radiografía Táctica del Próximo Rival';
    setText('scout-rival-title', `🧭 ${pref}: ${rival.rival_nombre || 'Rival'}${sc.entrenador ? ' (DT ' + sc.entrenador + ')' : ''}`);
    setText('scout-dt', sc.entrenador); setText('scout-esquema', sc.esquema_base);
    setText('scout-estadio', inst.estadio_propio); setText('scout-fundacion', inst.fundacion); setText('scout-propuesta', sc.propuesta_juego);
    const wl = $('scout-web-link');
    if (wl && inst.web_oficial) { const u = safeUrl(inst.web_oficial, 'https://auf.org.uy/'); wl.href = u; wl.textContent = u.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '') + ' ↗'; }
    if ($('scout-fortalezas') && sc.puntos_fuertes?.length) $('scout-fortalezas').innerHTML = sc.puntos_fuertes.map(p => `<span class="scout-pill strong">✓ ${escapeHtml(p)}</span>`).join('');
    if ($('scout-debilidades') && sc.vulnerabilidades_a_explotar?.length) $('scout-debilidades').innerHTML = sc.vulnerabilidades_a_explotar.map(v => `<span class="scout-pill weak">⚠️ ${escapeHtml(v)}</span>`).join('');
    if ($('scout-figuras') && sc.figuras_a_seguir?.length) $('scout-figuras').innerHTML = sc.figuras_a_seguir.map(f => `<div style="margin-bottom:4px;">• <strong>${escapeHtml(f.nombre)} (${escapeHtml(f.rol)}):</strong> <span style="color:#a1a1aa;">${escapeHtml(f.analisis)}</span></div>`).join('');
    setText('duelos-1x1-title', `⚔️ Duelos Tácticos 1x1: Claves de Peñarol vs ${rival.rival_corto || rival.rival_nombre}`);
    const dc = $('duelos-tacticos-container');
    if (dc && rival.duelos_tacticos_1x1?.length) {
      dc.innerHTML = rival.duelos_tacticos_1x1.map(d => {
        const dp = d.penarol || {}, dr = d.rival || {};
        return `<div class="duel-item"><div class="duel-title-bar"><span class="duel-zone">${escapeHtml(d.zona_campo)}</span><span class="duel-headline">${escapeHtml(d.titulo)}</span></div><div class="duel-sides-wrap"><div class="duel-side is-penarol"><div class="duel-player-header"><span class="duel-num">${escapeHtml(dp.dorsal || '★')}</span><div><strong class="duel-player-name">${escapeHtml(dp.jugador)}</strong><div class="duel-player-role">${escapeHtml(dp.rol)}</div></div></div><p class="duel-player-desc">${escapeHtml(dp.atributos_clave)}</p></div><div class="duel-vs-divider">VS</div><div class="duel-side is-rival"><div class="duel-player-header"><span class="duel-num rival">${escapeHtml(dr.dorsal || 'R')}</span><div><strong class="duel-player-name">${escapeHtml(dr.jugador)}</strong><div class="duel-player-role">${escapeHtml(dr.rol)}</div></div></div><p class="duel-player-desc">${escapeHtml(dr.atributos_clave)}</p></div></div><div class="duel-verdict"><strong>Clave del Duelo:</strong> ${escapeHtml(d.clave_del_duelo)}</div></div>`;
      }).join('');
    }
  }

  function renderHeadToHead(h2h) {
    if (!h2h?.resumen) return;
    const r = h2h.resumen, dif = r.goles_penarol - r.goles_rival;
    const difStr = r.diferencia_goles || (dif > 0 ? `+${dif}` : String(dif));
    setText('h2h-title', `📜 Historial Oficial Verificado: Peñarol vs ${h2h.rival_oficial || h2h.rival}`);
    setText('h2h-pj', r.partidos_jugados); setText('h2h-pg', r.ganados_penarol); setText('h2h-pe', r.empatados); setText('h2h-pp', r.perdidos_penarol);
    setText('h2h-gf', `${r.goles_penarol} - ${r.goles_rival}`); setText('h2h-gf-lbl', `Goles (Dif: ${difStr})`);
    setText('h2h-eff', r.efectividad_pct); setText('h2h-pill', `★ ${r.ventaja_victorias}`);
    if ($('h2h-summary-text')) $('h2h-summary-text').innerHTML = `<strong>Supremacía histórica (1891 BD):</strong> Peñarol suma <strong>${escapeHtml(r.ganados_penarol)} triunfos</strong>, ${escapeHtml(r.empatados)} empates y ${escapeHtml(r.perdidos_penarol)} derrotas frente a ${escapeHtml(h2h.rival || h2h.rival_oficial)} (${escapeHtml(difStr)} DG).`;
  }

  function renderLightboxItem() {
    const item = lightboxState.items[lightboxState.index];
    if (!item) return;
    const is1891 = item.cuenta === '1891.uy' || Boolean(item.url_post?.includes('1891.uy'));
    const isTattoo = item._kind === 'tattoo';
    const img = $('lightbox-img');
    if (img) {
      img.dataset.fallbackApplied = '';
      img.setAttribute('data-fallback-src', safeImgSrc(item.imagen_jpg || item.imagen_webp));
      img.src = safeImgSrc(item.imagen_webp || item.imagen_jpg);
      img.alt = item.titulo || 'Club Atlético Peñarol';
    }
    setText('lightbox-badge', isTattoo ? `💉 ${(item.estilo || 'PIEL CARBONERA').toUpperCase()}` : (is1891 ? '📜 FICHA OFICIAL 1891 BD' : `📸 ${(item.categoria || 'PEÑAROL').toUpperCase()}`));
    setText('lightbox-meta', isTattoo ? `${item.zona_cuerpo || 'Tatuaje'} • ${item.barrio || 'Montevideo'}` : (is1891 ? `1891 BD • ${item.estadio || ''} • ${item.fecha || '2026'}` : `${item.cuenta || '@oficialcap'} • ${item.fecha || '2026'}`));
    setText('lightbox-title', item.titulo || 'Galería Oficial del Club Atlético Peñarol');
    setText('lightbox-desc', item.descripcion || item.caption || '');
    const many = lightboxState.items.length > 1;
    const ctr = $('lightbox-counter');
    if (ctr) { ctr.textContent = many ? `${lightboxState.index + 1} / ${lightboxState.items.length}` : ''; ctr.style.display = many ? 'inline-block' : 'none'; }
    if ($('lightbox-credit')) $('lightbox-credit').innerHTML = `Crédito: <strong>${escapeHtml(item.credito || item.fuente || item.tatuador || item.cuenta || '@oficialcap')}</strong>`;
    const lnk = $('lightbox-external-link');
    if (lnk) { lnk.href = safeUrl(item.url_post || item.url_instagram || 'https://www.instagram.com/oficialcap/', 'https://www.instagram.com/oficialcap/'); lnk.textContent = is1891 ? 'Ver en 1891.uy ↗' : (isTattoo ? 'Ver artista en IG ↗' : 'Ver fuente original ↗'); }
    if ($('lightbox-prev')) $('lightbox-prev').hidden = !many;
    if ($('lightbox-next')) $('lightbox-next').hidden = !many;
    if (many) {
      [(lightboxState.index + 1) % lightboxState.items.length, (lightboxState.index - 1 + lightboxState.items.length) % lightboxState.items.length].forEach(i => {
        const nb = lightboxState.items[i]; if (nb && (nb.imagen_webp || nb.imagen_jpg)) { const pre = new Image(); pre.src = safeImgSrc(nb.imagen_webp || nb.imagen_jpg); }
      });
    }
  }

  function stepLightbox(delta) {
    if (!lightboxState.isOpen || lightboxState.items.length <= 1) return;
    const len = lightboxState.items.length;
    lightboxState.index = (lightboxState.index + delta + len) % len;
    renderLightboxItem();
  }

  function closeLightbox() {
    const modal = $('manya-lightbox');
    if (!modal || !lightboxState.isOpen) return;
    lightboxState.isOpen = false;
    modal.style.display = 'none'; modal.setAttribute('aria-hidden', 'true'); document.body.style.overflow = '';
    try { lightboxState.triggerEl?.focus?.(); } catch (_) {}
    lightboxState.triggerEl = null;
  }

  function openLightbox(itemsOrItem, startIndex = 0) {
    const modal = $('manya-lightbox');
    const list = (Array.isArray(itemsOrItem) ? itemsOrItem : [itemsOrItem]).filter(Boolean);
    if (!modal || !list.length) return;
    lightboxState.items = list;
    lightboxState.index = Math.max(0, Math.min(startIndex, list.length - 1));
    lightboxState.triggerEl = document.activeElement;
    lightboxState.isOpen = true;
    renderLightboxItem();
    modal.style.display = 'flex'; modal.setAttribute('aria-hidden', 'false'); document.body.style.overflow = 'hidden';
    $('lightbox-close')?.focus();
  }

  function setupLightbox() {
    const modal = $('manya-lightbox');
    if (!modal) return;
    $('lightbox-overlay')?.addEventListener('click', closeLightbox);
    $('lightbox-close')?.addEventListener('click', closeLightbox);
    $('lightbox-prev')?.addEventListener('click', () => stepLightbox(-1));
    $('lightbox-next')?.addEventListener('click', () => stepLightbox(1));
    $('lightbox-img')?.addEventListener('error', e => {
      const img = e.target, fb = img.getAttribute('data-fallback-src');
      if (fb && !img.dataset.fallbackApplied) { img.dataset.fallbackApplied = '1'; img.src = safeImgSrc(fb); }
    });
    const stage = $('lightbox-stage');
    if (stage) {
      let sx = 0;
      stage.addEventListener('touchstart', e => { if (e.touches?.length === 1) sx = e.touches[0].clientX; }, { passive: true });
      stage.addEventListener('touchend', e => {
        if (!sx || !e.changedTouches?.length) return;
        const dx = e.changedTouches[0].clientX - sx; sx = 0;
        if (Math.abs(dx) > 45) stepLightbox(dx < 0 ? 1 : -1);
      }, { passive: true });
    }
    document.addEventListener('keydown', e => {
      if (!lightboxState.isOpen) return;
      if (e.key === 'Escape') { e.preventDefault(); closeLightbox(); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); stepLightbox(-1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); stepLightbox(1); }
      else if (e.key === 'Tab') {
        const els = Array.from(modal.querySelectorAll('button:not([hidden]):not([disabled]), a[href]')).filter(el => el.offsetParent !== null);
        if (!els.length) return;
        if (e.shiftKey && document.activeElement === els[0]) { e.preventDefault(); els[els.length - 1].focus(); }
        else if (!e.shiftKey && document.activeElement === els[els.length - 1]) { e.preventDefault(); els[0].focus(); }
      }
    });
  }

  // ==================== PORTADA, EDITORIAL, PRENSA PRE-INDEXADA, GALERÍAS & TATUAJES ====================
  function renderHeroInstagramPost(item, digest) {
    if (!$('portada-visual')) return;
    const pv = digest?.portada_visual || {}, eff = Object.assign({}, item || {}, pv);
    const cuenta = eff.cuenta || '@oficialcap';
    const imgSrc = safeImgSrc(eff.imagen_webp || eff.imagen_jpg || 'assets/gallery/1891_cerro_largo_32174_02.webp');
    const headline = pv.titular_portada || digest?.titular_dia || eff.titulo || 'Actualidad del Club Atlético Peñarol';
    const bajada = pv.bajada_portada || digest?.bajada_seo || eff.descripcion || '';
    const postUrl = safeUrl(eff.url_post || 'https://www.instagram.com/oficialcap/', 'https://www.instagram.com/oficialcap/');

    setText('hero-post-account', cuenta);
    setText('hero-post-time', digest?.actualizado ? `Actualizado ${digest.actualizado}` : 'Actualizado Hoy');
    setText('hero-post-location', eff.ubicacion || '📍 Estadio Campeón del Siglo • Montevideo');
    setText('hero-post-headline', headline); setText('hero-post-text', bajada);
    setText('hero-post-badge', `📸 ${(eff.categoria || 'PORTADA OFICIAL').toUpperCase()}`);
    setText('hero-post-category-tag', `⭐ ${cuenta.toUpperCase()}`);
    const img = $('hero-post-img');
    if (img) { img.src = imgSrc; img.alt = headline; if (eff.imagen_jpg) img.setAttribute('data-fallback-src', safeImgSrc(eff.imagen_jpg)); }
    if ($('hero-post-external-link')) $('hero-post-external-link').href = postUrl;

    const openHero = () => openLightbox({ titulo: headline, descripcion: bajada, cuenta, credito: eff.fuente || cuenta, categoria: eff.categoria || 'portada', url_post: postUrl, imagen_webp: imgSrc, imagen_jpg: safeImgSrc(eff.imagen_jpg || imgSrc) });
    const mw = $('hero-post-media');
    if (mw) { mw.setAttribute('role', 'button'); mw.setAttribute('tabindex', '0'); mw.onclick = openHero; mw.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openHero(); } }; }
    if ($('hero-post-expand-btn')) $('hero-post-expand-btn').onclick = e => { e.stopPropagation(); openHero(); };
    if ($('hero-post-zoom-btn')) $('hero-post-zoom-btn').onclick = openHero;

    const likeBtn = $('hero-post-like-btn'), likeKey = 'manya_hero_liked_' + (digest?.partido_id || 'main');
    let liked = false; try { liked = localStorage.getItem(likeKey) === 'true'; } catch (_) {}
    let count = 42850 + (liked ? 1 : 0);
    const paintLike = () => { setText('hero-post-likes-count', count.toLocaleString('es-UY')); setText('hero-post-like-icon', liked ? '❤️' : '🤍'); likeBtn?.setAttribute('aria-pressed', String(liked)); };
    paintLike();
    if (likeBtn) likeBtn.onclick = () => { liked = !liked; count += liked ? 1 : -1; try { localStorage.setItem(likeKey, String(liked)); } catch (_) {} paintLike(); if (liked) showToast('💛🖤 ¡Gracias por tu aliento aurinegro!', 'gold'); };
    if ($('hero-post-share-btn')) $('hero-post-share-btn').onclick = async () => {
      if (navigator.share) { try { await navigator.share({ title: headline, text: bajada, url: location.href }); return; } catch (_) {} }
      try { await navigator.clipboard.writeText(location.href); showToast('🔗 Enlace copiado', 'success'); } catch (_) {}
    };
  }

  function getShortPressSourceLabel(fuente) {
    const raw = String(fuente || 'Prensa').trim(), low = normalizeText(raw);
    if (low.startsWith('ovacion')) return 'Ovación';
    if (low.startsWith('referi')) return 'Referí';
    if (low.startsWith('futboluy')) return 'FútbolUy';
    if (low.startsWith('tenfield')) return 'Tenfield';
    if (low.startsWith('espn')) return 'ESPN';
    return raw.replace(/\s*\([^)]*\)\s*/g, '').trim() || raw;
  }

  function renderPressSourceChips() {
    const box = $('prensa-source-chips');
    if (!box) return;
    const counts = new Map();
    state.pressArticles.forEach(n => counts.set(n._srcLabel, (counts.get(n._srcLabel) || 0) + 1));
    const entries = [['all', 'Todas', state.pressArticles.length], ...Array.from(counts, ([k, v]) => [k, k, v])];
    box.innerHTML = entries.map(([k, lbl, c]) => `<button type="button" role="tab" aria-selected="${state.pressSourceFilter === k}" class="prensa-chip ${state.pressSourceFilter === k ? 'active' : ''}" data-source="${escapeHtml(k)}">${escapeHtml(lbl)} (${c})</button>`).join('');
    box.onclick = e => {
      const b = e.target.closest('.prensa-chip');
      if (b) { state.pressSourceFilter = b.getAttribute('data-source') || 'all'; renderPressSourceChips(); renderPressNewsList(); }
    };
  }

  function renderPressNewsList() {
    const newsBox = $('live-news-list'), moreWrap = $('prensa-load-more-wrap');
    if (!newsBox) return;
    const q = normalizeText(state.pressSearchQuery), src = state.pressSourceFilter || 'all';
    // Fast pre-indexed search (zero NFD normalization per keystroke)
    const filtered = state.pressArticles.filter(n => (src === 'all' || n._srcLabel === src) && (!q || n._haystack.includes(q)));
    const isFiltered = src !== 'all' || Boolean(q);
    setText('prensa-count-badge', isFiltered ? `${filtered.length} de ${state.pressArticles.length}` : `${state.pressArticles.length} notas`);

    if (!filtered.length) {
      newsBox.innerHTML = `<div class="prensa-empty-state"><span>Sin titulares para <strong>“${escapeHtml(state.pressSearchQuery || src)}”</strong>.</span><button type="button" class="btn-outline-gold" id="prensa-clear-filters-btn" style="padding:5px 12px;font-size:11.5px;">↺ Mostrar todas</button></div>`;
      if (moreWrap) moreWrap.innerHTML = '';
      if ($('prensa-clear-filters-btn')) $('prensa-clear-filters-btn').onclick = () => { state.pressSourceFilter = 'all'; state.pressSearchQuery = ''; if ($('prensa-search-input')) $('prensa-search-input').value = ''; if ($('prensa-search-clear')) $('prensa-search-clear').hidden = true; renderPressSourceChips(); renderPressNewsList(); };
      return;
    }

    const visible = filtered.slice(0, (isFiltered || state.pressExpanded) ? filtered.length : 6);
    newsBox.innerHTML = visible.map(n => {
      const u = safeUrl(n.url || 'https://www.servicioti.com.uy/', 'https://www.servicioti.com.uy/');
      const r = String(n.resumen || '');
      return `<article class="clave-item" style="border-left-color:#71717a;"><div style="font-size:11px;color:var(--manya-gold);font-weight:800;margin-bottom:3px;">${escapeHtml(n.fuente)} • ${escapeHtml(n.fecha || n.fecha_raw || 'Reciente')}</div><div style="font-size:13px;font-weight:700;color:#fff;margin-bottom:4px;"><a href="${escapeHtml(u)}" target="_blank" rel="noopener noreferrer" style="color:#fff;text-decoration:none;">${escapeHtml(n.titulo)}</a></div><p style="font-size:12px;color:#a1a1aa;line-height:1.4;margin-bottom:6px;">${escapeHtml(r.length > 125 ? r.slice(0, 125) + '...' : r)}</p><a href="${escapeHtml(u)}" target="_blank" rel="noopener noreferrer" style="font-size:11px;color:var(--manya-gold);font-weight:800;text-decoration:none;">Leer en ${escapeHtml(n.fuente)} ↗</a></article>`;
    }).join('');

    if (moreWrap) {
      const rem = filtered.length - visible.length;
      if (!isFiltered && rem > 0) {
        moreWrap.innerHTML = `<button type="button" class="btn-outline-gold" id="prensa-toggle-more-btn" style="padding:5px 12px;font-size:11.5px;width:100%;justify-content:center;">📰 Ver ${rem} noticias más</button>`;
        $('prensa-toggle-more-btn').onclick = () => { state.pressExpanded = true; renderPressNewsList(); };
      } else if (!isFiltered && state.pressExpanded && filtered.length > 6) {
        moreWrap.innerHTML = `<button type="button" class="btn-outline-gold" id="prensa-toggle-more-btn" style="padding:5px 12px;font-size:11.5px;width:100%;justify-content:center;">▲ Mostrar vista compacta</button>`;
        $('prensa-toggle-more-btn').onclick = () => { state.pressExpanded = false; renderPressNewsList(); };
      } else moreWrap.innerHTML = '';
    }
  }

  function hydrateEditorialSection(digest) {
    if (!digest) return;
    const art = digest.articulo_principal || {};
    setText('editorial-headline', art.titulo || digest.titular_dia);
    (art.parrafos || []).slice(0, 3).forEach((p, i) => setText(`editorial-p${i + 1}`, p));
    const pq = document.querySelector('.editorial-pullquote');
    if (pq && art.cita_destacada) pq.innerHTML = `“${escapeHtml(art.cita_destacada)}”${art.autor_cita ? `<span style="display:block;font-size:12px;margin-top:6px;color:var(--manya-gold);">— ${escapeHtml(art.autor_cita)}</span>` : ''}`;
    if ($('claves-editorial-container') && digest.claves_60_segundos?.length) {
      $('claves-editorial-container').innerHTML = digest.claves_60_segundos.map(c => `<div class="clave-item"><div class="clave-item-title">${escapeHtml(c.icono || '⚽')} ${escapeHtml(c.titulo)}</div><p class="clave-item-desc">${escapeHtml(c.detalle)}</p></div>`).join('');
    }
    if ($('prensa-nacional-grid') && digest.prismas_analisis) {
      const meta = { epica_tribuna: ['🏟️', '#ffd100'], pizarron_tactico: ['♟️', '#38bdf8'], trastienda_vestuario: ['🔥', '#f87171'], aritmetica_campeonato: ['📐', '#34d399'] };
      $('prensa-nacional-grid').innerHTML = Object.entries(digest.prismas_analisis).map(([k, it]) => {
        const [ic, col] = meta[k] || ['⚡', '#ffd100'];
        return `<div class="clave-item" style="border-left:3px solid ${col};background:#141419;padding:12px;border-radius:8px;"><div style="font-size:11.5px;color:${col};font-weight:800;margin-bottom:4px;">${ic} ${escapeHtml((it.eje || 'PRISMA').toUpperCase())} • ${escapeHtml(it.subtitulo || '')}</div><p style="font-size:12.5px;color:#e4e4e7;line-height:1.45;margin:0;">“${escapeHtml(it.texto)}”</p></div>`;
      }).join('');
    }
    if (digest.noticias_fuentes?.length) {
      const prensaBox = $('prensa-vivo');
      if (prensaBox) prensaBox.setAttribute('aria-busy', 'false');
      state.pressArticles = digest.noticias_fuentes.map(n => Object.assign({}, n, {
        _srcLabel: getShortPressSourceLabel(n.fuente),
        _haystack: normalizeText(`${n.titulo || ''} ${n.resumen || ''} ${n.fuente || ''} ${n.fecha || ''}`)
      }));
      const inp = $('prensa-search-input'), clr = $('prensa-search-clear');
      if (inp) inp.oninput = () => { state.pressSearchQuery = inp.value || ''; if (clr) clr.hidden = !state.pressSearchQuery; renderPressNewsList(); };
      if (clr && inp) clr.onclick = () => { inp.value = ''; state.pressSearchQuery = ''; clr.hidden = true; renderPressNewsList(); inp.focus(); };
      renderPressSourceChips();
      renderPressNewsList();
    }
  }

  function renderGallery(items, filter = 'all') {
    const grid = $('gallery-main-grid'), wrap = $('gallery-load-more-wrap');
    if (!grid) return;
    const sports = (items || []).filter(it => !(it.id || '').startsWith('tattoo_') && (it.categoria || '').toLowerCase() !== 'tatuajes');
    const filtered = filter === 'all' ? sports : sports.filter(it => (it.categoria || '').toLowerCase().includes(filter.toLowerCase()));
    if (!filtered.length) { grid.innerHTML = '<div style="grid-column:1/-1;text-align:center;padding:32px;color:var(--text-secondary);">No hay fotografías en esta categoría.</div>'; if (wrap) wrap.innerHTML = ''; return; }
    const vis = filtered.slice(0, state.galleryLimit);
    grid.innerHTML = vis.map((it, idx) => {
      const is1891 = it.cuenta === '1891.uy' || Boolean(it.url_post?.includes('1891.uy'));
      const url = safeUrl(it.url_post || (is1891 ? 'https://1891.uy/partidos' : 'https://www.instagram.com/oficialcap/'), 'https://www.instagram.com/oficialcap/');
      return `<article class="ig-card" data-idx="${idx}"><div class="ig-card-link" role="button" tabindex="0" aria-label="Ampliar: ${escapeHtml(it.titulo)}" style="cursor:pointer;"><div class="ig-img-wrap"><img class="manya-lazy-img" src="${escapeHtml(safeImgSrc(it.imagen_webp || it.imagen_jpg))}" data-fallback-src="${escapeHtml(safeImgSrc(it.imagen_jpg || it.imagen_webp))}" alt="${escapeHtml(it.titulo)}" width="1280" height="720" loading="lazy" decoding="async" /><span class="ig-badge-tag">${escapeHtml(is1891 ? '📜 ARCHIVO 1891 BD' : `📸 ${(it.categoria || 'Peñarol').replace('-', ' ').toUpperCase()}`)}</span></div></div><div class="ig-body"><div class="ig-meta"><span>${escapeHtml(it.cuenta || '@oficialcap')}</span><span>📅 ${escapeHtml(it.fecha || '2026')}</span></div><h3 class="ig-title"><a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(it.titulo)}</a></h3><p class="ig-caption">${escapeHtml(it.descripcion || it.caption || '')}</p><div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px;gap:8px;"><button type="button" class="btn-outline-gold open-lightbox-btn" style="padding:4px 10px;font-size:11.5px;">🔍 Ampliar</button><a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" class="ig-external-btn" style="margin-top:0;">${is1891 ? '1891.uy ↗' : 'Fuente ↗'}</a></div></div></article>`;
    }).join('');
    enhanceLazyImages(grid);
    const lbItems = filtered.map(it => Object.assign({}, it, { credito: it.fuente || it.cuenta || '@oficialcap' }));
    grid.onclick = e => {
      const trig = e.target.closest('.ig-card-link, .open-lightbox-btn');
      if (trig) { const card = trig.closest('.ig-card'); openLightbox(lbItems, parseInt(card.getAttribute('data-idx'), 10)); }
    };
    if (wrap) {
      const rem = filtered.length - vis.length;
      wrap.innerHTML = rem > 0 ? `<button type="button" id="btn-gallery-load-more" class="btn-outline-gold" style="padding:10px 22px;font-size:13px;">📸 Ver más fotografías (+${rem})</button>` : '';
      if ($('btn-gallery-load-more')) $('btn-gallery-load-more').onclick = () => { state.galleryLimit += 8; renderGallery(items, filter); };
    }
  }

  function renderInfluencersSection(influencers) {
    const grid = $('influencers-grid');
    if (!grid || !influencers?.length) return;
    grid.innerHTML = influencers.map((inf, idx) => {
      const u = safeUrl(inf.url_instagram || 'https://www.instagram.com/oficialcap/', 'https://www.instagram.com/oficialcap/');
      return `<article class="ig-card influencer-card" data-inf-idx="${idx}"><div class="inf-hdr"><div class="inf-user"><div class="ig-avatar-ring" style="width:40px;height:40px;flex-shrink:0;"><img src="${escapeHtml(safeImgSrc(inf.avatar))}" alt="${escapeHtml(inf.handle)}" width="40" height="40" style="border-radius:50%;object-fit:cover;" /></div><div style="min-width:0;"><strong style="font-size:13.5px;color:#fff;display:block;">${escapeHtml(inf.nombre)} <span style="color:var(--manya-gold);">✓</span></strong><div style="font-size:12px;color:var(--manya-gold);font-weight:700;">${escapeHtml(inf.handle)}</div></div></div><a href="${escapeHtml(u)}" target="_blank" rel="noopener noreferrer" class="btn-outline-gold" style="padding:4px 10px;font-size:11px;border-radius:999px;">Seguir ↗</a></div><div class="ig-img-wrap" role="button" tabindex="0" style="cursor:pointer;"><img class="manya-lazy-img" src="${escapeHtml(safeImgSrc(inf.imagen_webp || inf.imagen_jpg))}" data-fallback-src="${escapeHtml(safeImgSrc(inf.imagen_jpg || inf.imagen_webp))}" alt="${escapeHtml(inf.titulo)}" width="1280" height="720" loading="lazy" decoding="async" /><span class="ig-badge-tag">${escapeHtml(inf.badge)}</span></div><div class="ig-body"><div class="ig-meta"><span>⚽ ${escapeHtml(inf.partido)}</span><span style="color:#f87171;font-weight:800;">❤️ ${escapeHtml(inf.likes_formato)}</span></div><h3 class="ig-title">${escapeHtml(inf.titulo)}</h3><p class="ig-caption">${escapeHtml(inf.descripcion)}</p><div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px;"><button type="button" class="btn-outline-gold inf-zoom-btn" style="padding:5px 10px;font-size:11.5px;">🔍 Ampliar</button><a href="${escapeHtml(u)}" target="_blank" rel="noopener noreferrer" class="ig-external-btn" style="margin-top:0;background:#ffd100;color:#09090b;font-weight:900;padding:5px 12px;border-radius:6px;">Instagram ↗</a></div></div></article>`;
    }).join('');
    enhanceLazyImages(grid);
    const lbItems = influencers.map(it => ({ titulo: `${it.titulo} — ${it.handle}`, descripcion: it.descripcion, cuenta: it.handle, credito: `${it.nombre} (${it.handle})`, categoria: it.categoria || 'comunidad', fecha: it.partido || '2026', url_post: it.url_instagram, imagen_webp: it.imagen_webp, imagen_jpg: it.imagen_jpg }));
    grid.onclick = e => { const trig = e.target.closest('.ig-img-wrap, .inf-zoom-btn'); if (trig) openLightbox(lbItems, parseInt(trig.closest('.influencer-card').getAttribute('data-inf-idx'), 10)); };
  }

  function renderTattooGallery(tattoos, filter = 'all') {
    const grid = $('tattoo-cards-grid'), artists = $('tattoo-artists-list');
    if (!grid || !tattoos?.length) return;
    state.tattoos = tattoos; state.tattooFilter = filter;
    if (artists && !artists.children.length) {
      const seen = new Set();
      artists.innerHTML = tattoos.filter(t => t.tatuador && !seen.has(t.tatuador) && seen.add(t.tatuador)).slice(0, 6).map(a => `<a href="${escapeHtml(safeUrl(a.url_instagram || 'https://www.instagram.com/', 'https://www.instagram.com/'))}" target="_blank" rel="noopener noreferrer" class="tattoo-artist-chip"><span style="color:var(--manya-gold);font-weight:900;">💉</span><span><strong>${escapeHtml(a.tatuador)}</strong> (${escapeHtml(a.estudio || 'Montevideo')})</span></a>`).join('');
    }
    const filtered = filter === 'all' ? tattoos : tattoos.filter(t => t.categoria === filter);
    grid.innerHTML = filtered.map((t, idx) => {
      const u = safeUrl(t.url_instagram || 'https://www.instagram.com/', 'https://www.instagram.com/');
      return `<article class="tattoo-card" data-tidx="${idx}"><div class="ig-img-wrap tattoo-media-trigger" role="button" tabindex="0" style="aspect-ratio:1/1;cursor:pointer;"><img class="manya-lazy-img" src="${escapeHtml(safeImgSrc(t.imagen_webp || t.imagen_jpg))}" data-fallback-src="${escapeHtml(safeImgSrc(t.imagen_jpg || t.imagen_webp))}" alt="${escapeHtml(t.titulo)}" width="600" height="600" loading="lazy" decoding="async" /><span class="ig-badge-tag">${escapeHtml(t.estilo || 'Tatuaje')}</span></div><div class="ig-body"><div class="ig-meta"><span>📍 ${escapeHtml(t.zona_cuerpo || 'Piel Carbonera')} • ${escapeHtml(t.barrio || 'Montevideo')}</span></div><h3 class="ig-title">${escapeHtml(t.titulo)}</h3><p class="ig-caption">${escapeHtml(t.descripcion || '')}</p><div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px;"><span style="color:var(--manya-gold);font-weight:700;font-size:11.5px;">${escapeHtml(t.tatuador)}</span><div style="display:flex;gap:8px;"><button type="button" class="btn-outline-gold tattoo-zoom-btn" style="padding:3px 9px;font-size:11px;">🔍 Ampliar</button><a href="${escapeHtml(u)}" target="_blank" rel="noopener noreferrer" style="color:#ffd100;font-weight:700;font-size:11.5px;">IG ↗</a></div></div></div></article>`;
    }).join('');
    enhanceLazyImages(grid);
    const lbTattoos = filtered.map(t => Object.assign({}, t, { _kind: 'tattoo', url_post: t.url_instagram || 'https://www.instagram.com/explore/tags/pe%C3%B1arolenlapiel/', credito: `${t.tatuador || 'Artista'}${t.estudio ? ' • ' + t.estudio : ''}` }));
    grid.onclick = e => { const trig = e.target.closest('.tattoo-media-trigger, .tattoo-zoom-btn'); if (trig) openLightbox(lbTattoos, parseInt(trig.closest('.tattoo-card').getAttribute('data-tidx'), 10)); };
  }

  function renderEfemerides(efem) {
    if (!efem?.partidos_historicos) return;
    setText('efemerides-date-tag', efem.dia_mes);
    if ($('efemerides-matches-grid') && efem.partidos_historicos.length) {
      $('efemerides-matches-grid').innerHTML = efem.partidos_historicos.slice(0, 6).map(m => `<article class="efemeride-item"><div class="efemeride-top-line"><span class="efemeride-year">${escapeHtml(m.ano)}</span><span class="efemeride-torneo">${escapeHtml(m.torneo || 'Oficial')}</span></div><div class="efemeride-score">${escapeHtml(m.resultado)}</div><div class="efemeride-meta"><div>🏟️ ${escapeHtml(m.estadio || '')}</div>${m.goles_detalle ? `<div style="margin-top:4px;color:#d4d4d8;">⚽ ${escapeHtml(m.goles_detalle)}</div>` : ''}</div></article>`).join('');
    }
    if ($('efemerides-glorias-line') && efem.cumpleanos_glorias?.length) {
      const names = Array.from(new Set(efem.cumpleanos_glorias.map(g => g.nombre))).map(n => `<strong>${escapeHtml(n)}</strong>`).join(' • ');
      $('efemerides-glorias-line').innerHTML = `<span>🎂 <strong>Glorias del Club:</strong> En esta fecha celebran su natalicio: ${names}.</span>`;
    }
  }

  // ==================== TRIVIA INTERACTIVA ====================
  let triviaAudioEnabled = true;
  let triviaState = { category: 'all', currentIndex: 0, score: 0, correctCount: 0, streak: 0, maxStreak: 0, answered: false, questionsPool: [] };

  function playAudioTone(type) {
    if (!triviaAudioEnabled) return;
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      const ctx = new AC(), osc = ctx.createOscillator(), gain = ctx.createGain();
      osc.connect(gain); gain.connect(ctx.destination);
      osc.type = type === 'wrong' ? 'triangle' : 'sine';
      osc.frequency.setValueAtTime(type === 'wrong' ? 250 : 587.33, ctx.currentTime);
      osc.frequency.exponentialRampToValueAtTime(type === 'wrong' ? 165 : 880, ctx.currentTime + 0.14);
      gain.gain.setValueAtTime(0.08, ctx.currentTime); gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.24);
      osc.start(); osc.stop(ctx.currentTime + 0.24);
    } catch (_) {}
  }

  function renderTrivia() {
    const box = $('trivia-box');
    if (!box) return;
    if (!triviaState.questionsPool.length) triviaState.questionsPool = getTriviaQuestionsPool(triviaState.category);
    const pool = triviaState.questionsPool, total = pool.length, idx = triviaState.currentIndex;

    if (idx >= total) {
      const pct = computeTriviaPct(triviaState.correctCount, total);
      box.innerHTML = `<div class="trivia-container trivia-game-over"><div style="font-size:36px;margin-bottom:8px;">🏆</div><h4 style="font-size:19px;color:#fff;margin-bottom:6px;">¡Trivia Completada! ${escapeHtml(triviaState.score)} pts (${escapeHtml(pct)}% aciertos)</h4><p style="font-size:13px;color:#d4d4d8;margin-bottom:14px;">Correctas: ${escapeHtml(triviaState.correctCount)}/${total} • Mejor racha: 🔥 x${escapeHtml(triviaState.maxStreak)}</p><button type="button" class="btn-manya" id="trivia-restart-btn">🔄 Jugar de Nuevo</button></div>`;
      $('trivia-restart-btn').onclick = () => { triviaState = { category: triviaState.category, currentIndex: 0, score: 0, correctCount: 0, streak: 0, maxStreak: 0, answered: false, questionsPool: getTriviaQuestionsPool(triviaState.category) }; renderTrivia(); };
      return;
    }

    const item = pool[idx];
    triviaState.answered = false;
    const cats = [['all', 'Todas'], ['libertadores', '🏆 Libertadores'], ['clasicos', '⚡ Clásicos'], ['idolos', '⭐ Ídolos'], ['records', '📊 Récords'], ['cds', '🏟️ CDS']];
    box.innerHTML = `<div class="trivia-container"><div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;"><div class="trivia-cat-chips">${cats.map(([id, lbl]) => `<button type="button" class="trivia-chip ${triviaState.category === id ? 'active' : ''}" data-cat="${id}">${lbl}</button>`).join('')}</div><button type="button" id="trivia-sound-toggle" style="background:transparent;border:1px solid rgba(255,255,255,0.15);color:#d4d4d8;padding:4px 8px;border-radius:6px;cursor:pointer;">${triviaAudioEnabled ? '🔊' : '🔇'}</button></div><div class="trivia-stats-row"><span>Pregunta <strong>${idx + 1}</strong> de ${total} • <em style="color:var(--manya-gold);font-style:normal;">${escapeHtml(item.catName)}</em></span><span style="color:var(--manya-gold);font-weight:800;font-family:'JetBrains Mono',monospace;">${escapeHtml(triviaState.score)} pts</span></div><div class="trivia-progress-bar-wrap"><div class="trivia-progress-fill" style="width:${Math.round((idx / total) * 100)}%;"></div></div><h4 class="trivia-q-title">${escapeHtml(item.q)}</h4><div class="trivia-opts-grid" id="trivia-opts">${item.opts.map((o, i) => `<button type="button" class="trivia-opt-btn" data-idx="${i}"><span class="trivia-opt-letter">${'ABCD'[i]}</span><span>${escapeHtml(o)}</span></button>`).join('')}</div><div id="trivia-feedback" style="display:none;"></div></div>`;

    $('trivia-sound-toggle').onclick = () => { triviaAudioEnabled = !triviaAudioEnabled; $('trivia-sound-toggle').textContent = triviaAudioEnabled ? '🔊' : '🔇'; };
    box.querySelectorAll('.trivia-chip').forEach(b => {
      b.onclick = () => { const c = b.getAttribute('data-cat'); triviaState = { category: c, currentIndex: 0, score: 0, correctCount: 0, streak: 0, maxStreak: 0, answered: false, questionsPool: getTriviaQuestionsPool(c) }; renderTrivia(); };
    });
    const fb = $('trivia-feedback'), optBtns = box.querySelectorAll('.trivia-opt-btn');
    optBtns.forEach(btn => {
      btn.onclick = () => {
        if (triviaState.answered) return;
        triviaState.answered = true; optBtns.forEach(b => { b.disabled = true; });
        const ok = parseInt(btn.getAttribute('data-idx'), 10) === item.ans;
        playAudioTone(ok ? 'correct' : 'wrong');
        if (ok) {
          triviaState.correctCount++; triviaState.streak++; triviaState.maxStreak = Math.max(triviaState.maxStreak, triviaState.streak);
          const g = 100 + (triviaState.streak - 1) * 25; triviaState.score += g;
          btn.classList.add('is-correct'); fb.className = 'trivia-feedback-card correct';
          fb.innerHTML = `<div style="font-weight:800;color:#22c55e;">✅ ¡Correcto! (+${g} pts)</div><div class="trivia-feedback-exp">${escapeHtml(item.exp)}</div><button type="button" class="btn-manya" style="margin-top:10px;padding:7px 14px;font-size:13px;" id="trivia-next-btn">Siguiente →</button>`;
        } else {
          triviaState.streak = 0; btn.classList.add('is-wrong');
          box.querySelector(`.trivia-opt-btn[data-idx="${item.ans}"]`)?.classList.add('is-correct');
          fb.className = 'trivia-feedback-card wrong';
          fb.innerHTML = `<div style="font-weight:800;color:#ef4444;">❌ Respuesta Histórica Certificada</div><div class="trivia-feedback-exp">${escapeHtml(item.exp)}</div><button type="button" class="btn-manya" style="margin-top:10px;padding:7px 14px;font-size:13px;" id="trivia-next-btn">Siguiente →</button>`;
        }
        fb.style.display = 'block';
        $('trivia-next-btn').onclick = () => { triviaState.currentIndex++; renderTrivia(); };
      };
    });
  }

  // ==================== SCROLL-SPY (rAF THROTTLED), PWA CTA & BOOT ====================
  function initNavigationAndPwa() {
    const navLinks = Array.from(document.querySelectorAll('.manya-nav a[href^="#"]'));
    const pairs = navLinks.map(link => { const id = (link.getAttribute('href') || '').slice(1), section = id ? $(id) : null; return section ? { id, link, section } : null; }).filter(Boolean);
    let curId = pairs[0]?.id || '';
    const setActive = id => {
      if (!id || id === curId) return;
      curId = id;
      pairs.forEach(p => { const on = p.id === id; p.link.classList.toggle('active', on); if (on) p.link.setAttribute('aria-current', 'location'); else p.link.removeAttribute('aria-current'); });
    };
    if (pairs.length && 'IntersectionObserver' in window) {
      const vis = new Set();
      const obs = new IntersectionObserver(entries => {
        entries.forEach(e => { if (e.isIntersecting) vis.add(e.target.id); else vis.delete(e.target.id); });
        const top = pairs.find(p => vis.has(p.id)); if (top) setActive(top.id);
      }, { rootMargin: '-18% 0px -65% 0px', threshold: [0, 0.1] });
      pairs.forEach(p => obs.observe(p.section));
    }

    let btt = $('manya-back-to-top');
    if (!btt) {
      btt = document.createElement('button');
      btt.id = 'manya-back-to-top'; btt.type = 'button'; btt.textContent = '↑';
      btt.setAttribute('aria-label', 'Volver arriba'); document.body.appendChild(btt);
    }
    btt.onclick = () => window.scrollTo({ top: 0, behavior: 'smooth' });

    // Single rAF-throttled passive scroll handler (zero layout thrashing)
    let scrollTick = false;
    window.addEventListener('scroll', () => {
      if (scrollTick) return;
      scrollTick = true;
      requestAnimationFrame(() => {
        const y = window.scrollY;
        btt.classList.toggle('visible', y > 520);
        if (pairs.length && y < 100) setActive(pairs[0].id);
        scrollTick = false;
      });
    }, { passive: true });

    const installBtn = $('pwa-install-btn');
    let deferred = null;
    window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); deferred = e; if (installBtn) installBtn.hidden = false; });
    installBtn?.addEventListener('click', async () => {
      if (!deferred) return;
      try { deferred.prompt(); const c = await deferred.userChoice; if (c?.outcome === 'accepted') { installBtn.hidden = true; showToast('📲 ¡Manya ServicioTI instalada!', 'success'); } } catch (_) {}
      deferred = null;
    });
    window.addEventListener('appinstalled', () => { if (installBtn) installBtn.hidden = true; deferred = null; showToast('🎉 ¡App lista en tu inicio!', 'success'); });
  }

  async function init() {
    setupLightbox();
    initNavigationAndPwa();
    initTacticalBoard();

    // 1 single HTTP request via unified portal_bundle.json (with automatic individual-file fallback)
    let data = await loadJsonSafe('data/portal_bundle.json');
    if (!data || !data.live) {
      const [live, digest, galleries, squad, h2h, efemerides, rival, influencers, tattoos, escudos] = await Promise.all([
        loadJsonSafe('data/live_status.json'), loadJsonSafe('data/news_digest.json'),
        loadJsonSafe('data/galleries.json'), loadJsonSafe('data/squad_2026.json'),
        loadJsonSafe('data/historial_activo.json'), loadJsonSafe('data/efemerides_hoy.json'),
        loadJsonSafe('data/rival_intelligence.json'), loadJsonSafe('data/influencers_feed.json'),
        loadJsonSafe('data/tatuajes_manya.json'), loadJsonSafe('data/escudos_clubes.json')
      ]);
      data = { live, digest, galleries, squad, h2h, efemerides, rival, influencers, tattoos, escudos };
    }
    if (data.escudos) state.escudosCatalog = data.escudos;

    if (data.live) {
      state.live = data.live; state.standingsTab = data.live.torneo_activo_id || 'anual';
      renderMatchHero(data.live); renderStandingsTabs(); renderStandings(); initSimulator();
      if (!window._manyaLivePolling) {
        window._manyaLivePolling = setInterval(async () => {
          if (state.live?.fase_partido === 'EN_VIVO' || state.live?.fase_partido === 'PREVIA') {
            const fresh = await loadJsonSafe('data/live_status.json');
            if (fresh && fresh.actualizado !== state.live.actualizado) { state.live = fresh; renderMatchHero(fresh); renderStandings(); }
          }
        }, 45000);
      }
    }
    if (data.h2h) renderHeadToHead(data.h2h);
    if (data.efemerides) renderEfemerides(data.efemerides);
    if (data.rival) renderRivalIntelligence(data.rival);
    if (data.influencers?.length) renderInfluencersSection(data.influencers);
    if (data.tattoos?.length) {
      renderTattooGallery(data.tattoos);
      const tTabs = document.querySelectorAll('#tattoo-filter-tabs .tattoo-filter-btn');
      tTabs.forEach(btn => { btn.onclick = () => { tTabs.forEach(b => { b.classList.remove('active'); b.setAttribute('aria-selected', 'false'); }); btn.classList.add('active'); btn.setAttribute('aria-selected', 'true'); renderTattooGallery(data.tattoos, btn.getAttribute('data-cat') || 'all'); }; });
    }
    const gal = data.galleries || [];
    renderHeroInstagramPost(gal[0] || null, data.digest);
    if (gal.length) {
      state.galleries = gal; renderGallery(gal, 'all');
      const gTabs = document.querySelectorAll('#gallery-filters .gallery-tab');
      gTabs.forEach(tab => { tab.onclick = () => { gTabs.forEach(t => { t.classList.remove('active'); t.setAttribute('aria-selected', 'false'); }); tab.classList.add('active'); tab.setAttribute('aria-selected', 'true'); state.galleryFilter = tab.getAttribute('data-filter') || 'all'; state.galleryLimit = 6; renderGallery(gal, state.galleryFilter); }; });
    }
    if (data.squad?.jugadores?.length >= 11) {
      state.squad = data.squad;
      state.initialLineup = data.squad.jugadores.filter(p => p.titular).slice(0, 11).map(p => Object.assign({}, p));
      state.initialBench = data.squad.jugadores.filter(p => !p.titular).map(p => Object.assign({}, p));
      applyIdealLineup2026(true);
    }
    if (data.digest) {
      const bUrl = safeUrl(data.digest.blogger_post_url || 'https://www.servicioti.com.uy/p/penarol-proximo-partido-radiografia.html', 'https://www.servicioti.com.uy/p/penarol-proximo-partido-radiografia.html');
      document.querySelectorAll('.dynamic-blogger-link').forEach(a => { a.href = bUrl; });
      hydrateEditorialSection(data.digest);
    }
    renderTrivia();
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').then(r => r.update()).catch(() => {});
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})(typeof globalThis !== 'undefined' ? globalThis : window);
