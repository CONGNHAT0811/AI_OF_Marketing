from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .recommender import (
    build_store,
    content_recommend,
    genre_recommend,
    item_collab_recommend,
    profile_recommend,
    search_movies,
    serialize_movie,
    trending_movies,
)
from .tmdb import get_tmdb_details, tmdb_status

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT / "frontend"

app = FastAPI(title="CineFlix MovieLens Recommender", version="2.2.0-fast-poster")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Lấy poster song song để không phải chờ từng phim một.
poster_executor = ThreadPoolExecutor(max_workers=8)


class ContentRequest(BaseModel):
    movie_id: int = Field(..., alias="movieId")
    limit: int = 10


class GenreRequest(BaseModel):
    genres: List[str]
    limit: int = 10


class HybridRequest(BaseModel):
    movie_ids: List[int] = Field(..., alias="movieIds")
    limit: int = 10


@app.exception_handler(Exception)
def global_error_handler(request, exc: Exception):
    import traceback

    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={
            "error": exc.__class__.__name__,
            "message": str(exc),
            "hint": "Xem terminal uvicorn để biết traceback chi tiết.",
        },
    )


@lru_cache(maxsize=1)
def store():
    return build_store()


def with_poster(movie: dict) -> dict:
    """Thêm poster/overview từ TMDB nếu gọi được. Nếu TMDB chậm, trả fallback nhanh."""
    detail = get_tmdb_details(movie.get("tmdbId"))
    return {
        **movie,
        "poster_url": detail.get("poster_url"),
        "backdrop_url": detail.get("backdrop_url"),
        "overview": detail.get("overview", ""),
        "runtime": detail.get("runtime"),
        "release_date": detail.get("release_date"),
        "tmdb_rating": detail.get("tmdb_rating"),
        "tmdb_url": detail.get("tmdb_url"),
    }


def with_posters(items: list[dict]) -> list[dict]:
    """Lấy poster song song cho danh sách phim."""
    if not items:
        return []
    return list(poster_executor.map(with_poster, items))


@app.get("/api/health")
def health():
    s = store()
    return {
        "status": "ok",
        "movies": int(s.movies.shape[0]),
        "ratings": int(s.ratings.shape[0]),
        "users": int(s.ratings["userId"].nunique()),
    }


@app.get("/api/tmdb/status")
def tmdb_config_status():
    return tmdb_status()


@app.get("/api/genres")
def genres():
    s = store()
    all_genres = sorted({g for gs in s.movies["genres_list"] for g in gs})
    return {"genres": all_genres}


@app.get("/api/movies")
def movies(q: str = "", limit: int = Query(default=10, ge=1, le=50)):
    items = search_movies(store(), q, limit)
    return {"items": with_posters(items)}


@app.get("/api/movies/{movie_id}")
def movie_detail(movie_id: int):
    s = store()
    row = s.movies[s.movies["movieId"] == movie_id]
    if row.empty:
        raise HTTPException(status_code=404, detail="Movie not found")
    return with_poster(serialize_movie(row.iloc[0]))


@app.get("/api/trending")
def trending(limit: int = Query(default=8, ge=1, le=50)):
    items = trending_movies(store(), limit)
    return {"algorithm": "Bayesian weighted rating", "items": with_posters(items)}


@app.post("/api/recommend/content")
def recommend_content(req: ContentRequest):
    items = content_recommend(store(), req.movie_id, req.limit)
    return {"algorithm": "Content-Based TF-IDF + Cosine Similarity", "items": with_posters(items)}


@app.post("/api/recommend/collab")
def recommend_collab(req: ContentRequest):
    items = item_collab_recommend(store(), req.movie_id, req.limit)
    return {"algorithm": "Item-Based Collaborative Filtering + KNN Cosine", "items": with_posters(items)}


@app.post("/api/recommend/genre")
def recommend_genre(req: GenreRequest):
    items = genre_recommend(store(), req.genres, req.limit)
    return {"algorithm": "Genre filtering + weighted popularity", "items": with_posters(items)}


@app.post("/api/recommend/hybrid")
def recommend_hybrid(req: HybridRequest):
    items = profile_recommend(store(), req.movie_ids, req.limit)
    return {"algorithm": "Hybrid recommender", "items": with_posters(items)}


# Luôn để app.mount cuối cùng để các route /api/... không bị StaticFiles bắt mất.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
