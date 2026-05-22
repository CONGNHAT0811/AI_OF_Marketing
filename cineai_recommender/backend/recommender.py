from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.neighbors import NearestNeighbors

from .data_loader import load_data

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models"
CONTENT_MODEL_PATH = MODEL_DIR / "content_tfidf.joblib"


@dataclass
class RecommenderStore:
    movies: pd.DataFrame
    ratings: pd.DataFrame
    tfidf: TfidfVectorizer
    content_matrix: csr_matrix
    user_item: csr_matrix
    movie_id_to_idx: dict[int, int]
    idx_to_movie_id: dict[int, int]
    user_id_to_idx: dict[int, int]
    item_knn: NearestNeighbors


def _build_or_load_tfidf(movies: pd.DataFrame) -> tuple[TfidfVectorizer, csr_matrix]:
    MODEL_DIR.mkdir(exist_ok=True)

    # Cache cũ có thể bị lỗi nếu bạn đổi dataset hoặc chạy dở giữa chừng.
    # Vì vậy kiểm tra shape trước khi dùng lại.
    if CONTENT_MODEL_PATH.exists():
        try:
            pack = joblib.load(CONTENT_MODEL_PATH)
            tfidf = pack["tfidf"]
            matrix = pack["matrix"]
            if matrix.shape[0] == movies.shape[0]:
                return tfidf, matrix
            print("TF-IDF cache không khớp dataset. Build lại model...")
            CONTENT_MODEL_PATH.unlink(missing_ok=True)
        except Exception as exc:
            print("Không đọc được TF-IDF cache. Build lại model...")
            print(exc)
            CONTENT_MODEL_PATH.unlink(missing_ok=True)

    tfidf = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1)
    matrix = tfidf.fit_transform(movies["content_text"].fillna(""))
    joblib.dump({"tfidf": tfidf, "matrix": matrix}, CONTENT_MODEL_PATH)
    return tfidf, matrix


def build_store() -> RecommenderStore:
    movies, ratings, _, _ = load_data()
    tfidf, content_matrix = _build_or_load_tfidf(movies)

    movie_ids = movies["movieId"].astype(int).tolist()
    movie_id_to_idx = {mid: i for i, mid in enumerate(movie_ids)}
    idx_to_movie_id = {i: mid for mid, i in movie_id_to_idx.items()}

    user_ids = sorted(ratings["userId"].unique())
    user_id_to_idx = {uid: i for i, uid in enumerate(user_ids)}
    row = ratings["userId"].map(user_id_to_idx).to_numpy()
    col = ratings["movieId"].map(movie_id_to_idx).to_numpy()
    val = ratings["rating"].astype(float).to_numpy()
    user_item = csr_matrix((val, (row, col)), shape=(len(user_ids), len(movie_ids)))

    # KNN item-based collaborative filtering: mỗi item là vector rating của users.
    item_user = user_item.T
    item_knn = NearestNeighbors(metric="cosine", algorithm="brute")
    item_knn.fit(item_user)

    return RecommenderStore(
        movies=movies,
        ratings=ratings,
        tfidf=tfidf,
        content_matrix=content_matrix,
        user_item=user_item,
        movie_id_to_idx=movie_id_to_idx,
        idx_to_movie_id=idx_to_movie_id,
        user_id_to_idx=user_id_to_idx,
        item_knn=item_knn,
    )


def serialize_movie(row: pd.Series, score: float | None = None) -> dict:
    return {
        "movieId": int(row["movieId"]),
        "title": str(row["clean_title"]),
        "full_title": str(row["title"]),
        "year": None if pd.isna(row.get("year")) else int(row["year"]),
        "genres": row.get("genres_list", []),
        "rating_mean": float(row.get("rating_mean", 0)),
        "rating_count": int(row.get("rating_count", 0)),
        "tmdbId": None if pd.isna(row.get("tmdbId")) else int(row["tmdbId"]),
        "score": None if score is None else round(float(score), 4),
    }


def search_movies(store: RecommenderStore, query: str, limit: int = 10) -> list[dict]:
    """Tìm kiếm phim theo tên, thể loại hoặc năm.

    Ví dụ:
    - matrix          -> tìm theo tên
    - comedy          -> tìm theo thể loại Comedy
    - 1999            -> tìm theo năm phát hành
    - comedy 1999     -> ưu tiên phim vừa khớp genre vừa khớp năm
    """
    q = str(query or "").strip().lower()
    if not q:
        data = store.movies.sort_values(["rating_count", "rating_mean"], ascending=False).head(limit)
        return [serialize_movie(r) for _, r in data.iterrows()]

    m = store.movies.copy()
    title = m["clean_title"].fillna("").str.lower()
    genres = m["genres"].fillna("").str.replace("|", " ", regex=False).str.lower()
    year_text = m["year"].fillna(0).astype(int).astype(str)
    tags = m.get("tag", pd.Series("", index=m.index)).fillna("").str.lower()

    tokens = [t for t in q.replace(",", " ").split() if t]
    score = pd.Series(0.0, index=m.index)

    # Match toàn cụm.
    score += title.str.contains(q, regex=False, na=False).astype(float) * 8
    score += genres.str.contains(q, regex=False, na=False).astype(float) * 5
    score += tags.str.contains(q, regex=False, na=False).astype(float) * 2
    if q.isdigit() and len(q) == 4:
        score += (year_text == q).astype(float) * 6

    # Match từng token để query như "action 1999" vẫn ra kết quả tốt.
    for token in tokens:
        score += title.str.contains(token, regex=False, na=False).astype(float) * 3
        score += genres.str.contains(token, regex=False, na=False).astype(float) * 2.5
        score += tags.str.contains(token, regex=False, na=False).astype(float) * 1
        if token.isdigit() and len(token) == 4:
            score += (year_text == token).astype(float) * 4

    data = m.loc[score > 0].copy()
    if data.empty:
        return []

    data["search_score"] = score.loc[data.index]
    data = data.sort_values(["search_score", "rating_count", "rating_mean"], ascending=False).head(limit)
    return [serialize_movie(r, r["search_score"]) for _, r in data.iterrows()]


def trending_movies(store: RecommenderStore, limit: int = 12) -> list[dict]:
    m = store.movies.copy()
    # Bayesian weighted rating để tránh phim ít rating lên quá cao.
    c = m["rating_mean"].mean()
    v_min = m["rating_count"].quantile(0.70)
    v = m["rating_count"]
    r = m["rating_mean"]
    m["weighted"] = (v / (v + v_min)) * r + (v_min / (v + v_min)) * c
    data = m[m["rating_count"] >= v_min].sort_values("weighted", ascending=False).head(limit)
    return [serialize_movie(row, row["weighted"]) for _, row in data.iterrows()]


def content_recommend(store: RecommenderStore, movie_id: int, limit: int = 10) -> list[dict]:
    if movie_id not in store.movie_id_to_idx:
        return []
    idx = store.movie_id_to_idx[movie_id]
    sims = cosine_similarity(store.content_matrix[idx], store.content_matrix).ravel()
    order = np.argsort(-sims)
    recs = []
    for i in order:
        mid = store.idx_to_movie_id[int(i)]
        if mid == movie_id:
            continue
        row = store.movies.iloc[int(i)]
        recs.append(serialize_movie(row, sims[int(i)]))
        if len(recs) >= limit:
            break
    return recs


def genre_recommend(store: RecommenderStore, genres: list[str], limit: int = 10) -> list[dict]:
    wanted = {g.lower() for g in genres}
    m = store.movies.copy()
    m["genre_overlap"] = m["genres_list"].apply(lambda gs: len(wanted.intersection({g.lower() for g in gs})))
    data = m[m["genre_overlap"] > 0].sort_values(
        ["genre_overlap", "rating_mean", "rating_count"], ascending=False
    ).head(limit)
    return [serialize_movie(row, row["genre_overlap"]) for _, row in data.iterrows()]


def item_collab_recommend(store: RecommenderStore, movie_id: int, limit: int = 10) -> list[dict]:
    if movie_id not in store.movie_id_to_idx:
        return []
    idx = store.movie_id_to_idx[movie_id]
    distances, indices = store.item_knn.kneighbors(store.user_item.T[idx], n_neighbors=limit + 1)
    recs = []
    for dist, i in zip(distances[0], indices[0]):
        mid = store.idx_to_movie_id[int(i)]
        if mid == movie_id:
            continue
        recs.append(serialize_movie(store.movies.iloc[int(i)], 1.0 - float(dist)))
        if len(recs) >= limit:
            break
    return recs


def profile_recommend(store: RecommenderStore, movie_ids: list[int], limit: int = 10) -> list[dict]:
    valid = [mid for mid in movie_ids if mid in store.movie_id_to_idx]
    if not valid:
        return []
    idxs = [store.movie_id_to_idx[mid] for mid in valid]

    # Hồ sơ nội dung = trung bình TF-IDF các phim user thích.
    profile_vec = store.content_matrix[idxs].mean(axis=0)
    content_scores = cosine_similarity(np.asarray(profile_vec), store.content_matrix).ravel()

    # Hồ sơ cộng tác = trung bình độ tương tự item-item với các phim user thích.
    collab_scores = np.zeros(store.movies.shape[0])
    for idx in idxs:
        distances, indices = store.item_knn.kneighbors(store.user_item.T[idx], n_neighbors=80)
        for dist, i in zip(distances[0], indices[0]):
            collab_scores[int(i)] = max(collab_scores[int(i)], 1.0 - float(dist))

    # Hybrid score: 60% content + 40% collaborative.
    scores = 0.6 * content_scores + 0.4 * collab_scores
    for idx in idxs:
        scores[idx] = -1
    order = np.argsort(-scores)
    recs = []
    for i in order[:limit]:
        recs.append(serialize_movie(store.movies.iloc[int(i)], scores[int(i)]))
    return recs
