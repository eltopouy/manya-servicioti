# -*- coding: utf-8 -*-
"""Shared high-speed HTTP/MCP pooled client, TTL cache, text helpers, and club registry."""

import json
import random
import re
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import requests
import urllib3
from requests.adapters import HTTPAdapter

from manya_logging import get_manya_logger

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

BASE_DIR = Path(__file__).resolve().parent.parent
AUTOMATION_DIR = BASE_DIR / "automation"
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
CACHE_DIR = Path.home() / ".manya_cache"
UY_TZ = timezone(timedelta(hours=-3))
MCP_1891_URL = "https://mcp.1891.uy/mcp"

DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

HEADERS_HTTP = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 "
        "(ServicioTI-ManyaCore/11.0)"
    )
}

logger = get_manya_logger("ManyaCore")
_NON_ALNUM_RE = re.compile(r"[^a-zA-Z0-9._-]+")


def strip_accents(text: str) -> str:
    if not text:
        return ""
    s = text.replace("\u00a0", " ") if "\u00a0" in text else text
    if s.isascii():
        return s
    norm = unicodedata.normalize("NFKD", s)
    return "".join(c for c in norm if not unicodedata.combining(c))


def strip_accents_lower(text: str) -> str:
    if not text:
        return ""
    s = text.replace("\u00a0", " ") if "\u00a0" in text else text
    if s.isascii():
        return s.lower().strip()
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower().strip()


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return {} if default is None else default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {} if default is None else default


def write_json(path: Path, payload: Any, indent: Optional[int] = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = (
        json.dumps(payload, ensure_ascii=False, indent=indent)
        if indent is not None
        else json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    )
    path.write_text(text, encoding="utf-8")


class ManyaHttp:
    """Thread-safe pooled HTTP/1.1 Keep-Alive & 1891 MCP client with memory+disk TTL cache."""

    _session: Optional[requests.Session] = None
    _mem_cache: Dict[str, tuple[float, Any]] = {}

    @classmethod
    def session(cls) -> requests.Session:
        if cls._session is None:
            s = requests.Session()
            adapter = HTTPAdapter(pool_connections=16, pool_maxsize=24)
            s.mount("https://", adapter)
            s.mount("http://", adapter)
            s.headers.update(HEADERS_HTTP)
            cls._session = s
        return cls._session

    @classmethod
    def _cache_file(cls, key: str) -> Path:
        return CACHE_DIR / f"{_NON_ALNUM_RE.sub('_', key)[:80]}.json"

    @classmethod
    def read_cache(cls, key: str, max_age_sec: Optional[int] = None) -> Optional[Any]:
        now = time.time()
        mem = cls._mem_cache.get(key)
        if mem is not None:
            ts, payload = mem
            if max_age_sec is None or (now - ts) <= max_age_sec:
                return payload
        p = cls._cache_file(key)
        if not p.exists():
            return None
        try:
            wrapped = json.loads(p.read_text(encoding="utf-8"))
            ts = float(wrapped.get("cached_at", 0))
            payload = wrapped.get("payload")
            cls._mem_cache[key] = (ts, payload)
            if max_age_sec is not None and (now - ts) > max_age_sec:
                return None
            return payload
        except Exception:
            return None

    @classmethod
    def write_cache(cls, key: str, payload: Any) -> None:
        now = time.time()
        cls._mem_cache[key] = (now, payload)
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            wrapped = {
                "cached_at": now,
                "cached_iso": datetime.now(UY_TZ).isoformat(),
                "payload": payload,
            }
            cls._cache_file(key).write_text(
                json.dumps(wrapped, ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8",
            )
        except Exception:
            pass

    @classmethod
    def request_bytes(
        cls,
        url: str,
        method: str = "GET",
        data: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: int = 10,
        retries: int = 3,
        backoff_base: float = 0.5,
    ) -> Optional[bytes]:
        sess = cls.session()
        last_err: Optional[Exception] = None
        for attempt in range(max(1, retries)):
            try:
                resp = sess.request(
                    method, url, data=data, headers=headers, timeout=timeout, verify=False
                )
                if resp.status_code == 200:
                    return resp.content
                if resp.status_code not in (408, 429, 500, 502, 503, 504):
                    return None
                last_err = RuntimeError(f"HTTP {resp.status_code}")
            except Exception as e:
                last_err = e
            if attempt < retries - 1:
                time.sleep(backoff_base * (2 ** attempt) + random.uniform(0.0, 0.2))
        logger.debug(f"[HTTP] Fallo definitivo en {url}: {last_err}")
        return None

    @classmethod
    def fetch_json(
        cls,
        url: str,
        timeout: int = 10,
        retries: int = 3,
        cache_key: Optional[str] = None,
        fresh_ttl: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        if cache_key and fresh_ttl is not None:
            fresh = cls.read_cache(cache_key, max_age_sec=fresh_ttl)
            if fresh is not None:
                return fresh
        raw = cls.request_bytes(url, timeout=timeout, retries=retries)
        if raw is not None:
            try:
                parsed = json.loads(raw.decode("utf-8", errors="ignore"))
                if cache_key:
                    cls.write_cache(cache_key, parsed)
                return parsed
            except Exception as e:
                logger.debug(f"[HTTP] Error decodificando JSON de {url}: {e}")
        return cls.read_cache(cache_key) if cache_key else None

    @classmethod
    def fetch_text(
        cls,
        url: str,
        timeout: int = 12,
        retries: int = 3,
        cache_key: Optional[str] = None,
        fresh_ttl: Optional[int] = None,
    ) -> Optional[str]:
        if cache_key and fresh_ttl is not None:
            fresh = cls.read_cache(cache_key, max_age_sec=fresh_ttl)
            if isinstance(fresh, str) and fresh.strip():
                return fresh
        raw = cls.request_bytes(url, timeout=timeout, retries=retries)
        if raw is not None:
            txt = raw.decode("utf-8", errors="ignore")
            if cache_key and txt.strip():
                cls.write_cache(cache_key, txt)
            return txt
        cached = cls.read_cache(cache_key) if cache_key else None
        return cached if isinstance(cached, str) and cached.strip() else None

    @classmethod
    def call_1891_mcp(
        cls,
        tool_name: str,
        arguments: Optional[dict] = None,
        timeout: int = 12,
        retries: int = 3,
        cache_key: Optional[str] = None,
        fresh_ttl: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        if cache_key and fresh_ttl is not None:
            fresh = cls.read_cache(cache_key, max_age_sec=fresh_ttl)
            if fresh is not None:
                return fresh
        payload = {
            "jsonrpc": "2.0",
            "id": 1891,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments or {}},
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        raw_bytes = cls.request_bytes(
            MCP_1891_URL,
            method="POST",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            timeout=timeout,
            retries=retries,
        )
        if raw_bytes is not None:
            raw = raw_bytes.decode("utf-8", errors="ignore")
            parsed_res = cls._parse_mcp_response(raw)
            if parsed_res is not None:
                if cache_key:
                    cls.write_cache(cache_key, parsed_res)
                return parsed_res
        return cls.read_cache(cache_key) if cache_key else None

    @staticmethod
    def _parse_mcp_response(raw: str) -> Optional[Dict[str, Any]]:
        for line in raw.split("\n"):
            if line.startswith("data:"):
                try:
                    content = json.loads(line[5:].strip()).get("result", {}).get("content", [])
                    if content and content[0].get("text"):
                        return json.loads(content[0]["text"])
                except Exception:
                    continue
        if raw.strip().startswith("{"):
            try:
                content = json.loads(raw).get("result", {}).get("content", [])
                if content and content[0].get("text"):
                    return json.loads(content[0]["text"])
            except Exception:
                pass
        return None


class ManyaDirectoryRegistry:
    """In-memory cached club & source directory (guards against empty/ambiguous queries)."""

    _cached: Optional[Dict[str, Any]] = None

    @classmethod
    def load(cls) -> Dict[str, Any]:
        if cls._cached is None:
            cls._cached = read_json(DATA_DIR / "fuentes_catalogo.json", {})
        return cls._cached

    @classmethod
    def get_club(cls, query: str) -> Optional[Dict[str, Any]]:
        q_norm = strip_accents_lower(query)
        if len(q_norm) < 2:
            return None
        clubes = cls.load().get("clubes_primera_division_2026", {})
        if q_norm in clubes:
            return {**clubes[q_norm], "slug": q_norm}
        for slug, data in clubes.items():
            if strip_accents_lower(data.get("abreviatura", "")) == q_norm:
                return {**data, "slug": slug}
        for slug, data in clubes.items():
            short_n = strip_accents_lower(data.get("nombre_corto", ""))
            off_n = strip_accents_lower(data.get("nombre_oficial", ""))
            if q_norm == short_n or q_norm == off_n or (len(q_norm) >= 4 and (q_norm in short_n or q_norm in off_n)):
                if slug == "cerro" and "largo" in q_norm:
                    continue
                return {**data, "slug": slug}
        return None
