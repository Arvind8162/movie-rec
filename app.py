# app.py
import requests
import streamlit as st

# =============================
# CONFIG
# =============================
API_BASE = "http://127.0.0.1:8000"  # Change to "https://movie-rec-466x.onrender.com" for deployed
TMDB_IMG = "https://image.tmdb.org/t/p/w500"

st.set_page_config(page_title="Movie Recommender", page_icon="🎬", layout="wide")

# =============================
# STYLES
# =============================
st.markdown(
    """
<style>
.block-container { padding-top: 1rem; padding-bottom: 2rem; max-width: 1400px; }
.small-muted { color:#6b7280; font-size: 0.92rem; }
.movie-title { font-size: 0.9rem; line-height: 1.15rem; height: 2.3rem; overflow: hidden; }
.card { border: 1px solid rgba(0,0,0,0.08); border-radius: 16px; padding: 14px; background: rgba(255,255,255,0.7); }
.genre-header { color:#a855f7; font-size: 1.6rem; font-weight: 800; letter-spacing: 0.2px; margin-bottom: 0.5rem; }
.genre-stat { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white;
    border-radius: 12px; padding: 12px 16px; text-align: center; margin-bottom: 8px; }
.genre-stat h3 { margin: 0; font-size: 1.5rem; }
.genre-stat p { margin: 0; font-size: 0.8rem; opacity: 0.85; }
.page-info { text-align: center; color: #6b7280; font-size: 0.85rem; margin: 8px 0; }
</style>
""",
    unsafe_allow_html=True,
)

# =============================
# STATE + ROUTING
# =============================
if "view" not in st.session_state:
    st.session_state.view = "home"
if "selected_tmdb_id" not in st.session_state:
    st.session_state.selected_tmdb_id = None
if "selected_genre_id" not in st.session_state:
    st.session_state.selected_genre_id = None
if "genre_page" not in st.session_state:
    st.session_state.genre_page = 1
if "genre_sort" not in st.session_state:
    st.session_state.genre_sort = "popularity.desc"
if "selected_genre_ids" not in st.session_state:
    st.session_state.selected_genre_ids = []

qp_view = st.query_params.get("view")
qp_id = st.query_params.get("id")
if qp_view in ("home", "details", "genre", "multi_genre"):
    st.session_state.view = qp_view

if qp_id:
    try:
        qp_int = int(qp_id)
        if st.session_state.view == "details":
            st.session_state.selected_tmdb_id = qp_int
        elif st.session_state.view == "genre":
            st.session_state.selected_genre_id = qp_int
    except:
        pass


def goto_home():
    st.session_state.view = "home"
    st.query_params["view"] = "home"
    if "id" in st.query_params:
        del st.query_params["id"]
    st.rerun()


def goto_details(tmdb_id: int):
    st.session_state.view = "details"
    st.session_state.selected_tmdb_id = int(tmdb_id)
    st.query_params["view"] = "details"
    st.query_params["id"] = str(int(tmdb_id))
    st.rerun()


def goto_genre(genre_id: int):
    st.session_state.view = "genre"
    st.session_state.selected_genre_id = int(genre_id)
    st.session_state.genre_page = 1
    st.query_params["view"] = "genre"
    st.query_params["id"] = str(int(genre_id))
    st.rerun()


def goto_multi_genre(genre_ids: list):
    st.session_state.view = "multi_genre"
    st.session_state.selected_genre_ids = genre_ids
    st.session_state.genre_page = 1
    st.query_params["view"] = "multi_genre"
    if "id" in st.query_params:
        del st.query_params["id"]
    st.rerun()


# =============================
# API HELPERS
# =============================
@st.cache_data(ttl=30)
def api_get_json(path: str, params: dict | None = None):
    try:
        r = requests.get(f"{API_BASE}{path}", params=params, timeout=25)
        if r.status_code >= 400:
            return None, f"HTTP {r.status_code}: {r.text[:300]}"
        return r.json(), None
    except Exception as e:
        return None, f"Request failed: {e}"


@st.cache_data(ttl=3600)
def fetch_genres():
    data, err = api_get_json("/tmdb/genres")
    if err or not data:
        return [], err
    try:
        data_sorted = sorted(data, key=lambda g: (g.get("name") or "").lower())
    except Exception:
        data_sorted = data
    return data_sorted, None


@st.cache_data(ttl=600)
def fetch_genre_discover(genre_id: int, page: int = 1, sort_by: str = "popularity.desc",
                         year=None, vote_avg_gte=None, limit: int = 20):
    params = {"genre_id": genre_id, "page": page, "sort_by": sort_by, "limit": limit}
    if year:
        params["year"] = year
    if vote_avg_gte:
        params["vote_avg_gte"] = vote_avg_gte
    data, err = api_get_json("/discover/genre", params=params)
    return data, err


@st.cache_data(ttl=600)
def fetch_multi_genre_discover(genre_ids_str: str, page: int = 1,
                                sort_by: str = "popularity.desc", year=None,
                                vote_avg_gte=None, limit: int = 20):
    params = {"genre_ids": genre_ids_str, "page": page, "sort_by": sort_by, "limit": limit}
    if year:
        params["year"] = year
    if vote_avg_gte:
        params["vote_avg_gte"] = vote_avg_gte
    data, err = api_get_json("/discover/multi-genre", params=params)
    return data, err


@st.cache_data(ttl=3600)
def fetch_genre_stats(genre_id: int):
    data, err = api_get_json("/genre/stats", params={"genre_id": genre_id})
    return data, err


# =============================
# UI COMPONENTS
# =============================
GENRE_ICONS = {
    "Action": "💥", "Adventure": "🗺️", "Animation": "🎨", "Comedy": "😂",
    "Crime": "🔫", "Documentary": "📹", "Drama": "🎭", "Family": "👨‍👩‍👧‍👦",
    "Fantasy": "🧙", "History": "📜", "Horror": "👻", "Music": "🎵",
    "Mystery": "🔍", "Romance": "💕", "Science Fiction": "🚀", "TV Movie": "📺",
    "Thriller": "😱", "War": "⚔️", "Western": "🤠",
}

SORT_OPTIONS = {
    "🔥 Most Popular": "popularity.desc",
    "📉 Least Popular": "popularity.asc",
    "⭐ Highest Rated": "vote_average.desc",
    "📅 Newest First": "release_date.desc",
    "📅 Oldest First": "release_date.asc",
    "💰 Highest Revenue": "revenue.desc",
    "🔤 Title A-Z": "original_title.asc",
}


def render_genre_chips(genres, cols: int = 4, max_items: int = 20, key_prefix: str = "genre_chip"):
    if not genres:
        st.info("No genres available.")
        return
    display = genres[:max_items]
    rows = (len(display) + cols - 1) // cols
    idx = 0
    for r in range(rows):
        colset = st.columns(cols)
        for c in range(cols):
            if idx >= len(display):
                break
            g = display[idx]
            idx += 1
            genre_id = g.get("id")
            name = (g.get("name") or "").strip()
            if not name or genre_id is None:
                continue
            icon = GENRE_ICONS.get(name, "🎬")
            with colset[c]:
                if st.button(f"{icon} {name}", key=f"{key_prefix}_{r}_{c}_{genre_id}",
                             use_container_width=True):
                    goto_genre(int(genre_id))


def poster_grid(cards, cols=6, key_prefix="grid"):
    if not cards:
        st.info("No movies to show.")
        return
    rows = (len(cards) + cols - 1) // cols
    idx = 0
    for r in range(rows):
        colset = st.columns(cols)
        for c in range(cols):
            if idx >= len(cards):
                break
            m = cards[idx]
            idx += 1
            tmdb_id = m.get("tmdb_id")
            title = m.get("title", "Untitled")
            poster = m.get("poster_url")
            rating = m.get("vote_average")
            with colset[c]:
                if poster:
                    st.image(poster, use_column_width=True)
                else:
                    st.write("🖼️ No poster")
                if rating:
                    st.caption(f"⭐ {rating:.1f}")
                if st.button("Open", key=f"{key_prefix}_{r}_{c}_{idx}_{tmdb_id}"):
                    if tmdb_id:
                        goto_details(tmdb_id)
                st.markdown(f"<div class='movie-title'>{title}</div>", unsafe_allow_html=True)


def to_cards_from_tfidf_items(tfidf_items):
    cards = []
    for x in tfidf_items or []:
        tmdb = x.get("tmdb") or {}
        if tmdb.get("tmdb_id"):
            cards.append({
                "tmdb_id": tmdb["tmdb_id"],
                "title": tmdb.get("title") or x.get("title") or "Untitled",
                "poster_url": tmdb.get("poster_url"),
                "vote_average": tmdb.get("vote_average"),
            })
    return cards


def parse_tmdb_search_to_cards(data, keyword: str, limit: int = 24):
    keyword_l = keyword.strip().lower()
    if isinstance(data, dict) and "results" in data:
        raw = data.get("results") or []
        raw_items = []
        for m in raw:
            title = (m.get("title") or "").strip()
            tmdb_id = m.get("id")
            poster_path = m.get("poster_path")
            if not title or not tmdb_id:
                continue
            raw_items.append({
                "tmdb_id": int(tmdb_id), "title": title,
                "poster_url": f"{TMDB_IMG}{poster_path}" if poster_path else None,
                "release_date": m.get("release_date", ""),
                "vote_average": m.get("vote_average"),
            })
    elif isinstance(data, list):
        raw_items = []
        for m in data:
            tmdb_id = m.get("tmdb_id") or m.get("id")
            title = (m.get("title") or "").strip()
            poster_url = m.get("poster_url")
            if not title or not tmdb_id:
                continue
            raw_items.append({
                "tmdb_id": int(tmdb_id), "title": title, "poster_url": poster_url,
                "release_date": m.get("release_date", ""),
                "vote_average": m.get("vote_average"),
            })
    else:
        return [], []

    matched = [x for x in raw_items if keyword_l in x["title"].lower()]
    final_list = matched if matched else raw_items
    suggestions = []
    for x in final_list[:10]:
        year = (x.get("release_date") or "")[:4]
        label = f"{x['title']} ({year})" if year else x["title"]
        suggestions.append((label, x["tmdb_id"]))
    cards = [{"tmdb_id": x["tmdb_id"], "title": x["title"], "poster_url": x["poster_url"],
              "vote_average": x.get("vote_average")} for x in final_list[:limit]]
    return suggestions, cards


def render_pagination(current_page, total_pages, key_prefix="pag"):
    """Render pagination controls, returns new page number or None."""
    if total_pages <= 1:
        return None
    c1, c2, c3 = st.columns([1, 2, 1])
    new_page = None
    with c1:
        if current_page > 1:
            if st.button("◀ Previous", key=f"{key_prefix}_prev", use_container_width=True):
                new_page = current_page - 1
    with c2:
        st.markdown(f"<div class='page-info'>Page {current_page} of {total_pages}</div>",
                    unsafe_allow_html=True)
    with c3:
        if current_page < total_pages:
            if st.button("Next ▶", key=f"{key_prefix}_next", use_container_width=True):
                new_page = current_page + 1
    return new_page


# =============================
# SIDEBAR
# =============================
with st.sidebar:
    st.markdown("## 🎬 Menu")
    if st.button("🏠 Home"):
        goto_home()

    st.markdown("---")
    st.markdown("### 🏠 Home Feed")
    home_category = st.selectbox(
        "Category", ["trending", "popular", "top_rated", "now_playing", "upcoming"], index=0,
    )
    grid_cols = st.slider("Grid columns", 4, 8, 6)

    # Genre quick-nav in sidebar
    st.markdown("---")
    st.markdown("### 🎭 Quick Genre Nav")
    genres_sidebar, _ = fetch_genres()
    if genres_sidebar:
        genre_names = [g["name"] for g in genres_sidebar]
        selected_genre_name = st.selectbox("Jump to genre", ["-- Select --"] + genre_names,
                                           key="sidebar_genre_select")
        if selected_genre_name != "-- Select --":
            for g in genres_sidebar:
                if g["name"] == selected_genre_name:
                    goto_genre(g["id"])

    # Multi-genre filter
    st.markdown("---")
    st.markdown("### 🔀 Multi-Genre Filter")
    if genres_sidebar:
        multi_selected = st.multiselect("Combine genres", genre_names, key="multi_genre_select")
        if st.button("🔍 Search Combined", key="multi_genre_go", use_container_width=True):
            if multi_selected:
                ids = [g["id"] for g in genres_sidebar if g["name"] in multi_selected]
                if ids:
                    goto_multi_genre(ids)

# =============================
# HEADER
# =============================
st.title("🎬 Movie Recommender")
st.markdown(
    "<div class='small-muted'>Search movies, explore genres, get AI-powered recommendations</div>",
    unsafe_allow_html=True,
)
st.divider()

# ==========================================================
# VIEW: HOME
# ==========================================================
if st.session_state.view == "home":
    typed = st.text_input("Search by movie title (keyword)", placeholder="Type: avenger, batman, love...")
    st.divider()

    if typed.strip():
        if len(typed.strip()) < 2:
            st.caption("Type at least 2 characters for suggestions.")
        else:
            data, err = api_get_json("/tmdb/search", params={"query": typed.strip()})
            if err or data is None:
                st.error(f"Search failed: {err}")
            else:
                suggestions, cards = parse_tmdb_search_to_cards(data, typed.strip(), limit=24)
                if suggestions:
                    labels = ["-- Select a movie --"] + [s[0] for s in suggestions]
                    selected = st.selectbox("Suggestions", labels, index=0)
                    if selected != "-- Select a movie --":
                        label_to_id = {s[0]: s[1] for s in suggestions}
                        goto_details(label_to_id[selected])
                else:
                    st.info("No suggestions found. Try another keyword.")
                st.markdown("### Results")
                poster_grid(cards, cols=grid_cols, key_prefix="search_results")
        st.stop()

    # HOME FEED
    st.markdown(f"### 🏠 Home — {home_category.replace('_',' ').title()}")
    home_cards, err = api_get_json("/home", params={"category": home_category, "limit": 24})
    if err or not home_cards:
        st.error(f"Home feed failed: {err or 'Unknown error'}")
        st.stop()
    poster_grid(home_cards, cols=grid_cols, key_prefix="home_feed")

    # GENRE SECTION
    st.markdown("---")
    st.markdown("<div class='genre-header'>🎭 EXPLORE BY GENRE</div>", unsafe_allow_html=True)
    st.caption("Click any genre to discover movies in that category")

    genres, _err = fetch_genres()
    render_genre_chips(genres, cols=4, max_items=20, key_prefix="home_genres")

# ==========================================================
# VIEW: GENRE (Single genre — full discover page)
# ==========================================================
elif st.session_state.view == "genre":
    genre_id = st.session_state.selected_genre_id
    if not genre_id:
        st.warning("No genre selected.")
        if st.button("← Back to Home"):
            goto_home()
        st.stop()

    # Top bar
    a, b = st.columns([3, 1])
    with a:
        st.markdown("### 🎭 Genre Explorer")
    with b:
        if st.button("← Back to Home"):
            goto_home()

    # Filters row
    f1, f2, f3 = st.columns([2, 1, 1])
    with f1:
        sort_label = st.selectbox("Sort by", list(SORT_OPTIONS.keys()), index=0, key="genre_sort_sel")
        sort_val = SORT_OPTIONS[sort_label]
    with f2:
        year_filter = st.number_input("Year (optional)", min_value=1900, max_value=2030,
                                       value=None, step=1, key="genre_year_filter",
                                       placeholder="Any year")
    with f3:
        rating_filter = st.number_input("Min Rating", min_value=0.0, max_value=10.0,
                                         value=None, step=0.5, key="genre_rating_filter",
                                         placeholder="Any")

    # Genre stats
    stats, _ = fetch_genre_stats(genre_id)
    if stats:
        s1, s2, s3, s4 = st.columns(4)
        with s1:
            st.markdown(f"<div class='genre-stat'><h3>{stats.get('total_movies', 'N/A'):,}</h3>"
                        f"<p>Total Movies</p></div>", unsafe_allow_html=True)
        with s2:
            st.markdown(f"<div class='genre-stat'><h3>⭐ {stats.get('avg_rating', 'N/A')}</h3>"
                        f"<p>Avg Rating</p></div>", unsafe_allow_html=True)
        with s3:
            st.markdown(f"<div class='genre-stat'><h3>{stats.get('top_year', 'N/A')}</h3>"
                        f"<p>Top Year</p></div>", unsafe_allow_html=True)
        with s4:
            st.markdown(f"<div class='genre-stat'><h3>{stats.get('year_range', 'N/A')}</h3>"
                        f"<p>Year Range</p></div>", unsafe_allow_html=True)

    # Fetch movies
    page = st.session_state.genre_page
    data, err = fetch_genre_discover(genre_id, page=page, sort_by=sort_val,
                                      year=year_filter, vote_avg_gte=rating_filter)
    if err:
        st.error(f"Genre load failed: {err}")
    elif data:
        genre_name = data.get("genre", {}).get("name", f"Genre {genre_id}")
        total_results = data.get("total_results", 0)
        total_pages = data.get("total_pages", 1)

        icon = GENRE_ICONS.get(genre_name, "🎬")
        st.markdown(f"#### {icon} {genre_name} — {total_results:,} movies found")

        movies = data.get("movies", [])
        poster_grid(movies, cols=grid_cols, key_prefix="genre_feed")

        # Pagination
        new_page = render_pagination(page, total_pages, key_prefix="genre_pag")
        if new_page is not None:
            st.session_state.genre_page = new_page
            st.rerun()

# ==========================================================
# VIEW: MULTI-GENRE
# ==========================================================
elif st.session_state.view == "multi_genre":
    genre_ids = st.session_state.selected_genre_ids
    if not genre_ids:
        st.warning("No genres selected.")
        if st.button("← Back to Home"):
            goto_home()
        st.stop()

    a, b = st.columns([3, 1])
    with a:
        st.markdown("### 🔀 Multi-Genre Explorer")
    with b:
        if st.button("← Back to Home"):
            goto_home()

    # Filters
    f1, f2, f3 = st.columns([2, 1, 1])
    with f1:
        sort_label = st.selectbox("Sort by", list(SORT_OPTIONS.keys()), index=0, key="mg_sort")
        sort_val = SORT_OPTIONS[sort_label]
    with f2:
        year_filter = st.number_input("Year", min_value=1900, max_value=2030,
                                       value=None, step=1, key="mg_year", placeholder="Any")
    with f3:
        rating_filter = st.number_input("Min Rating", min_value=0.0, max_value=10.0,
                                         value=None, step=0.5, key="mg_rating", placeholder="Any")

    genre_ids_str = ",".join(str(g) for g in genre_ids)
    page = st.session_state.genre_page
    data, err = fetch_multi_genre_discover(genre_ids_str, page=page, sort_by=sort_val,
                                            year=year_filter, vote_avg_gte=rating_filter)
    if err:
        st.error(f"Multi-genre load failed: {err}")
    elif data:
        names = data.get("genre_names", [])
        total = data.get("total_results", 0)
        total_pages = data.get("total_pages", 1)

        icons = [GENRE_ICONS.get(n, "🎬") for n in names]
        label = " + ".join(f"{ic} {n}" for ic, n in zip(icons, names))
        st.markdown(f"#### {label} — {total:,} movies")

        movies = data.get("movies", [])
        poster_grid(movies, cols=grid_cols, key_prefix="mg_feed")

        new_page = render_pagination(page, total_pages, key_prefix="mg_pag")
        if new_page is not None:
            st.session_state.genre_page = new_page
            st.rerun()

# ==========================================================
# VIEW: DETAILS
# ==========================================================
elif st.session_state.view == "details":
    tmdb_id = st.session_state.selected_tmdb_id
    if not tmdb_id:
        st.warning("No movie selected.")
        if st.button("← Back to Home"):
            goto_home()
        st.stop()

    a, b = st.columns([3, 1])
    with a:
        st.markdown("### 📄 Movie Details")
    with b:
        if st.button("← Back to Home"):
            goto_home()

    data, err = api_get_json(f"/movie/id/{tmdb_id}")
    if err or not data:
        st.error(f"Could not load details: {err or 'Unknown error'}")
        st.stop()

    left, right = st.columns([1, 2.4], gap="large")

    with left:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        if data.get("poster_url"):
            st.image(data["poster_url"], use_column_width=True)
        else:
            st.write("🖼️ No poster")
        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown("<div class='card'>", unsafe_allow_html=True)
        st.markdown(f"## {data.get('title','')}")

        if data.get("tagline"):
            st.markdown(f"*{data['tagline']}*")

        release = data.get("release_date") or "-"
        genres_list = data.get("genres", [])
        genres_str = ", ".join([g["name"] for g in genres_list]) or "-"
        rating = data.get("vote_average")
        runtime = data.get("runtime")

        info_parts = [f"📅 {release}"]
        if runtime:
            info_parts.append(f"⏱️ {runtime} min")
        if rating:
            info_parts.append(f"⭐ {rating:.1f}")
        st.markdown(" · ".join(info_parts))

        # Clickable genre chips
        if genres_list:
            gcols = st.columns(min(len(genres_list), 5))
            for i, g in enumerate(genres_list[:5]):
                icon = GENRE_ICONS.get(g["name"], "🎬")
                with gcols[i]:
                    if st.button(f"{icon} {g['name']}", key=f"detail_genre_{g['id']}",
                                 use_container_width=True):
                        goto_genre(g["id"])

        st.markdown("---")
        st.markdown("### Overview")
        st.write(data.get("overview") or "No overview available.")
        st.markdown("</div>", unsafe_allow_html=True)

    if data.get("backdrop_url"):
        st.markdown("#### Backdrop")
        st.image(data["backdrop_url"], use_column_width=True)

    st.divider()
    st.markdown("### ✅ Recommendations")

    title = (data.get("title") or "").strip()
    if title:
        bundle, err2 = api_get_json(
            "/movie/search", params={"query": title, "tfidf_top_n": 12, "genre_limit": 12},
        )
        if not err2 and bundle:
            st.markdown("#### 🔎 Similar Movies (TF-IDF)")
            poster_grid(to_cards_from_tfidf_items(bundle.get("tfidf_recommendations")),
                        cols=grid_cols, key_prefix="details_tfidf")

            st.markdown("#### 🎭 More Like This (Genre)")
            poster_grid(bundle.get("genre_recommendations", []),
                        cols=grid_cols, key_prefix="details_genre")
        else:
            st.info("Showing Genre recommendations (fallback).")
            genre_only, err3 = api_get_json("/recommend/genre", params={"tmdb_id": tmdb_id, "limit": 18})
            if not err3 and genre_only:
                poster_grid(genre_only, cols=grid_cols, key_prefix="details_genre_fallback")
            else:
                st.warning("No recommendations available right now.")
    else:
        st.warning("No title available to compute recommendations.")
