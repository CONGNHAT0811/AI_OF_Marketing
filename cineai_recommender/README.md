# CineFlix Movie Recommender

Bản này đã loại bỏ phần quick-search lớn ở trang chủ. Trang chủ chỉ còn thanh tìm kiếm nhỏ ở navbar và khu lọc phim theo Genres dưới hero.

Chạy:

```bash
cd /d D:\AI_OF_Marketing\cineai_recommender
d:\AI_OF_Marketing\.venv\Scripts\activate.bat
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8010
```

Mở: http://127.0.0.1:8010

Nếu giao diện cũ vẫn hiện, bấm Ctrl + F5 hoặc mở tab ẩn danh vì trình duyệt đang cache.

# CineFlix MovieLens Recommender

Website gợi ý phim dùng FastAPI + MovieLens + TMDB poster.

## Chức năng chính

- Giao diện web phim kiểu Netflix.
- Trang chủ tự hiện phim nổi bật.
- Poster phim từ TMDB nếu có `TMDB_API_KEY`.
- Tìm kiếm autocomplete theo tên phim, thể loại hoặc năm.
- Lọc nhanh theo thể loại ngay dưới thanh tìm kiếm lớn.
- Click vào phim để xem trang chi tiết.
- Dưới trang chi tiết có:
  - Phim tương tự: Content-Based Filtering.
  - Người xem cũng thích: Collaborative Filtering.
- Tối ưu tốc độ poster:
  - Timeout TMDB ngắn để không treo web.
  - Cache poster vào `models/tmdb_cache.json`.
  - Gọi poster song song ở backend.

## Cấu trúc

```text
cineai_recommender/
├── backend/
│   ├── data_loader.py
│   ├── main.py
│   ├── recommender.py
│   └── tmdb.py
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── data/ml-latest-small/
│   ├── movies.csv
│   ├── ratings.csv
│   ├── tags.csv
│   └── links.csv
├── models/
├── .env.example
├── requirements.txt
└── README.md
```

## Cài đặt

```bash
cd /d D:\AI_OF_Marketing\cineai_recommender
d:\AI_OF_Marketing\.venv\Scripts\activate.bat
pip install -r requirements.txt
```

## Thêm TMDB key để hiện poster

Tạo file `.env` ở thư mục gốc project:

```env
TMDB_API_KEY=key_cua_ban
```

Không dùng `.env.example` trực tiếp. Hãy copy `.env.example` thành `.env`.

## Chạy web

Nên dùng port 8010 để tránh server cũ ở port 8000:

```bash
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8010
```

Mở:

```text
http://127.0.0.1:8010
```

## Kiểm tra API

```text
http://127.0.0.1:8010/api/health
http://127.0.0.1:8010/api/tmdb/status
http://127.0.0.1:8010/api/trending?limit=1
```

Nếu TMDB mạng chậm, web vẫn chạy và dùng poster fallback. Khi TMDB gọi được, poster sẽ được cache và các lần sau load nhanh hơn.


## Cập nhật giao diện
- Đã bỏ khối quick-search lớn ở trang chủ.
- Giữ tìm kiếm autocomplete ở thanh navbar.
- Thêm khu lọc phim theo Genres ngay dưới hero banner.
