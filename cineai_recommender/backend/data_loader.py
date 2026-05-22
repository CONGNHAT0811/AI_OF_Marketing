from __future__ import annotations

import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
ML_DIR = DATA_DIR / "ml-latest-small"
ZIP_PATH = DATA_DIR / "ml-latest-small.zip"
MOVIELENS_URL = "https://files.grouplens.org/datasets/movielens/ml-latest-small.zip"

REQUIRED_FILES = ["movies.csv", "ratings.csv", "tags.csv", "links.csv"]


def dataset_is_ready() -> bool:
    """Kiểm tra đủ 4 file CSV bắt buộc của MovieLens."""
    return all((ML_DIR / name).exists() for name in REQUIRED_FILES)


def extract_local_zip() -> bool:
    """Nếu người dùng đã tải ml-latest-small.zip vào thư mục data thì giải nén."""
    if not ZIP_PATH.exists():
        return False

    print(f"Found local zip: {ZIP_PATH}. Extracting...")
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zf.extractall(DATA_DIR)

    return dataset_is_ready()


def ensure_movielens() -> None:
    """
    Chuẩn bị dữ liệu MovieLens theo thứ tự ưu tiên:
    1. Nếu đã có data/ml-latest-small/*.csv thì dùng luôn.
    2. Nếu có data/ml-latest-small.zip thì giải nén.
    3. Nếu chưa có gì thì mới thử tải online.

    Nhờ vậy project vẫn chạy được khi bạn đã tải dataset thủ công.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ML_DIR.mkdir(parents=True, exist_ok=True)

    if dataset_is_ready():
        print("MovieLens dataset is ready.")
        return

    if extract_local_zip():
        print("MovieLens extracted from local zip successfully.")
        return

    try:
        print("Local MovieLens dataset not found. Downloading ml-latest-small...")
        response = requests.get(MOVIELENS_URL, timeout=120)
        response.raise_for_status()
        ZIP_PATH.write_bytes(response.content)

        if extract_local_zip():
            print("MovieLens downloaded and extracted successfully.")
            return

    except requests.exceptions.RequestException as exc:
        raise RuntimeError(
            "Không tải được MovieLens dataset từ internet.\n\n"
            "Cách sửa:\n"
            "1) Tải file ml-latest-small.zip thủ công.\n"
            "2) Đặt file vào: cineai_recommender/data/ml-latest-small.zip\n"
            "3) Hoặc giải nén sẵn vào: cineai_recommender/data/ml-latest-small/\n"
            "4) Trong thư mục đó phải có: movies.csv, ratings.csv, tags.csv, links.csv\n\n"
            f"Lỗi gốc: {exc}"
        ) from exc

    missing = [name for name in REQUIRED_FILES if not (ML_DIR / name).exists()]
    if missing:
        raise RuntimeError(
            "Dataset MovieLens chưa đúng cấu trúc.\n"
            f"Thiếu file: {', '.join(missing)}\n"
            f"Thư mục đúng phải là: {ML_DIR}\n"
        )


def parse_year(title: str) -> int | None:
    if not isinstance(title, str):
        return None
    if len(title) >= 6 and title[-1] == ")" and title[-6] == "(":
        raw = title[-5:-1]
        return int(raw) if raw.isdigit() else None
    return None


def clean_title(title: str) -> str:
    if isinstance(title, str) and len(title) >= 6 and title[-1] == ")" and title[-6] == "(":
        return title[:-7].strip()
    return title


def load_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ensure_movielens()

    movies = pd.read_csv(ML_DIR / "movies.csv")
    ratings = pd.read_csv(ML_DIR / "ratings.csv")
    tags = pd.read_csv(ML_DIR / "tags.csv")
    links = pd.read_csv(ML_DIR / "links.csv")

    movies["year"] = movies["title"].apply(parse_year)
    movies["clean_title"] = movies["title"].apply(clean_title)
    movies["genres_list"] = movies["genres"].fillna("").apply(
        lambda x: [] if x == "(no genres listed)" else x.split("|")
    )

    rating_stats = ratings.groupby("movieId").agg(
        rating_mean=("rating", "mean"),
        rating_count=("rating", "count"),
    ).reset_index()

    movies = movies.merge(rating_stats, on="movieId", how="left")
    movies["rating_mean"] = movies["rating_mean"].fillna(0).round(2)
    movies["rating_count"] = movies["rating_count"].fillna(0).astype(int)
    movies = movies.merge(links, on="movieId", how="left")

    if not tags.empty:
        tag_text = tags.groupby("movieId")["tag"].apply(lambda s: " ".join(map(str, s))).reset_index()
        movies = movies.merge(tag_text, on="movieId", how="left")
    else:
        movies["tag"] = ""

    movies["tag"] = movies["tag"].fillna("")
    movies["content_text"] = (
        movies["clean_title"].fillna("") + " " +
        movies["genres"].fillna("").str.replace("|", " ", regex=False) + " " +
        movies["tag"].fillna("") + " " +
        movies["year"].fillna(0).astype(int).astype(str)
    )

    return movies, ratings, tags, links
