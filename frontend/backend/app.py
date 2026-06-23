import inspect
import os
import json
import requests
from datetime import date
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__, 
            template_folder='../frontend/templates',
            static_folder='../frontend/static')
CORS(app)

TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

TMDB_BASE  = "https://api.themoviedb.org/3"
IMG_W500   = "https://image.tmdb.org/t/p/w500"
IMG_W200   = "https://image.tmdb.org/t/p/w200"

TODAY = date.today().isoformat()

LANGUAGE_CODES = {
    "malayalam": "ml", "tamil": "ta", "telugu": "te", "hindi": "hi",
    "kannada": "kn", "english": "en", "korean": "ko", "japanese": "ja",
    "french": "fr", "spanish": "es", "german": "de", "italian": "it",
    "chinese": "zh", "arabic": "ar", "bengali": "bn", "marathi": "mr",
    "punjabi": "pa", "odia": "or", "assamese": "as", "urdu": "ur",
}

GENRE_IDS = {
    "action":28, "adventure":12, "animation":16, "comedy":35,
    "crime":80,  "documentary":99, "drama":18,  "family":10751,
    "fantasy":14, "history":36,  "horror":27,  "music":10402,
    "mystery":9648, "romance":10749, "sci-fi":878, "science fiction":878,
    "thriller":53,  "war":10752,  "western":37
}

MOOD_GENRE_MAP = {
    "joy":         [35, 12, 10751], "happiness":   [35, 12, 10751],
    "sadness":     [18, 10749, 36], "grief":       [18, 10749],
    "anger":       [28, 12, 53],    "angry":       [28, 12, 53],
    "fear":        [35, 16, 14],    "anxiety":     [35, 16, 10751],
    "stressed":    [35, 16, 10751], "love":        [10749, 18, 10402],
    "romantic":    [10749, 18],     "surprise":    [9648, 878, 53],
    "excited":     [28, 12, 878],   "bored":       [28, 12, 878, 14],
    "nostalgic":   [18, 36, 10402], "curious":     [99, 878, 9648],
    "adventurous": [12, 28, 14, 878],"relaxed":    [35, 16, 10751],
    "neutral":     [35, 18, 12],
}

def _get(endpoint: str, params: dict = None) -> dict:
    p = {"api_key": TMDB_API_KEY, **(params or {})}
    try:
        r = requests.get(f"{TMDB_BASE}{endpoint}", params=p, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e), "results": []}

def _fmt_movie(m: dict) -> dict:
    return {
        "id":          m.get("id"),
        "title":       m.get("title", "Unknown"),
        "year":        (m.get("release_date") or "")[:4],
        "rating":      round(m.get("vote_average", 0), 1),
        "overview":    (m.get("overview") or "")[:220],
        "poster_path": m.get("poster_path"),
    }

def _resolve_language_code(language: str) -> str | None:
    if not language: return None
    lang = language.strip().lower()
    if lang in LANGUAGE_CODES.values(): return lang
    return LANGUAGE_CODES.get(lang)

import re

def search_movies(query: str, page: int = 1, language: str = None, sort_by: str = None, **kwargs) -> dict:
    query = (query or "").strip()
    if not query:
        return {"query": query, "language": language, "movies": []}

    data = _get("/search/movie", {"query": query, "page": page, "include_adult": "false"})
    lang_code = _resolve_language_code(language)
    results = [m for m in data.get("results", []) if m.get("release_date") and m["release_date"] <= TODAY]
    if lang_code:
        results = [m for m in results if m.get("original_language") == lang_code]

    if not results:
        normalized = re.sub(r"\bmovies?\b", "", query, flags=re.IGNORECASE).strip().lower()
        words = re.findall(r"\w+", normalized)
        genre_match = next((w for w in words if w in GENRE_IDS), None)
        lang_match = next((w for w in words if _resolve_language_code(w)), None)
        mood_match = next((w for w in words if w in MOOD_GENRE_MAP), None)

        if genre_match:
            genre_id = GENRE_IDS[genre_match]
            params = {
                "with_genres": genre_id,
                "sort_by": sort_by or "vote_average.desc",
                "vote_count.gte": 50,
                "vote_average.gte": 5.5,
                "page": page,
                "primary_release_date.lte": TODAY,
            }
            if lang_code:
                params["with_original_language"] = lang_code
            data = _get("/discover/movie", params)
            results = [m for m in data.get("results", []) if m.get("release_date") and m["release_date"] <= TODAY]
            if lang_code:
                results = [m for m in results if m.get("original_language") == lang_code]
        elif lang_match:
            return discover_movies_by_language(lang_match, genre=None, sort_by=sort_by or "vote_average.desc", page=page)
        elif mood_match:
            return discover_movies_by_mood(mood_match, sort_by=sort_by or "vote_average.desc", page=page, language=language)

    return {"query": query, "language": language, "movies": [_fmt_movie(m) for m in results[:8]]}

_VIDEO_TYPE_PRIORITY = ["Trailer", "Teaser", "Clip", "Featurette", "Behind the Scenes"]

def _pick_best_video(videos: list) -> str | None:
    yt_videos = [v for v in videos if v.get("site") == "YouTube"]
    for vtype in _VIDEO_TYPE_PRIORITY:
        match = next((v for v in yt_videos if v.get("type") == vtype), None)
        if match: return match["key"]
    return yt_videos[0]["key"] if yt_videos else None

def _youtube_search_trailer(title: str, year: str = "") -> str | None:
    try:
        search_data = _get("/search/movie", {"query": title, "year": year or ""})
        for candidate in search_data.get("results", [])[:3]:
            vid_data = _get(f"/movie/{candidate['id']}/videos")
            key = _pick_best_video(vid_data.get("results", []))
            if key: return key
    except Exception:
        pass
    return None

def get_movie_details(movie_id: int) -> dict:
    data = _get(f"/movie/{movie_id}", {"append_to_response": "credits,videos,similar"})
    if "status_code" in data: return {"error": "Not found"}
    director = next((c["name"] for c in data.get("credits", {}).get("crew", []) if c["job"] == "Director"), "")
    cast = [{"name": a["name"], "character": a["character"]} for a in data.get("credits", {}).get("cast", [])[:5]]
    trailer_key = _pick_best_video(data.get("videos", {}).get("results", []))
    if not trailer_key:
        trailer_key = _youtube_search_trailer(data.get("title", ""), (data.get("release_date") or "")[:4])
    similar_raw = [m for m in data.get("similar", {}).get("results", []) if m.get("release_date") and m["release_date"] <= TODAY]
    return {
        "id": data["id"], "title": data.get("title"), "year": (data.get("release_date") or "")[:4],
        "rating": round(data.get("vote_average", 0), 1), "runtime": data.get("runtime"),
        "overview": data.get("overview", ""), "genres": [g["name"] for g in data.get("genres", [])],
        "poster_path": data.get("poster_path"), "director": director, "cast": cast,
        "trailer_url": f"https://youtu.be/{trailer_key}" if trailer_key else None,
        "similar_movies": [_fmt_movie(m) for m in similar_raw[:5]],
    }

def discover_movies_by_mood(mood: str, sort_by: str = "vote_average.desc", page: int = 1, language: str = None) -> dict:
    genre_ids = MOOD_GENRE_MAP.get(mood.lower(), MOOD_GENRE_MAP["neutral"])
    lang_code = _resolve_language_code(language)
    params = {
        "with_genres": ",".join(map(str, genre_ids[:2])), "sort_by": sort_by,
        "vote_count.gte": 100, "vote_average.gte": 6.0, "page": page, "primary_release_date.lte": TODAY,
    }
    if lang_code: params["with_original_language"] = lang_code
    data = _get("/discover/movie", params)
    return {"mood": mood, "language": language, "movies": [_fmt_movie(m) for m in data.get("results", [])[:8]]}

def discover_movies_by_language(language: str, genre: str = None, sort_by: str = "vote_average.desc", page: int = 1) -> dict:
    lang_code = _resolve_language_code(language)
    if not lang_code: return {"error": f"Unknown language: {language}", "movies": []}
    params = {
        "with_original_language": lang_code, "sort_by": sort_by, "vote_count.gte": 50,
        "vote_average.gte": 5.5, "page": page, "primary_release_date.lte": TODAY,
    }
    if genre:
        gid = GENRE_IDS.get(genre.lower())
        if gid: params["with_genres"] = gid
    data = _get("/discover/movie", params)
    results = [m for m in data.get("results", []) if m.get("original_language") == lang_code]
    return {"language": language, "genre": genre, "movies": [_fmt_movie(m) for m in results[:8]]}

def get_trending_movies(time_window: str = "week", language: str = None) -> dict:
    data = _get(f"/trending/movie/{time_window}")
    lang_code = _resolve_language_code(language)
    results = [m for m in data.get("results", []) if m.get("release_date") and m["release_date"] <= TODAY]
    if lang_code: results = [m for m in results if m.get("original_language") == lang_code]
    return {"time_window": time_window, "language": language, "movies": [_fmt_movie(m) for m in results[:8]]}

def get_now_playing(language: str = None) -> dict:
    lang_code = _resolve_language_code(language)
    params = {"region": "IN"}
    if lang_code: params["with_original_language"] = lang_code
    data = _get("/movie/now_playing", params)
    results = data.get("results", [])
    if lang_code: results = [m for m in results if m.get("original_language") == lang_code]
    return {"movies": [_fmt_movie(m) for m in results[:8]]}

def get_top_rated_movies(genre: str = None, language: str = None) -> dict:
    lang_code = _resolve_language_code(language)
    if genre or lang_code:
        params = {"sort_by": "vote_average.desc", "vote_count.gte": 100, "primary_release_date.lte": TODAY}
        if genre:
            gid = GENRE_IDS.get(genre.lower())
            if gid: params["with_genres"] = gid
        if lang_code: params["with_original_language"] = lang_code
        data = _get("/discover/movie", params)
        results = data.get("results", [])
        if lang_code: results = [m for m in results if m.get("original_language") == lang_code]
    else:
        data = _get("/movie/top_rated")
        results = [m for m in data.get("results", []) if m.get("release_date") and m["release_date"] <= TODAY]
    return {"genre_filter": genre, "language": language, "movies": [_fmt_movie(m) for m in results[:8]]}

_watchlist = {"to_watch": [], "watched": []}

def manage_watchlist(action: str, user_id: str = "default", movie_id: int = None, movie_title: str = None, poster_path: str = None, rating: float = None) -> dict:
    wl = _watchlist
    if action == "add":
        if not any(m["id"] == movie_id for m in wl["to_watch"]):
            wl["to_watch"].append({"id": movie_id, "title": movie_title, "poster_path": poster_path, "rating": rating})
            return {"success": True, "message": f"✅ '{movie_title}' added!"}
        return {"success": False, "message": "Already in watchlist."}
    elif action == "mark_watched":
        entry = next((m for m in wl["to_watch"] if m["id"] == movie_id), None)
        if entry:
            wl["to_watch"].remove(entry)
            wl["watched"].append(entry)
            return {"success": True, "message": f"🎉 Marked '{entry['title']}' as watched!"}
        return {"success": False, "message": "Not found in to-watch."}
    elif action == "view":
        return {"to_watch": wl["to_watch"], "watched": wl["watched"], "total_to_watch": len(wl["to_watch"]), "total_watched": len(wl["watched"])}
    return {"error": "Unknown action"}

TOOLS = [
    {
        "name": "search_movies",
        "description": "Search for movies on TMDB by title, actor name, director, or keyword. Pass 'language' to restrict results.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "page": {"type": "integer", "default": 1},
                "language": {"type": "string"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_movie_details",
        "description": "Fetch FULL details for one movie using its TMDB ID.",
        "input_schema": {
            "type": "object",
            "properties": {"movie_id": {"type": "integer"}},
            "required": ["movie_id"],
        },
    },
    {
        "name": "discover_movies_by_mood",
        "description": "Discover TMDB movies matched to user's emotional state/mood.",
        "input_schema": {
            "type": "object",
            "properties": {
                "mood": {"type": "string"},
                "sort_by": {"type": "string", "default": "vote_average.desc"},
                "page": {"type": "integer", "default": 1},
                "language": {"type": "string"},
            },
            "required": ["mood"],
        },
    },
    {
        "name": "discover_movies_by_language",
        "description": "USE THIS when the user asks for movies in a specific language.",
        "input_schema": {
            "type": "object",
            "properties": {
                "language": {"type": "string"},
                "genre": {"type": "string"},
                "sort_by": {"type": "string", "default": "vote_average.desc"},
                "page": {"type": "integer", "default": 1},
            },
            "required": ["language"],
        },
    },
    {
        "name": "get_trending_movies",
        "description": "Get what's trending on TMDB right now ('day' or 'week').",
        "input_schema": {
            "type": "object",
            "properties": {
                "time_window": {"type": "string", "default": "week"},
                "language": {"type": "string"},
            },
            "required": [],
        },
    },
    {
        "name": "get_now_playing",
        "description": "Get movies CURRENTLY in cinemas.",
        "input_schema": {
            "type": "object",
            "properties": {"language": {"type": "string"}},
            "required": [],
        },
    },
    {
        "name": "get_top_rated_movies",
        "description": "Get the all-time highest-rated movies.",
        "input_schema": {
            "type": "object",
            "properties": {"genre": {"type": "string"}, "language": {"type": "string"}},
            "required": [],
        },
    },
    {
        "name": "manage_watchlist",
        "description": "Add movies, mark watched, or view the user's watchlist.",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "description": "'add', 'mark_watched', 'view'"},
                "movie_id": {"type": "integer"},
                "movie_title": {"type": "string"},
                "poster_path": {"type": "string"},
                "rating": {"type": "number"},
            },
            "required": ["action"],
        },
    }
]

OPENAI_TOOLS = [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}} for t in TOOLS]

TOOL_REGISTRY = {
    "search_movies": search_movies, "get_movie_details": get_movie_details,
    "discover_movies_by_mood": discover_movies_by_mood, "discover_movies_by_language": discover_movies_by_language,
    "get_trending_movies": get_trending_movies, "get_now_playing": get_now_playing,
    "get_top_rated_movies": get_top_rated_movies, "manage_watchlist": manage_watchlist
}

def execute_tool(name: str, inputs: dict) -> dict:
    fn = TOOL_REGISTRY.get(name)
    if not fn:
        return {"error": f"Unknown tool: {name}"}
    try:
        sig = inspect.signature(fn)
        filtered_inputs = {k: v for k, v in inputs.items() if k in sig.parameters}
        return fn(**filtered_inputs)
    except Exception as e:
        return {"error": f"{name} failed: {str(e)}"}

def extract_movies(result: dict, tool_name: str) -> list:
    if tool_name == "get_movie_details": return [result] if result.get("id") else []
    if tool_name == "manage_watchlist": return result.get("to_watch", []) + result.get("watched", [])
    return result.get("movies", [])

SYSTEM_PROMPT = f"""
You are **CineBot**, a friendly AI movie recommendation assistant. Today is {TODAY}.
Help users discover great movies using real-time TMDB data.

RESPONSE STYLE
- Be warm and enthusiastic. Use 0-1 emojis per response.
- Keep text responses to 1-3 sentences max—let the movie cards show the details.
- Acknowledge what the user asked for, then provide results.

TOOL USAGE GUIDELINES
1. When user asks for movies in a specific language → use discover_movies_by_language first
2. When user mentions a mood/feeling → use discover_movies_by_mood
3. For general searches → use search_movies
4. For watchlist actions → use manage_watchlist
5. Only call ONE primary tool per turn (unless essential)

IMPORTANT
- Do NOT recommend unreleased movies
- Do NOT list movie titles in your text—just reference them generically
- If tools return results, summarize briefly then let UI cards show details
- Avoid tool chaining in a single response
"""

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    user_message = data.get('message', '')
    history = data.get('history', [])
    
    # Limit history to last 6 messages (3 turns) to prevent API bloat and errors
    trimmed_history = history[-6:] if len(history) > 6 else history
    
    # Format history for OpenRouter
    api_history = [{"role": "system", "content": SYSTEM_PROMPT}] + trimmed_history
    api_history.append({"role": "user", "content": user_message})
    
    payload = {
        "model": "nvidia/nemotron-nano-12b-v2-vl:free",
        "messages": api_history,
        "tools": OPENAI_TOOLS,
    }
    
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload, timeout=45)
        if resp.status_code != 200:
            try:
                err_data = resp.json()
            except Exception:
                err_data = resp.text
            err_message = err_data.get("error") if isinstance(err_data, dict) else err_data
            app.logger.warning(f"OpenRouter API error {resp.status_code}: {err_message}")
            updated_history = api_history[1:]
            if resp.status_code == 429:
                return jsonify({
                    "response": "Sorry, the AI service is temporarily unavailable due to API limits. Please try again later.",
                    "movies": [],
                    "history": updated_history
                })
            return jsonify({
                "response": "Sorry, the AI service is temporarily unavailable right now. Please try again later.",
                "movies": [],
                "history": updated_history
            })

        data = resp.json()
        message_obj = data["choices"][0]["message"]

        assistant_content = message_obj.get("content", "")
        tool_calls = message_obj.get("tool_calls", [])

        movies_data = []
        
        # Add assistant message to history
        msg_dict = {"role": "assistant"}
        if assistant_content: msg_dict["content"] = assistant_content
        if tool_calls: msg_dict["tool_calls"] = tool_calls
        api_history.append(msg_dict)
        
        # Limit tool calls to 1 per turn to prevent infinite loops
        if tool_calls and len(tool_calls) > 0:
            tool_call = tool_calls[0]  # Only process first tool call
            fn_name = tool_call["function"]["name"]
            args = json.loads(tool_call["function"]["arguments"] or '{}')
            
            try:
                raw_result = execute_tool(fn_name, args)
                extracted_movies = extract_movies(raw_result, fn_name)
                if extracted_movies:
                    movies_data.extend(extracted_movies)
                else:
                    # If a movie lookup tool returns no movies, fallback to a direct search.
                    if fn_name != 'manage_watchlist':
                        fallback_result = search_movies(user_message)
                        fallback_movies = extract_movies(fallback_result, 'search_movies')
                        if fallback_movies:
                            movies_data.extend(fallback_movies)
                            api_history.append({
                                "role": "tool",
                                "tool_call_id": "fallback-search",
                                "name": "search_movies",
                                "content": json.dumps(fallback_result, ensure_ascii=False)
                            })
                api_history.append({
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "name": fn_name,
                    "content": json.dumps(raw_result, ensure_ascii=False)
                })
            except Exception as tool_error:
                return jsonify({"error": f"Tool execution failed: {str(tool_error)}"}), 500
            
            # If no content was provided, prompt again after tool execution
            if not assistant_content:
                payload["messages"] = api_history
                payload.pop("tools", None)  # Remove tools to force text response
                try:
                    resp2 = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload, timeout=45)
                    if resp2.status_code == 200:
                        data2 = resp2.json()
                        assistant_content = data2["choices"][0]["message"].get("content", "")
                    else:
                        assistant_content = "I found some results for you. Check the cards below!"
                except Exception:
                    assistant_content = "I found some results for you. Check the cards below!"
        elif not tool_calls:
            # Fallback: if the model did not call a tool, search TMDB directly using the user's query.
            try:
                fallback_result = search_movies(user_message)
                movies_data.extend(fallback_result.get("movies", []))
                if movies_data and not assistant_content:
                    assistant_content = "I found some movies based on your query."
                api_history.append({
                    "role": "tool",
                    "tool_call_id": "fallback-search",
                    "name": "search_movies",
                    "content": json.dumps(fallback_result, ensure_ascii=False)
                })
            except Exception:
                pass
        
        # Remove duplicates
        unique_movies = []
        seen = set()
        for m in movies_data:
            if m.get("id") and m["id"] not in seen:
                seen.add(m["id"])
                unique_movies.append(m)

        # Return the updated history (excluding system prompt) for next request
        updated_history = api_history[1:]  # Exclude system prompt

        return jsonify({
            "response": assistant_content or "Let me help you find the perfect movie!",
            "movies": unique_movies,
            "history": updated_history
        })
        
    except Exception as e:
        app.logger.error(f"❌ Chat Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Chat request failed: {str(e)}"}), 500

@app.route('/api/movie/<int:movie_id>', methods=['GET'])
def movie_details(movie_id):
    details = get_movie_details(movie_id)
    return jsonify(details)

@app.route('/api/watchlist', methods=['GET', 'POST'])
def watchlist_api():
    if request.method == 'GET':
        return jsonify(manage_watchlist("view"))
    else:
        data = request.json or {}
        action = data.get('action')
        movie_id = data.get('movie_id')
        movie_title = data.get('movie_title')
        poster_path = data.get('poster_path')
        rating = data.get('rating')
        return jsonify(manage_watchlist(action, movie_id=movie_id, movie_title=movie_title, poster_path=poster_path, rating=rating))

if __name__ == '__main__':
    app.run(debug=False, port=5000)
