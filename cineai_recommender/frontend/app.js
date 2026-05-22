const state = {
  heroMovie: null,
  popularMovies: [],
  activeDetailMovie: null,
  suggestTimers: {},
  genres: [],
  selectedGenres: new Set(),
};

const $ = (id) => document.getElementById(id);

const GENRE_ICONS = {
  Action: "⚔️", Adventure: "🗺️", Animation: "🎨", Children: "🎠", Comedy: "😂",
  Crime: "🔍", Documentary: "📽️", Drama: "🎭", Fantasy: "🧙", "Film-Noir": "🕵️",
  Horror: "👻", IMAX: "🎬", Musical: "🎵", Mystery: "🔮", Romance: "❤️",
  "Sci-Fi": "🚀", Thriller: "😱", War: "🎖️", Western: "🤠",
};

function safeText(value, fallback = "") {
  return value === null || value === undefined || value === "" ? fallback : String(value);
}
function movieYear(movie) { return movie.year || "N/A"; }
function movieGenres(movie, max = 3) { return Array.isArray(movie.genres) ? movie.genres.slice(0, max) : []; }
function ratingText(movie) {
  const rating = Number(movie.rating_mean || 0).toFixed(1);
  const count = Number(movie.rating_count || 0).toLocaleString("vi-VN");
  return `⭐ ${rating} · ${count} lượt đánh giá`;
}
function posterStyle(movie) {
  return movie.poster_url ? `background-image: url('${movie.poster_url}')` : "";
}
function backgroundImage(movie) {
  return movie.backdrop_url || movie.poster_url || "";
}
function fallbackPosterText(movie) {
  const genres = movieGenres(movie, 1);
  if (genres.length && GENRE_ICONS[genres[0]]) return GENRE_ICONS[genres[0]];
  return "🎬";
}
function scoreText(movie) {
  if (movie.score === null || movie.score === undefined) return "";
  const score = Number(movie.score);
  if (Number.isNaN(score)) return "";
  const percent = score <= 1 ? Math.round(score * 100) : Math.round(score);
  return `<div class="score-pill">${percent}% phù hợp</div>`;
}

async function apiGet(url) {
  const res = await fetch(url);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.message || data.detail || data.error || "Lỗi backend");
  return data;
}
async function apiPost(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.message || data.detail || data.error || "Lỗi backend");
  return data;
}

function movieCard(movie) {
  const genres = movieGenres(movie, 3).map(g => `<span class="genre-chip">${g}</span>`).join("");
  const posterClass = movie.poster_url ? "poster" : "poster poster-fallback";
  const posterContent = movie.poster_url ? "" : fallbackPosterText(movie);
  return `
    <article class="movie-card" data-movie-id="${movie.movieId}">
      ${scoreText(movie)}
      <div class="${posterClass}" style="${posterStyle(movie)}">${posterContent}</div>
      <div class="card-info">
        <div class="card-title">${safeText(movie.title)}</div>
        <div class="card-meta"><span>${movieYear(movie)}</span><span>${ratingText(movie)}</span></div>
        <div class="genre-list">${genres}</div>
      </div>
    </article>
  `;
}

function attachMovieCardEvents(container, movies) {
  container.querySelectorAll(".movie-card").forEach(card => {
    card.addEventListener("click", () => {
      const id = Number(card.dataset.movieId);
      if (id) openMoviePage(id);
    });
  });
}
function renderRow(containerId, movies) {
  const container = $(containerId);
  if (!movies || movies.length === 0) {
    container.innerHTML = `<div class="empty">Không có dữ liệu phim.</div>`;
    return;
  }
  container.innerHTML = movies.map(movieCard).join("");
  attachMovieCardEvents(container, movies);
}
function renderGrid(containerId, movies) {
  const container = $(containerId);
  if (!movies || movies.length === 0) {
    container.innerHTML = `<div class="empty">Không tìm thấy phim.</div>`;
    return;
  }
  container.innerHTML = movies.map(movieCard).join("");
  attachMovieCardEvents(container, movies);
}

function setHero(movie) {
  state.heroMovie = movie;
  $("heroTitle").textContent = safeText(movie.title, "CineFlix");
  $("heroText").textContent = movie.overview || "Khám phá phim nổi bật từ MovieLens. Click vào một phim để xem thông tin chi tiết và nhận các phim gợi ý bên dưới.";
  $("heroMeta").innerHTML = `
    <span>${movieYear(movie)}</span>
    <span>${ratingText(movie)}</span>
    <span>${movieGenres(movie, 2).join(" · ") || "MovieLens"}</span>
  `;
  const hero = document.querySelector(".hero");
  const bg = backgroundImage(movie);
  hero.style.backgroundImage = bg
    ? `url('${bg}')`
    : "linear-gradient(135deg, #3a0000, #080808 55%, #171717)";
}

async function loadHome() {
  showHomePage(false);
  try {
    $("featuredGrid").innerHTML = `<div class="loading">Đang tải phim nổi bật...</div>`;
    $("popularRow").innerHTML = `<div class="loading">Đang tải phim...</div>`;

    // Load ít phim ban đầu để trang chủ nhanh hơn. Poster TMDB đã có cache + gọi song song ở backend.
    const trending = await apiGet("/api/trending?limit=8");
    state.popularMovies = trending.items || [];
    if (state.popularMovies.length > 0) setHero(state.popularMovies[0]);

    renderGrid("featuredGrid", state.popularMovies.slice(0, 8));

    const popular = await apiGet("/api/movies?limit=8");
    renderRow("popularRow", popular.items || []);
  } catch (err) {
    const message = `Không tải được dữ liệu: ${err.message}. Hãy kiểm tra dataset MovieLens và terminal uvicorn.`;
    $("featuredGrid").innerHTML = `<div class="empty">${message}</div>`;
    $("popularRow").innerHTML = `<div class="empty">${message}</div>`;
    $("heroTitle").textContent = "Không tải được dữ liệu phim";
    $("heroText").textContent = message;
  }
}

function showHomePage(scrollTop = true) {
  $("homePage").style.display = "block";
  $("detailPage").style.display = "none";
  if (scrollTop) window.scrollTo({ top: 0, behavior: "smooth" });
}
function showDetailPage() {
  $("homePage").style.display = "none";
  $("detailPage").style.display = "block";
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function openMoviePage(movieId) {
  location.hash = `movie/${movieId}`;
  await loadMovieDetail(movieId);
}

async function loadMovieDetail(movieId) {
  showDetailPage();
  $("detailTitle").textContent = "Đang tải phim...";
  $("detailOverview").textContent = "Vui lòng chờ trong giây lát.";
  $("detailGenres").innerHTML = "";
  $("detailMeta").innerHTML = "";
  $("contentRecommendRow").innerHTML = `<div class="loading">Đang tìm phim tương tự...</div>`;
  $("collabRecommendRow").innerHTML = `<div class="loading">Đang tìm phim người xem cũng thích...</div>`;

  try {
    const movie = await apiGet(`/api/movies/${movieId}`);
    state.activeDetailMovie = movie;
    renderMovieDetail(movie);
    await Promise.allSettled([
      loadContentRecommendations(movie.movieId),
      loadCollabRecommendations(movie.movieId),
    ]);
  } catch (err) {
    $("detailTitle").textContent = "Không tải được phim";
    $("detailOverview").textContent = err.message;
    $("contentRecommendRow").innerHTML = `<div class="empty">${err.message}</div>`;
    $("collabRecommendRow").innerHTML = `<div class="empty">${err.message}</div>`;
  }
}

function renderMovieDetail(movie) {
  $("detailTitle").textContent = safeText(movie.title);
  $("detailMeta").innerHTML = `
    <span>${movieYear(movie)}</span>
    <span>${ratingText(movie)}</span>
    ${movie.runtime ? `<span>${movie.runtime} phút</span>` : ""}
  `;
  $("detailOverview").textContent = movie.overview || "Chưa có mô tả từ TMDB. Phần gợi ý bên dưới vẫn hoạt động bằng dữ liệu MovieLens.";
  $("detailGenres").innerHTML = movieGenres(movie, 8).map(g => `<span class="genre-chip">${g}</span>`).join("");

  const poster = $("detailPoster");
  poster.textContent = "";
  poster.classList.remove("poster-fallback");
  if (movie.poster_url) {
    poster.style.backgroundImage = `url('${movie.poster_url}')`;
  } else {
    poster.style.backgroundImage = "linear-gradient(145deg, #292929, #080808)";
    poster.textContent = fallbackPosterText(movie);
    poster.classList.add("poster-fallback");
  }

  const detailHero = $("detailHero");
  const bg = backgroundImage(movie);
  detailHero.style.backgroundImage = bg
    ? `url('${bg}')`
    : "linear-gradient(135deg, #240000, #050505 65%)";
}

async function loadContentRecommendations(movieId) {
  try {
    const data = await apiPost("/api/recommend/content", { movieId: Number(movieId), limit: 10 });
    renderRow("contentRecommendRow", data.items || []);
  } catch (err) {
    $("contentRecommendRow").innerHTML = `<div class="empty">Không lấy được phim tương tự: ${err.message}</div>`;
  }
}
async function loadCollabRecommendations(movieId) {
  try {
    const data = await apiPost("/api/recommend/collab", { movieId: Number(movieId), limit: 10 });
    renderRow("collabRecommendRow", data.items || []);
  } catch (err) {
    $("collabRecommendRow").innerHTML = `<div class="empty">Không lấy được phim người xem cũng thích: ${err.message}</div>`;
  }
}

function renderSuggestions(panel, movies) {
  if (!movies || movies.length === 0) {
    panel.innerHTML = `<div class="empty">Không tìm thấy phim phù hợp.</div>`;
    panel.classList.add("show");
    return;
  }
  panel.innerHTML = movies.map(movie => `
    <div class="suggest-item" data-movie-id="${movie.movieId}">
      ${movie.poster_url ? `<img class="suggest-thumb" src="${movie.poster_url}" alt="${movie.title}">` : `<div class="suggest-thumb poster-fallback">${fallbackPosterText(movie)}</div>`}
      <div>
        <div class="suggest-title">${safeText(movie.title)}</div>
        <div class="suggest-sub">${movieYear(movie)} · ${movieGenres(movie, 2).join(", ") || "MovieLens"}</div>
      </div>
      <div class="suggest-rating">${Number(movie.rating_mean || 0).toFixed(1)}</div>
    </div>
  `).join("");
  panel.classList.add("show");
  panel.querySelectorAll(".suggest-item").forEach(item => {
    item.addEventListener("click", () => {
      const id = Number(item.dataset.movieId);
      hideAllSuggestPanels();
      if (id) openMoviePage(id);
    });
  });
}

function hideAllSuggestPanels() {
  document.querySelectorAll(".suggest-panel").forEach(panel => panel.classList.remove("show"));
}

function setupAutocomplete(inputId, panelId) {
  const input = $(inputId);
  const panel = $(panelId);
  input.addEventListener("input", () => {
    const q = input.value.trim();
    clearTimeout(state.suggestTimers[inputId]);
    if (!q) {
      panel.classList.remove("show");
      panel.innerHTML = "";
      return;
    }
    panel.innerHTML = `<div class="loading">Đang tìm...</div>`;
    panel.classList.add("show");
    state.suggestTimers[inputId] = setTimeout(async () => {
      try {
        const data = await apiGet(`/api/movies?q=${encodeURIComponent(q)}&limit=8`);
        renderSuggestions(panel, data.items || []);
      } catch (err) {
        panel.innerHTML = `<div class="empty">${err.message}</div>`;
        panel.classList.add("show");
      }
    }, 260);
  });
  input.addEventListener("keydown", async (e) => {
    if (e.key === "Enter") {
      const first = panel.querySelector(".suggest-item");
      if (first) {
        hideAllSuggestPanels();
        await openMoviePage(Number(first.dataset.movieId));
      }
    }
    if (e.key === "Escape") hideAllSuggestPanels();
  });
  input.addEventListener("focus", () => {
    if (panel.innerHTML.trim()) panel.classList.add("show");
  });
}

async function loadGenres() {
  const chips = $("genreFilterChips");
  if (!chips) return;
  try {
    const data = await apiGet("/api/genres");
    state.genres = data.genres || [];
    renderGenreChips();
  } catch (err) {
    chips.innerHTML = `<div class="empty">Không tải được thể loại: ${err.message}</div>`;
  }
}

function renderGenreChips() {
  const chips = $("genreFilterChips");
  if (!chips) return;
  if (!state.genres.length) {
    chips.innerHTML = `<div class="empty">Không có dữ liệu thể loại.</div>`;
    return;
  }
  chips.innerHTML = state.genres.map(genre => {
    const active = state.selectedGenres.has(genre) ? " active" : "";
    const icon = GENRE_ICONS[genre] || "🎬";
    return `<button class="genre-filter-chip${active}" data-genre="${genre}" type="button">${icon} ${genre}</button>`;
  }).join("");

  chips.querySelectorAll(".genre-filter-chip").forEach(chip => {
    chip.addEventListener("click", () => toggleGenre(chip.dataset.genre));
  });
}

async function toggleGenre(genre) {
  if (!genre) return;
  if (state.selectedGenres.has(genre)) state.selectedGenres.delete(genre);
  else state.selectedGenres.add(genre);
  renderGenreChips();
  await loadGenreResults();
}

async function clearGenreFilter() {
  state.selectedGenres.clear();
  renderGenreChips();
  const section = $("genreResultsSection");
  if (section) section.style.display = "none";
}

async function loadGenreResults() {
  const selected = Array.from(state.selectedGenres);
  const section = $("genreResultsSection");
  const grid = $("genreResultsGrid");
  if (!section || !grid) return;

  if (!selected.length) {
    section.style.display = "none";
    return;
  }

  section.style.display = "block";
  $("genreResultsTitle").textContent = `Phim thuộc thể loại: ${selected.join(", ")}`;
  $("genreResultsCount").textContent = "Đang lọc...";
  grid.innerHTML = `<div class="loading">Đang tìm phim phù hợp...</div>`;

  try {
    const data = await apiPost("/api/recommend/genre", { genres: selected, limit: 12 });
    const items = data.items || [];
    $("genreResultsCount").textContent = `${items.length} phim`;
    renderGrid("genreResultsGrid", items);
    section.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    $("genreResultsCount").textContent = "Lỗi";
    grid.innerHTML = `<div class="empty">Không lọc được phim: ${err.message}</div>`;
  }
}

function bindEvents() {
  setupAutocomplete("globalSearch", "globalSuggest");

  $("refreshBtn").addEventListener("click", loadHome);
  const clearGenresBtn = $("clearGenresBtn");
  if (clearGenresBtn) clearGenresBtn.addEventListener("click", clearGenreFilter);
  $("backHomeBtn").addEventListener("click", () => {
    location.hash = "home";
    showHomePage();
  });

  document.querySelectorAll(".link-btn[data-scroll]").forEach(btn => {
    btn.addEventListener("click", () => document.querySelector(btn.dataset.scroll).scrollIntoView({ behavior: "smooth" }));
  });
  $("heroDetailBtn").addEventListener("click", () => {
    if (state.heroMovie) openMoviePage(state.heroMovie.movieId);
  });
  $("heroRecommendBtn").addEventListener("click", () => {
    if (state.heroMovie) openMoviePage(state.heroMovie.movieId);
  });

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".autocomplete-wrap")) hideAllSuggestPanels();
  });
  window.addEventListener("scroll", () => {
    document.body.classList.toggle("scrolled", window.scrollY > 20);
  });
  window.addEventListener("hashchange", handleRoute);
}

function handleRoute() {
  const hash = location.hash.replace(/^#/, "");
  const match = hash.match(/^movie\/(\d+)$/);
  if (match) {
    loadMovieDetail(Number(match[1]));
  } else {
    showHomePage(false);
  }
}

window.addEventListener("DOMContentLoaded", async () => {
  bindEvents();
  await Promise.allSettled([loadGenres(), loadHome()]);
  handleRoute();
});
