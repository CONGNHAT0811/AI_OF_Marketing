from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Any

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
CACHE_DIR = ROOT / "models"
CACHE_PATH = CACHE_DIR / "tmdb_cache.json"

load_dotenv(ENV_PATH, override=True)

TMDB_API_KEY = os.getenv("TMDB_API_KEY", "").strip()
TMDB_READ_TOKEN = os.getenv("TMDB_READ_TOKEN", "").strip()

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"
TMDB_BACKDROP_BASE = "https://image.tmdb.org/t/p/w1280"

# Giữ timeout thấp để web không bị treo khi mạng tới TMDB chậm.
REQUEST_TIMEOUT = 4

_cache_lock = Lock()


def _load_cache() -> dict[str, Any]:
    if not CACHE_PATH.exists():
        return {}
    try:
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_cache(cache: dict[str, Any]) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        CACHE_PATH.write_text(
            json.dumps(cache, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as exc:
        print("Không lưu được TMDB cache:", exc)


TMDB_CACHE: dict[str, Any] = _load_cache()


@lru_cache(maxsize=4096)
def get_tmdb_details(tmdb_id: int | float | str | None) -> dict[str, Any]:
    """
    Lấy poster, backdrop, overview, runtime từ TMDB bằng tmdbId của MovieLens.
    Có cache local để lần sau load nhanh hơn.
    Nếu TMDB chậm hoặc lỗi mạng, trả {} ngay để web vẫn chạy mượt.
    """
    if tmdb_id is None:
        return {}

    try:
        tmdb_id_int = int(float(tmdb_id))
    except Exception:
        return {}

    if tmdb_id_int <= 0:
        return {}

    cache_key = str(tmdb_id_int)
    if cache_key in TMDB_CACHE:
        return TMDB_CACHE[cache_key]

    if not TMDB_API_KEY and not TMDB_READ_TOKEN:
        return {}

    url = f"{TMDB_API_BASE}/movie/{tmdb_id_int}"
    headers: dict[str, str] = {}
    params: dict[str, str] = {"language": "vi-VN"}

    if TMDB_READ_TOKEN:
        headers["Authorization"] = f"Bearer {TMDB_READ_TOKEN}"
    else:
        params["api_key"] = TMDB_API_KEY

    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )

        if not response.ok:
            print("TMDB ERROR:", tmdb_id_int, response.status_code, response.text[:180])
            return {}

        data = response.json()

        # Nếu tiếng Việt thiếu poster hoặc mô tả, thử gọi tiếng Anh nhưng vẫn timeout ngắn.
        if not data.get("poster_path") or not data.get("overview"):
            params_en = dict(params)
            params_en["language"] = "en-US"
            try:
                response_en = requests.get(
                    url,
                    params=params_en,
                    headers=headers,
                    timeout=REQUEST_TIMEOUT,
                )
                if response_en.ok:
                    data_en = response_en.json()
                    data["poster_path"] = data.get("poster_path") or data_en.get("poster_path")
                    data["backdrop_path"] = data.get("backdrop_path") or data_en.get("backdrop_path")
                    data["overview"] = data.get("overview") or data_en.get("overview")
                    data["runtime"] = data.get("runtime") or data_en.get("runtime")
                    data["release_date"] = data.get("release_date") or data_en.get("release_date")
                    data["vote_average"] = data.get("vote_average") or data_en.get("vote_average")
            except requests.RequestException:
                pass

        poster_path = data.get("poster_path")
        backdrop_path = data.get("backdrop_path")

        result = {
            "poster_url": f"{TMDB_IMAGE_BASE}{poster_path}" if poster_path else None,
            "backdrop_url": f"{TMDB_BACKDROP_BASE}{backdrop_path}" if backdrop_path else None,
            "overview": data.get("overview") or "",
            "runtime": data.get("runtime"),
            "release_date": data.get("release_date") or "",
            "tmdb_rating": data.get("vote_average"),
            "tmdb_url": f"https://www.themoviedb.org/movie/{tmdb_id_int}",
        }

        with _cache_lock:
            TMDB_CACHE[cache_key] = result
            _save_cache(TMDB_CACHE)

        return result

    except requests.RequestException as exc:
        print(f"TMDB timeout/error for tmdb_id={tmdb_id_int}: {exc}")
        return {}


def tmdb_status() -> dict[str, Any]:
    """API debug: /api/tmdb/status"""
    test = get_tmdb_details(550)  # Fight Club
    return {
        "env_path": str(ENV_PATH),
        "env_exists": ENV_PATH.exists(),
        "has_api_key": bool(TMDB_API_KEY),
        "has_read_token": bool(TMDB_READ_TOKEN),
        "api_key_preview": f"{TMDB_API_KEY[:4]}...{TMDB_API_KEY[-4:]}" if TMDB_API_KEY else None,
        "cache_path": str(CACHE_PATH),
        "cache_size": len(TMDB_CACHE),
        "request_timeout_seconds": REQUEST_TIMEOUT,
        "test_has_poster": bool(test.get("poster_url")),
        "test_poster_url": test.get("poster_url"),
    }
