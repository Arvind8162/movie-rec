# main.py
import os
import pickle
from typing import Optional, List, Dict, Any, Tuple

import numpy as np
import pandas as pd
import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv


# =========================
# ENV
# =========================
load_dotenv()
TMDB_API_KEY = os.getenv("TMDB_API_KEY")

TMDB_BASE = "https://api.themoviedb.org/3"
TMDB_IMG_500 = "https://image.tmdb.org/t/p/w500"

if not TMDB_API_KEY:
    # Don't crash import-time in production if you prefer; but for you better fail early:
    raise RuntimeError("TMDB_API_KEY missing. Put it in .env as TMDB_API_KEY=xxxx")


# =========================
# FASTAPI APP
# =========================
app = FastAPI(title="Movie Recommender API", version="4.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # for local streamlit
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================
# PICKLE GLOBALS
# =========================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DF_PATH = os.path.join(BASE_DIR, "df.pkl")
INDICES_PATH = os.path.join(BASE_DIR, "indices.pkl")
TFIDF_MATRIX_PATH = os.path.join(BASE_DIR, "tfidf_matrix.pkl")
TFIDF_PATH = os.path.join(BASE_DIR, "tfidf.pkl")

df: Optional[pd.DataFrame] = None
indices_obj: Any = None
tfidf_matrix: Any = None
tfidf_obj: Any = None

TITLE_TO_IDX: Optional[Dict[str, int]] = None


# =========================
# MODELS
# =========================
class TMDBMovieCard(BaseModel):
    tmdb_id: int
    title: str
    poster_url: Optional[str] = None
    release_date: Optional[str] = None
    vote_average: Optional[float] = None
    genre_ids: Optional[List[int]] = None


class TMDBMovieDetails(BaseModel):
    tmdb_id: int
    title: str
    overview: Optional[str] = None
    release_date: Optional[str] = None
    poster_url: Optional[str] = None
    backdrop_url: Optional[str] = None
    genres: List[dict] = []
    runtime: Optional[int] = None
    vote_average: Optional[float] = None
    vote_count: Optional[int] = None
    tagline: Optional[str] = None


class TFIDFRecItem(BaseModel):
    title: str
    score: float
    tmdb: Optional[TMDBMovieCard] = None


class SearchBundleResponse(BaseModel):
    query: str
    movie_details: TMDBMovieDetails
    tfidf_recommendations: List[TFIDFRecItem]
    genre_recommendations: List[TMDBMovieCard]


class TMDBGenre(BaseModel):
    id: int
    name: str


class GenreDiscoverResponse(BaseModel):
    """Paginated genre discover response"""
    genre: TMDBGenre
    movies: List[TMDBMovieCard]
    page: int
    total_pages: int
    total_results: int
    sort_by: str


class MultiGenreDiscoverResponse(BaseModel):
    """Multi-genre discover response"""
    genre_ids: List[int]
    genre_names: List[str]
    movies: List[TMDBMovieCard]
    page: int
    total_pages: int
    total_results: int
    sort_by: str


# =========================
# UTILS
# =========================
def _norm_title(t: str) -> str:
    return str(t).strip().lower()


def make_img_url(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    return f"{TMDB_IMG_500}{path}"


async def tmdb_get(path: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Safe TMDB GET with fallback strategies:
    - Tries direct TMDB first (quick timeout)
    - Falls back to TMDB via custom proxy base if TMDB_PROXY is set
    - Uses transport with IPv4-only to avoid IPv6 block issues
    """
    q = dict(params)
    q["api_key"] = TMDB_API_KEY

    # If TMDB_PROXY env is set, use it as the ONLY base URL (skip direct)
    tmdb_proxy = os.getenv("TMDB_PROXY", "").strip()
    if tmdb_proxy:
        bases = [tmdb_proxy.rstrip("/")]
    else:
        bases = [TMDB_BASE]

    last_error = None
    for base in bases:
        url = f"{base}{path}"
        try:
            # Force IPv4 via local_address to avoid IPv6 blocks
            transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")
            async with httpx.AsyncClient(timeout=30, transport=transport) as client:
                r = await client.get(url, params=q)

            if r.status_code == 200:
                return r.json()
            else:
                last_error = f"TMDB error {r.status_code}: {r.text[:200]}"
                continue

        except httpx.RequestError as e:
            last_error = f"TMDB request error ({base}): {type(e).__name__}"
            continue

    raise HTTPException(
        status_code=502,
        detail=last_error or "All TMDB endpoints failed. Check network/VPN.",
    )


async def tmdb_cards_from_results(
    results: List[dict], limit: int = 20
) -> List[TMDBMovieCard]:
    out: List[TMDBMovieCard] = []
    for m in (results or [])[:limit]:
        out.append(
            TMDBMovieCard(
                tmdb_id=int(m["id"]),
                title=m.get("title") or m.get("name") or "",
                poster_url=make_img_url(m.get("poster_path")),
                release_date=m.get("release_date"),
                vote_average=m.get("vote_average"),
                genre_ids=m.get("genre_ids"),
            )
        )
    return out


async def tmdb_movie_details(movie_id: int) -> TMDBMovieDetails:
    data = await tmdb_get(f"/movie/{movie_id}", {"language": "en-US"})
    return TMDBMovieDetails(
        tmdb_id=int(data["id"]),
        title=data.get("title") or "",
        overview=data.get("overview"),
        release_date=data.get("release_date"),
        poster_url=make_img_url(data.get("poster_path")),
        backdrop_url=make_img_url(data.get("backdrop_path")),
        genres=data.get("genres", []) or [],
        runtime=data.get("runtime"),
        vote_average=data.get("vote_average"),
        vote_count=data.get("vote_count"),
        tagline=data.get("tagline"),
    )


async def tmdb_search_movies(query: str, page: int = 1) -> Dict[str, Any]:
    """
    Raw TMDB response for keyword search (MULTIPLE results).
    Streamlit will use this for suggestions and grid.
    """
    return await tmdb_get(
        "/search/movie",
        {
            "query": query,
            "include_adult": "false",
            "language": "en-US",
            "page": page,
        },
    )


async def tmdb_search_first(query: str) -> Optional[dict]:
    data = await tmdb_search_movies(query=query, page=1)
    results = data.get("results", [])
    return results[0] if results else None


# =========================
# TF-IDF Helpers
# =========================
def build_title_to_idx_map(indices: Any) -> Dict[str, int]:
    """
    indices.pkl can be:
    - dict(title -> index)
    - pandas Series (index=title, value=index)
    We normalize into TITLE_TO_IDX.
    """
    title_to_idx: Dict[str, int] = {}

    if isinstance(indices, dict):
        for k, v in indices.items():
            title_to_idx[_norm_title(k)] = int(v)
        return title_to_idx

    # pandas Series or similar mapping
    try:
        for k, v in indices.items():
            title_to_idx[_norm_title(k)] = int(v)
        return title_to_idx
    except Exception:
        # last resort: if it's a list-like etc.
        raise RuntimeError(
            "indices.pkl must be dict or pandas Series-like (with .items())"
        )


def get_local_idx_by_title(title: str) -> int:
    global TITLE_TO_IDX
    if TITLE_TO_IDX is None:
        raise HTTPException(status_code=500, detail="TF-IDF index map not initialized")
    key = _norm_title(title)
    if key in TITLE_TO_IDX:
        return int(TITLE_TO_IDX[key])
    raise HTTPException(
        status_code=404, detail=f"Title not found in local dataset: '{title}'"
    )


def tfidf_recommend_titles(
    query_title: str, top_n: int = 10
) -> List[Tuple[str, float]]:
    """
    Returns list of (title, score) from local df using cosine similarity on TF-IDF matrix.
    Safe against missing columns/rows.
    """
    global df, tfidf_matrix
    if df is None or tfidf_matrix is None:
        raise HTTPException(status_code=500, detail="TF-IDF resources not loaded")

    idx = get_local_idx_by_title(query_title)

    # query vector
    qv = tfidf_matrix[idx]
    scores = (tfidf_matrix @ qv.T).toarray().ravel()

    # sort descending
    order = np.argsort(-scores)

    out: List[Tuple[str, float]] = []
    for i in order:
        if int(i) == int(idx):
            continue
        try:
            title_i = str(df.iloc[int(i)]["title"])
        except Exception:
            continue
        out.append((title_i, float(scores[int(i)])))
        if len(out) >= top_n:
            break
    return out


async def attach_tmdb_card_by_title(title: str) -> Optional[TMDBMovieCard]:
    """
    Uses TMDB search by title to fetch poster for a local title.
    If not found, returns None (never crashes the endpoint).
    """
    try:
        m = await tmdb_search_first(title)
        if not m:
            return None
        return TMDBMovieCard(
            tmdb_id=int(m["id"]),
            title=m.get("title") or title,
            poster_url=make_img_url(m.get("poster_path")),
            release_date=m.get("release_date"),
            vote_average=m.get("vote_average"),
            genre_ids=m.get("genre_ids"),
        )
    except Exception:
        return None


# =========================
# STARTUP: LOAD PICKLES
# =========================
@app.on_event("startup")
def load_pickles():
    global df, indices_obj, tfidf_matrix, tfidf_obj, TITLE_TO_IDX

    # Load df
    with open(DF_PATH, "rb") as f:
        df = pickle.load(f)

    # Load indices
    with open(INDICES_PATH, "rb") as f:
        indices_obj = pickle.load(f)

    # Load TF-IDF matrix (usually scipy sparse)
    with open(TFIDF_MATRIX_PATH, "rb") as f:
        tfidf_matrix = pickle.load(f)

    # Load tfidf vectorizer (optional, not used directly here)
    with open(TFIDF_PATH, "rb") as f:
        tfidf_obj = pickle.load(f)

    # Build normalized map
    TITLE_TO_IDX = build_title_to_idx_map(indices_obj)

    # sanity
    if df is None or "title" not in df.columns:
        raise RuntimeError("df.pkl must contain a DataFrame with a 'title' column")


# =========================
# ROUTES
# =========================
@app.get("/health")
def health():
    return {"status": "ok"}


# ---------- TMDB PROXY RELAY ----------
# When deployed to Render (which CAN reach TMDB), local instances
# can set TMDB_PROXY=https://movie-rec-466x.onrender.com/tmdb-proxy
# to relay TMDB requests through this endpoint.
@app.get("/tmdb-proxy/{path:path}")
async def tmdb_proxy_relay(path: str, request: Request):
    """
    Proxies requests to TMDB API. Used when local network blocks TMDB.
    Set TMDB_PROXY=https://your-render-app.onrender.com/tmdb-proxy in .env
    """
    q = dict(request.query_params)
    if "api_key" not in q:
        q["api_key"] = TMDB_API_KEY

    try:
        async with httpx.AsyncClient(timeout=25) as client:
            r = await client.get(f"{TMDB_BASE}/{path}", params=q)
        return r.json()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"TMDB proxy relay failed: {e}")


# ---------- HOME FEED (TMDB) ----------
@app.get("/home", response_model=List[TMDBMovieCard])
async def home(
    category: str = Query("trending"),
    limit: int = Query(24, ge=1, le=40),
    page: int = Query(1, ge=1)
):
    """
    Home feed for Streamlit (posters).
    category:
      - trending (trending/movie/day)
      - popular, top_rated, upcoming, now_playing  (movie/{category})
    """
    try:
        if category == "trending":
            data = await tmdb_get("/trending/movie/day", {"language": "en-US", "page": page})
            return await tmdb_cards_from_results(data.get("results", []), limit=limit)

        if category not in {"popular", "top_rated", "upcoming", "now_playing"}:
            raise HTTPException(status_code=400, detail="Invalid category")

        data = await tmdb_get(f"/movie/{category}", {"language": "en-US", "page": page})
        return await tmdb_cards_from_results(data.get("results", []), limit=limit)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Home route failed: {e}")


# ---------- TMDB KEYWORD SEARCH (MULTIPLE RESULTS) ----------
@app.get("/tmdb/search")
async def tmdb_search(
    query: str = Query(..., min_length=1),
    page: int = Query(1, ge=1, le=10),
):
    """
    Returns RAW TMDB shape with 'results' list.
    Streamlit will use it for:
      - dropdown suggestions
      - grid results
    """
    return await tmdb_search_movies(query=query, page=page)


# ---------- MOVIE DETAILS (SAFE ROUTE) ----------
@app.get("/movie/id/{tmdb_id}", response_model=TMDBMovieDetails)
async def movie_details_route(tmdb_id: int):
    return await tmdb_movie_details(tmdb_id)


# ---------- TMDB GENRES (LIST) ----------
@app.get("/tmdb/genres", response_model=List[TMDBGenre])
async def tmdb_genres(language: str = Query("en-US")):
    """
    Returns TMDB movie genres list, e.g. Action, Comedy, etc.
    """
    data = await tmdb_get("/genre/movie/list", {"language": language})
    genres = data.get("genres") or []
    return [TMDBGenre(id=int(g["id"]), name=str(g["name"])) for g in genres if g.get("id") is not None]


# ---------- GENRE DISCOVERY (MOVIES BY genre_id) — PAGINATED ----------
@app.get("/discover/genre", response_model=GenreDiscoverResponse)
async def discover_by_genre(
    genre_id: int = Query(...),
    page: int = Query(1, ge=1, le=500),
    limit: int = Query(20, ge=1, le=40),
    sort_by: str = Query("popularity.desc"),
    year: Optional[int] = Query(None, ge=1900, le=2030),
    vote_avg_gte: Optional[float] = Query(None, ge=0, le=10),
):
    """
    Discover movies by TMDB genre_id with pagination, sorting, and filters.
    Sort options: popularity.desc, popularity.asc, vote_average.desc,
                  vote_average.asc, release_date.desc, release_date.asc,
                  revenue.desc, original_title.asc
    """
    params: Dict[str, Any] = {
        "with_genres": genre_id,
        "language": "en-US",
        "sort_by": sort_by,
        "page": page,
    }
    if year is not None:
        params["primary_release_year"] = year
    if vote_avg_gte is not None:
        params["vote_average.gte"] = vote_avg_gte

    discover = await tmdb_get("/discover/movie", params)
    cards = await tmdb_cards_from_results(discover.get("results", []), limit=limit)

    # Resolve genre name
    genre_name = f"Genre {genre_id}"
    try:
        all_genres = await tmdb_get("/genre/movie/list", {"language": "en-US"})
        for g in all_genres.get("genres", []):
            if int(g["id"]) == genre_id:
                genre_name = g["name"]
                break
    except Exception:
        pass

    return GenreDiscoverResponse(
        genre=TMDBGenre(id=genre_id, name=genre_name),
        movies=cards,
        page=discover.get("page", page),
        total_pages=min(discover.get("total_pages", 1), 500),
        total_results=discover.get("total_results", 0),
        sort_by=sort_by,
    )


# ---------- MULTI-GENRE DISCOVERY ----------
@app.get("/discover/multi-genre", response_model=MultiGenreDiscoverResponse)
async def discover_multi_genre(
    genre_ids: str = Query(..., description="Comma-separated genre IDs, e.g. '28,12,878'"),
    page: int = Query(1, ge=1, le=500),
    limit: int = Query(20, ge=1, le=40),
    sort_by: str = Query("popularity.desc"),
    year: Optional[int] = Query(None, ge=1900, le=2030),
    vote_avg_gte: Optional[float] = Query(None, ge=0, le=10),
):
    """
    Discover movies matching ALL specified genres (AND logic).
    Pass genre_ids as comma-separated string: '28,12' = Action AND Adventure.
    """
    # Parse and validate genre IDs
    try:
        ids = [int(x.strip()) for x in genre_ids.split(",") if x.strip()]
    except ValueError:
        raise HTTPException(status_code=400, detail="genre_ids must be comma-separated integers")

    if not ids:
        raise HTTPException(status_code=400, detail="At least one genre_id is required")

    params: Dict[str, Any] = {
        "with_genres": ",".join(str(i) for i in ids),  # TMDB AND logic
        "language": "en-US",
        "sort_by": sort_by,
        "page": page,
    }
    if year is not None:
        params["primary_release_year"] = year
    if vote_avg_gte is not None:
        params["vote_average.gte"] = vote_avg_gte

    discover = await tmdb_get("/discover/movie", params)
    cards = await tmdb_cards_from_results(discover.get("results", []), limit=limit)

    # Resolve genre names
    genre_names: List[str] = []
    try:
        all_genres = await tmdb_get("/genre/movie/list", {"language": "en-US"})
        genre_map = {int(g["id"]): g["name"] for g in all_genres.get("genres", [])}
        genre_names = [genre_map.get(gid, f"Genre {gid}") for gid in ids]
    except Exception:
        genre_names = [f"Genre {gid}" for gid in ids]

    return MultiGenreDiscoverResponse(
        genre_ids=ids,
        genre_names=genre_names,
        movies=cards,
        page=discover.get("page", page),
        total_pages=min(discover.get("total_pages", 1), 500),
        total_results=discover.get("total_results", 0),
        sort_by=sort_by,
    )


# ---------- GENRE RECOMMENDATIONS (ALL GENRES OF A MOVIE) ----------
@app.get("/recommend/genre", response_model=List[TMDBMovieCard])
async def recommend_genre(
    tmdb_id: int = Query(...),
    limit: int = Query(18, ge=1, le=50),
):
    """
    Given a TMDB movie ID:
    - fetch details
    - use ALL genres of the movie (not just first)
    - discover movies matching those genres (popular)
    """
    details = await tmdb_movie_details(tmdb_id)
    if not details.genres:
        return []

    # Use all genre IDs for better recommendations
    all_genre_ids = [g["id"] for g in details.genres]
    genre_str = ",".join(str(gid) for gid in all_genre_ids)

    discover = await tmdb_get(
        "/discover/movie",
        {
            "with_genres": genre_str,
            "language": "en-US",
            "sort_by": "popularity.desc",
            "page": 1,
        },
    )
    cards = await tmdb_cards_from_results(discover.get("results", []), limit=limit)
    return [c for c in cards if c.tmdb_id != tmdb_id]


# ---------- GENRE STATS ----------
@app.get("/genre/stats")
async def genre_stats(genre_id: int = Query(...)):
    """
    Return basic stats for a genre: total movies, average rating, top year, etc.
    """
    # Fetch first page with vote data
    discover = await tmdb_get(
        "/discover/movie",
        {
            "with_genres": genre_id,
            "language": "en-US",
            "sort_by": "popularity.desc",
            "page": 1,
        },
    )

    results = discover.get("results", [])
    total = discover.get("total_results", 0)

    # Compute stats from available data
    ratings = [m.get("vote_average", 0) for m in results if m.get("vote_average")]
    years = []
    for m in results:
        rd = m.get("release_date", "")
        if rd and len(rd) >= 4:
            try:
                years.append(int(rd[:4]))
            except ValueError:
                pass

    avg_rating = round(sum(ratings) / len(ratings), 1) if ratings else 0
    top_year = max(set(years), key=years.count) if years else None
    year_range = f"{min(years)}–{max(years)}" if years else "N/A"

    return {
        "genre_id": genre_id,
        "total_movies": total,
        "avg_rating": avg_rating,
        "top_year": top_year,
        "year_range": year_range,
        "sample_size": len(results),
    }


# ---------- TF-IDF ONLY (debug/useful) ----------
@app.get("/recommend/tfidf")
async def recommend_tfidf(
    title: str = Query(..., min_length=1),
    top_n: int = Query(10, ge=1, le=50),
):
    recs = tfidf_recommend_titles(title, top_n=top_n)
    return [{"title": t, "score": s} for t, s in recs]


# ---------- BUNDLE: Details + TF-IDF recs + Genre recs ----------
@app.get("/movie/search", response_model=SearchBundleResponse)
async def search_bundle(
    query: str = Query(..., min_length=1),
    tfidf_top_n: int = Query(12, ge=1, le=30),
    genre_limit: int = Query(12, ge=1, le=30),
):
    """
    This endpoint is for when you have a selected movie and want:
      - movie details
      - TF-IDF recommendations (local) + posters
      - Genre recommendations (TMDB) + posters

    NOTE:
    - It selects the BEST match from TMDB for the given query.
    - If you want MULTIPLE matches, use /tmdb/search
    """
    best = await tmdb_search_first(query)
    if not best:
        raise HTTPException(
            status_code=404, detail=f"No TMDB movie found for query: {query}"
        )

    tmdb_id = int(best["id"])
    details = await tmdb_movie_details(tmdb_id)

    # 1) TF-IDF recommendations (never crash endpoint)
    tfidf_items: List[TFIDFRecItem] = []

    recs: List[Tuple[str, float]] = []
    try:
        # try local dataset by TMDB title
        recs = tfidf_recommend_titles(details.title, top_n=tfidf_top_n)
    except Exception:
        # fallback to user query
        try:
            recs = tfidf_recommend_titles(query, top_n=tfidf_top_n)
        except Exception:
            recs = []

    for title, score in recs:
        card = await attach_tmdb_card_by_title(title)
        tfidf_items.append(TFIDFRecItem(title=title, score=score, tmdb=card))

    # 2) Genre recommendations (TMDB discover by ALL genres)
    genre_recs: List[TMDBMovieCard] = []
    if details.genres:
        all_genre_ids = [g["id"] for g in details.genres]
        genre_str = ",".join(str(gid) for gid in all_genre_ids)
        discover = await tmdb_get(
            "/discover/movie",
            {
                "with_genres": genre_str,
                "language": "en-US",
                "sort_by": "popularity.desc",
                "page": 1,
            },
        )
        cards = await tmdb_cards_from_results(
            discover.get("results", []), limit=genre_limit
        )
        genre_recs = [c for c in cards if c.tmdb_id != details.tmdb_id]

    return SearchBundleResponse(
        query=query,
        movie_details=details,
        tfidf_recommendations=tfidf_items,
        genre_recommendations=genre_recs,
    )
