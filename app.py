# app.py
import requests
import streamlit as st
import os
import json

MY_LIST_FILE = "my_list.json"

def load_my_list():
    if os.path.exists(MY_LIST_FILE):
        try:
            with open(MY_LIST_FILE, "r") as f:
                return json.load(f)
        except:
            return []
    return []

def save_my_list(lst):
    with open(MY_LIST_FILE, "w") as f:
        json.dump(lst, f)

# =============================
# CONFIG
# =============================
API_BASE = "http://127.0.0.1:8000"  # Change to "https://movie-rec-vt3y.onrender.com" for deployed
TMDB_IMG = "https://image.tmdb.org/t/p/w500"
TMDB_IMG_ORIGINAL = "https://image.tmdb.org/t/p/original"

st.set_page_config(page_title="StreamFlix", page_icon="🍿", layout="wide", initial_sidebar_state="collapsed")

# =============================
# STYLES (Netflix/Prime Clone UI)
# =============================
st.markdown(
    """
<style>
/* Hide standard Streamlit header and footer */
#MainMenu {visibility: hidden;}
header {visibility: hidden !important;}
footer {visibility: hidden;}
.block-container { padding: 0 !important; max-width: 100% !important; overflow-x: hidden; }

/* Dark Theme overrides */
.stApp { background-color: #141414; color: #e5e5e5; font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; }
div[data-testid="stSidebar"] { background-color: #000000; border-right: 1px solid #333; }

/* Top Navbar */
.netflix-nav {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 20px 4%;
    background: linear-gradient(to bottom, rgba(0,0,0,0.9) 0%, rgba(20,20,20,0) 100%);
    position: sticky;
    top: 0;
    z-index: 100;
}
.netflix-logo { color: #e50914; font-size: 2rem; font-weight: 900; letter-spacing: 1px; text-decoration: none; }
.nav-links { display: flex; gap: 20px; align-items: center; }
.nav-links a { color: #e5e5e5; text-decoration: none; font-weight: bold; transition: color 0.3s; cursor: pointer; }
.nav-links a:hover { color: #b3b3b3; }

/* Netflix Row */
.netflix-row-container { margin-bottom: 40px; }
.netflix-row-title { font-size: 1.4rem; font-weight: bold; color: #fff; margin-bottom: 10px; padding-left: 4%; }
.netflix-row {
    display: flex;
    overflow-x: auto;
    gap: 8px;
    padding: 10px 4% 20px 4%;
    scroll-behavior: smooth;
}
.netflix-row::-webkit-scrollbar { display: none; }
.netflix-card {
    flex: 0 0 auto;
    width: 160px;
    transition: transform 0.3s ease;
    cursor: pointer;
    border-radius: 4px;
    position: relative;
}
.netflix-card:hover { transform: scale(1.08); z-index: 10; }
.netflix-card img { width: 100%; height: 240px; object-fit: cover; border-radius: 4px; }
.netflix-card .rating {
    position: absolute; bottom: 5px; right: 5px;
    background: rgba(0,0,0,0.8); color: #fff; padding: 2px 6px; font-size: 0.8rem; border-radius: 4px; font-weight: bold;
}

/* Netflix Grid (for Search/Genre pages) */
.netflix-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 15px;
    padding: 20px 4%;
}

/* Hero Banner */
.hero-banner {
    position: relative; width: 100%; height: 75vh;
    background-size: cover; background-position: center top;
    margin-bottom: 20px; display: flex; align-items: flex-end;
}
.hero-overlay {
    background: linear-gradient(to top, #141414 0%, rgba(20,20,20,0.4) 50%, rgba(0,0,0,0.8) 100%);
    position: absolute; top: 0; left: 0; right: 0; bottom: 0;
}
.hero-content { position: relative; z-index: 2; padding: 0 4% 80px 4%; width: 55%; }
.hero-title { font-size: 4rem; font-weight: 900; color: #fff; text-shadow: 2px 2px 4px rgba(0,0,0,0.5); margin-bottom: 15px; line-height: 1.1; }
.hero-meta { color: #a3a3a3; font-weight: bold; font-size: 1.1rem; margin-bottom: 15px; display: flex; gap: 15px; align-items: center; }
.meta-match { color: #46d369; }
.hero-overview { font-size: 1.2rem; color: #fff; text-shadow: 1px 1px 2px rgba(0,0,0,0.5); margin-bottom: 25px; line-height: 1.4; display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }
.netflix-btn { background-color: #fff; color: #000 !important; padding: 10px 28px; border-radius: 4px; font-weight: bold; font-size: 1.1rem; text-decoration: none; display: inline-flex; align-items: center; gap: 10px; transition: background 0.2s; }
.netflix-btn:hover { background-color: rgba(255,255,255,0.7); }
.secondary-btn { background-color: rgba(109, 109, 110, 0.7); color: white !important; padding: 10px 28px; border-radius: 4px; font-weight: bold; font-size: 1.1rem; text-decoration: none; display: inline-flex; align-items: center; gap: 10px; margin-left: 15px; transition: background 0.2s; }
.secondary-btn:hover { background-color: rgba(109, 109, 110, 0.4); }

/* Genre Tags */
.genre-tag {
    background-color: rgba(51,51,51,0.6); color: white; border: 1px solid rgba(255,255,255,0.2);
    padding: 6px 16px; border-radius: 20px; text-decoration: none; font-size: 0.9rem; transition: all 0.2s;
}
.genre-tag:hover { background-color: white; color: black; }
.genre-tags-container { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 20px; }

/* Streamlit Button Overrides (Netflix style) */
div.stButton > button {
    background-color: #2a2a2a !important;
    color: white !important;
    border: 1px solid #444 !important;
    font-weight: bold !important;
    padding: 10px 24px !important;
    transition: all 0.2s !important;
}
div.stButton > button:hover {
    background-color: #e50914 !important;
    border-color: #e50914 !important;
}

/* Content padding for standard Streamlit elements */
.content-pad { padding: 0 4%; }
/* Genre Home Card */
.genre-home-card {
    background: linear-gradient(135deg, #2a2a2a 0%, #1a1a1a 100%);
    border: 1px solid #333;
    padding: 30px 20px;
    border-radius: 6px;
    text-align: center;
    color: white;
    text-decoration: none;
    font-size: 1.3rem;
    font-weight: bold;
    transition: transform 0.2s, background 0.2s;
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 100px;
}
.genre-home-card:hover {
    transform: scale(1.05);
    background: linear-gradient(135deg, #e50914 0%, #b80710 100%);
    color: white;
}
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
if "search_query" not in st.session_state:
    st.session_state.search_query = ""
if "genre_page" not in st.session_state:
    st.session_state.genre_page = 1
if "my_list" not in st.session_state:
    st.session_state.my_list = load_my_list()
if "feed_pages" not in st.session_state:
    st.session_state.feed_pages = {"trending": 1, "popular": 1, "top_rated": 1, "upcoming": 1}

# Handle query params gracefully for routing
qp_view = st.query_params.get("view")
qp_id = st.query_params.get("id")

if qp_view == "action_mylist" and qp_id:
    tmdb_id = int(qp_id)
    current_list = list(st.session_state.my_list)
    if tmdb_id not in current_list:
        current_list.append(tmdb_id)
        st.toast("Added to My List!", icon="✅")
    else:
        current_list.remove(tmdb_id)
        st.toast("Removed from My List", icon="❌")
    
    st.session_state.my_list = current_list
    save_my_list(current_list)
    st.session_state.view = "details"
    st.session_state.selected_tmdb_id = tmdb_id
    st.query_params["view"] = "details"
    st.rerun()
    
elif qp_view == "action_play" and qp_id:
    tmdb_id = int(qp_id)
    st.toast("Playing movie... (Demo)", icon="▶️")
    st.session_state.view = "details"
    st.session_state.selected_tmdb_id = tmdb_id
    st.query_params["view"] = "details"
    st.rerun()

elif qp_view in ("home", "details", "genre", "genres_home", "my_list"):
    st.session_state.view = qp_view
if qp_id:
    try:
        qp_int = int(qp_id)
        if st.session_state.view == "details":
            st.session_state.selected_tmdb_id = qp_int
        elif st.session_state.view == "genre":
            if st.session_state.selected_genre_id != qp_int:
                st.session_state.genre_page = 1
            st.session_state.selected_genre_id = qp_int
    except:
        pass


def navigate_to(view, id=None):
    st.session_state.view = view
    st.query_params["view"] = view
    if id:
        if view == "details":
            st.session_state.selected_tmdb_id = id
        elif view == "genre":
            if st.session_state.selected_genre_id != id:
                st.session_state.genre_page = 1
            st.session_state.selected_genre_id = id
        st.query_params["id"] = str(id)
    else:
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
    return sorted(data, key=lambda g: (g.get("name") or "").lower()), None


# =============================
# UI RENDERERS
# =============================
def render_navbar():
    html = """
    <div class='netflix-nav'>
        <a href='?view=home' class='netflix-logo' target='_self'>STREAMFLIX</a>
        <div class='nav-links'>
            <a href='?view=home' target='_self'>Home</a>
            <a href='?view=genres_home' target='_self'>Genres</a>
            <a href='?view=home' target='_self'>Movies</a>
            <a href='?view=home' target='_self'>New & Popular</a>
            <a href='?view=my_list' target='_self'>My List</a>
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def render_netflix_row(title, cards, category=None):
    if not cards:
        return
    st.markdown("<div class='netflix-row-container'>", unsafe_allow_html=True)
    
    if category:
        col1, col2, col3, col4, col5 = st.columns([7, 0.5, 1, 1, 0.5])
        with col1:
            st.markdown(f"<div class='netflix-row-title'>{title}</div>", unsafe_allow_html=True)
        with col3:
            if st.button("◀", key=f"prev_{category}", use_container_width=True):
                st.session_state.feed_pages[category] = max(1, st.session_state.feed_pages[category] - 1)
                st.rerun()
        with col4:
            if st.button("▶", key=f"next_{category}", use_container_width=True):
                st.session_state.feed_pages[category] += 1
                st.rerun()
    else:
        st.markdown(f"<div class='netflix-row-title'>{title}</div>", unsafe_allow_html=True)

    html = "<div class='netflix-row'>"
    for m in cards:
        tmdb_id = m.get("tmdb_id")
        poster = m.get("poster_url") or "https://via.placeholder.com/160x240.png?text=No+Poster"
        rating = m.get("vote_average")
        rating_html = f"<div class='rating'>⭐ {rating:.1f}</div>" if rating and rating > 0 else ""
        title_attr = m.get("title", "").replace('"', '&quot;')
        html += f"<a class='netflix-card' target='_self' href='?view=details&id={tmdb_id}' title='{title_attr}'><img src='{poster}' loading='lazy' />{rating_html}</a>"
    html += "</div></div>"
    st.markdown(html, unsafe_allow_html=True)


def render_netflix_grid(cards):
    if not cards:
        st.markdown("<div class='content-pad'><p>No movies found.</p></div>", unsafe_allow_html=True)
        return
    html = "<div class='netflix-grid'>"
    for m in cards:
        tmdb_id = m.get("tmdb_id")
        poster = m.get("poster_url") or "https://via.placeholder.com/160x240.png?text=No+Poster"
        rating = m.get("vote_average")
        rating_html = f"<div class='rating'>⭐ {rating:.1f}</div>" if rating and rating > 0 else ""
        title_attr = m.get("title", "").replace('"', '&quot;')
        html += f"<a class='netflix-card' target='_self' href='?view=details&id={tmdb_id}' title='{title_attr}'><img src='{poster}' loading='lazy' />{rating_html}</a>"
    html += "</div>"
    st.markdown(html, unsafe_allow_html=True)


def to_cards_from_tfidf(tfidf_items):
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


# ==========================================================
# MAIN ROUTING
# ==========================================================
render_navbar()

if st.session_state.view == "home":
    # --- HERO BANNER (Featured Trending) ---
    featured, _ = api_get_json("/home", params={"category": "trending", "limit": 1})
    if featured and len(featured) > 0:
        f_movie = featured[0]
        # Fetch details to get backdrop
        f_details, _ = api_get_json(f"/movie/id/{f_movie['tmdb_id']}")
        if f_details:
            backdrop = f_details.get("backdrop_url") or f_details.get("poster_url")
            hero_html = f"""
            <div class='hero-banner' style="background-image: url('{backdrop}');">
                <div class='hero-overlay'></div>
                <div class='hero-content'>
                    <div class='hero-title'>{f_details.get('title','')}</div>
                    <div class='hero-meta'>
                        <span class='meta-match'>98% Match</span>
                        <span>{f_details.get('release_date','')[:4]}</span>
                        <span>⭐ {f_details.get('vote_average', 0):.1f}</span>
                    </div>
                    <div class='hero-overview'>{f_details.get('overview','')}</div>
                    <a href='?view=action_play&id={f_details["tmdb_id"]}' target='_self' class='netflix-btn'>▶ Play</a>
                    <a href='?view=details&id={f_details["tmdb_id"]}' target='_self' class='secondary-btn'>ℹ More Info</a>
                </div>
            </div>
            """
            st.markdown(hero_html, unsafe_allow_html=True)

    # --- SEARCH BAR ---
    st.markdown("<div class='content-pad'>", unsafe_allow_html=True)
    typed = st.text_input("🔍 Search movies, titles, genres...", value=st.session_state.search_query, placeholder="E.g., Inception, Batman, Interstellar...")
    st.markdown("</div>", unsafe_allow_html=True)
    
    if typed.strip() and typed != st.session_state.search_query:
        st.session_state.search_query = typed
        st.rerun()

    # --- SEARCH RESULTS OR HOME FEEDS ---
    if st.session_state.search_query:
        query = st.session_state.search_query
        st.markdown(f"<div class='content-pad'><h3>Search Results for '{query}'</h3></div>", unsafe_allow_html=True)
        data, err = api_get_json("/tmdb/search", params={"query": query})
        if data and "results" in data:
            cards = []
            for m in data["results"][:24]:
                if m.get("id") and m.get("poster_path"):
                    cards.append({
                        "tmdb_id": int(m["id"]), "title": m.get("title"),
                        "poster_url": f"{TMDB_IMG}{m['poster_path']}", "vote_average": m.get("vote_average")
                    })
            render_netflix_grid(cards)
    else:
        # Feeds
        trending, _ = api_get_json("/home", params={"category": "trending", "limit": 20, "page": st.session_state.feed_pages["trending"]})
        render_netflix_row("Trending Now", trending, "trending")

        popular, _ = api_get_json("/home", params={"category": "popular", "limit": 20, "page": st.session_state.feed_pages["popular"]})
        render_netflix_row("Popular on StreamFlix", popular, "popular")

        top_rated, _ = api_get_json("/home", params={"category": "top_rated", "limit": 20, "page": st.session_state.feed_pages["top_rated"]})
        render_netflix_row("Critically Acclaimed", top_rated, "top_rated")

        upcoming, _ = api_get_json("/home", params={"category": "upcoming", "limit": 20, "page": st.session_state.feed_pages["upcoming"]})
        render_netflix_row("Upcoming Releases", upcoming, "upcoming")


# ==========================================================
# VIEW: DETAILS
# ==========================================================
elif st.session_state.view == "details":
    tmdb_id = st.session_state.selected_tmdb_id
    if not tmdb_id:
        navigate_to("home")
        st.stop()

    data, err = api_get_json(f"/movie/id/{tmdb_id}")
    if err or not data:
        st.error("Movie not found.")
        st.stop()

    # --- HERO BANNER ---
    backdrop = data.get("backdrop_url") or data.get("poster_url")
    genres = data.get("genres", [])
    genre_tags = "".join([f"<a href='?view=genre&id={g['id']}' target='_self' class='genre-tag'>{g['name']}</a>" for g in genres])
    
    in_list = tmdb_id in st.session_state.my_list
    list_text = "- Remove from List" if in_list else "+ My List"

    hero_html = f"""
    <div class='hero-banner' style="background-image: url('{backdrop}');">
        <div class='hero-overlay'></div>
        <div class='hero-content'>
            <div class='hero-title'>{data.get('title','')}</div>
            <div class='hero-meta'>
                <span class='meta-match'>99% Match</span>
                <span>{data.get('release_date','')[:4]}</span>
                <span>⭐ {data.get('vote_average', 0):.1f}</span>
                <span>{data.get('runtime', 0)} min</span>
            </div>
            <div class='genre-tags-container'>{genre_tags}</div>
            <div class='hero-overview'>{data.get('overview','')}</div>
            <a href='?view=action_play&id={tmdb_id}' target='_self' class='netflix-btn'>▶ Play</a>
            <a href='?view=action_mylist&id={tmdb_id}' target='_self' class='secondary-btn'>{list_text}</a>
        </div>
    </div>
    """
    st.markdown(hero_html, unsafe_allow_html=True)

    # --- RECOMMENDATIONS ---
    title = (data.get("title") or "").strip()
    if title:
        bundle, err2 = api_get_json("/movie/search", params={"query": title, "tfidf_top_n": 15, "genre_limit": 15})
        if not err2 and bundle:
            tfidf_cards = to_cards_from_tfidf(bundle.get("tfidf_recommendations"))
            render_netflix_row("More Like This (AI Matches)", tfidf_cards)

            genre_cards = bundle.get("genre_recommendations", [])
            render_netflix_row("Similar Titles (Genre)", genre_cards)
        else:
            genre_only, err3 = api_get_json("/recommend/genre", params={"tmdb_id": tmdb_id, "limit": 20})
            if genre_only:
                render_netflix_row("More Like This", genre_only)


# ==========================================================
# VIEW: GENRES HOME
# ==========================================================
elif st.session_state.view == "genres_home":
    st.markdown("<div class='content-pad' style='margin-top: 40px;'><h1 style='font-weight: 900; font-size: 3rem;'>Explore Genres</h1></div>", unsafe_allow_html=True)
    genres, err = fetch_genres()
    if err:
        st.error("Failed to load genres")
    elif genres:
        html = "<div class='netflix-grid' style='grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));'>"
        for g in genres:
            html += f"<a href='?view=genre&id={g['id']}' class='genre-home-card'>{g['name']}</a>"
        html += "</div>"
        st.markdown(html, unsafe_allow_html=True)

# ==========================================================
# VIEW: GENRE DISCOVER
# ==========================================================
elif st.session_state.view == "genre":
    genre_id = st.session_state.selected_genre_id
    if not genre_id:
        navigate_to("home")
        st.stop()

    page = st.session_state.genre_page
    data, err = api_get_json("/discover/genre", params={"genre_id": genre_id, "limit": 40, "page": page})
    if err or not data:
        st.error("Failed to load genre.")
    else:
        genre_name = data.get("genre", {}).get("name", "Genre")
        total = data.get("total_results", 0)
        total_pages = data.get("total_pages", 1)
        st.markdown(f"""
        <div class='content-pad' style='margin-top: 40px; display: flex; align-items: baseline; justify-content: space-between;'>
            <div style='display: flex; align-items: baseline; gap: 20px;'>
                <h1 style='font-weight: 900; font-size: 3rem;'>{genre_name} Movies</h1>
                <span style='color: #a3a3a3; font-size: 1.2rem; font-weight: bold;'>{total:,} titles</span>
            </div>
            <div style='color: #a3a3a3; font-size: 1.1rem; font-weight: bold;'>Page {page} of {total_pages}</div>
        </div>
        """, unsafe_allow_html=True)
        
        render_netflix_grid(data.get("movies", []))

        # Pagination Buttons
        if total_pages > 1:
            st.markdown("<div class='content-pad' style='margin-top: 20px; margin-bottom: 60px;'>", unsafe_allow_html=True)
            col1, col2, col3, col4 = st.columns([1.5, 1.5, 5, 2])
            with col1:
                if page > 1:
                    if st.button("◀ Previous Page", use_container_width=True):
                        st.session_state.genre_page = page - 1
                        st.rerun()
            with col2:
                if page < total_pages:
                    if st.button("Next Page ▶", use_container_width=True):
                        st.session_state.genre_page = page + 1
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

# ==========================================================
# VIEW: MY LIST
# ==========================================================
elif st.session_state.view == "my_list":
    st.markdown("<div class='content-pad' style='margin-top: 40px;'><h1 style='font-weight: 900; font-size: 3rem;'>My List</h1></div>", unsafe_allow_html=True)
    if not st.session_state.my_list:
        st.markdown("<div class='content-pad'><p>Your list is empty. Explore and add some movies!</p></div>", unsafe_allow_html=True)
    else:
        cards = []
        for mid in st.session_state.my_list:
            data, _ = api_get_json(f"/movie/id/{mid}")
            if data:
                cards.append({
                    "tmdb_id": data.get("tmdb_id"), "title": data.get("title"),
                    "poster_url": data.get("poster_url"), "vote_average": data.get("vote_average")
                })
        render_netflix_grid(cards)

