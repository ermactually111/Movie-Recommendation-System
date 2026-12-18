"""A small, local movie recommender built from the supplied RAG movie catalogue."""

from __future__ import annotations

import json
import os
import re
import threading
import unicodedata
import webbrowser
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


HERE = Path(__file__).resolve().parent
MOVIES = json.loads((HERE / "movies.json").read_text(encoding="utf-8"))
STOP_WORDS = set("a an and are as at be been but by for from give have i in is it its me movie movies of on or recommend show some that the their them to want was watch with you something looking find like similar more less than".split())

# Small, transparent synonym groups help natural requests work without a model or API key.
SYNONYMS = {
    "animated": ["animation", "cartoon"], "cartoon": ["animation", "animated"],
    "kids": ["family", "children"], "child": ["family", "children"],
    "hopeful": ["hope", "uplifting", "optimistic"], "uplifting": ["hopeful", "heartwarming", "feelgood"],
    "feelgood": ["uplifting", "heartwarming", "happy"], "heartwarming": ["uplifting", "warm"],
    "happy": ["funny", "uplifting", "feelgood"], "funny": ["comedy", "humor"],
    "scary": ["horror", "creepy"], "romantic": ["romance", "love"],
    "space": ["sci", "science", "astronaut", "planet", "cosmic"],
    "mindbending": ["dream", "reality", "twist", "universe"],
    "short": ["quick", "fast-paced"], "adventurous": ["adventure", "journey"],
    "moving": ["emotional", "heartfelt"], "intense": ["thriller", "tense"],
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.replace("&", " and ").replace("sci-fi", "sci fi")


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", normalize(text))


def movie_fields(movie: dict) -> dict[str, str]:
    return {
        "title": movie["title"],
        "genre": movie["genre"],
        "cast": movie["cast"],
        "overview": movie["overview"],
        "review": movie["review"],
    }


DOCS = [{name: Counter(tokens(value)) for name, value in movie_fields(movie).items()} for movie in MOVIES]
DOC_FREQ = Counter()
for doc in DOCS:
    for term in set().union(*(set(field) for field in doc.values())):
        DOC_FREQ[term] += 1


def expanded_query(query: str) -> Counter:
    raw = [word for word in tokens(query) if word not in STOP_WORDS]
    terms = Counter(raw)
    for word in raw:
        for synonym in SYNONYMS.get(word, []):
            for term in tokens(synonym):
                terms[term] += 0.55
    return terms


def genre_terms(genre: str) -> set[str]:
    return set(tokens(genre))


def recommend(query: str = "", genre: str = "", sort: str = "match", limit: int = 6) -> list[dict]:
    query = (query or "")[:400].strip()
    genre = (genre or "")[:40].strip()
    qterms = expanded_query(query)
    chosen_genres = genre_terms(genre)
    normalized_query = normalize(query)
    named_movie = None
    for movie in MOVIES:
        if len(tokens(movie["title"])) > 1 and normalize(movie["title"]) in normalized_query:
            named_movie = movie
            break
        if len(tokens(movie["title"])) == 1 and re.search(r"\b" + re.escape(normalize(movie["title"])) + r"\b", normalized_query):
            named_movie = movie
            break

    scored = []
    for movie, doc in zip(MOVIES, DOCS):
        score = 0.0
        hits = []
        for term, query_weight in qterms.items():
            idf = 1.0 + (len(MOVIES) / (1 + DOC_FREQ.get(term, 0))) ** 0.5
            field_weights = {"title": 3.2, "genre": 2.5, "cast": 2.2, "overview": 1.0, "review": 1.1}
            for field, weight in field_weights.items():
                if doc[field].get(term, 0):
                    score += query_weight * idf * weight * min(1.4, doc[field][term])
                    if term not in hits:
                        hits.append(term)
        movie_genres = genre_terms(movie["genre"])
        if chosen_genres:
            overlap = chosen_genres & movie_genres
            if overlap:
                score += 12 + 3 * len(overlap)
                hits.extend(sorted(overlap))
            else:
                score -= 4
        if named_movie and movie["title"] != named_movie["title"]:
            source_genres = genre_terms(named_movie["genre"])
            overlap = source_genres & movie_genres
            score += 5.0 * len(overlap)
            if overlap:
                hits.extend(sorted(overlap))
        elif named_movie and movie["title"] == named_movie["title"]:
            score -= 100

        scored.append((movie, score, hits))

    # With no useful query terms, show a reliable set of well-rated picks.
    if not qterms and not chosen_genres and not named_movie:
        scored.sort(key=lambda item: (item[0]["rating"], item[0]["year"]), reverse=True)
    elif sort == "rating":
        scored.sort(key=lambda item: (item[1], item[0]["rating"], item[0]["year"]), reverse=True)
    else:
        scored.sort(key=lambda item: (item[1], item[0]["rating"]), reverse=True)

    results = []
    for movie, score, hits in scored[: max(1, min(limit, 12))]:
        result = dict(movie)
        if named_movie and movie["title"] != named_movie["title"]:
            shared = sorted(genre_terms(movie["genre"]) & genre_terms(named_movie["genre"]))
            reason = "Shares " + ", ".join(shared[:2]) + " with " + named_movie["title"] if shared else "A highly rated pick with a similar feel"
        elif chosen_genres and genre_terms(movie["genre"]) & chosen_genres:
            reason = "Matches your " + genre + " preference"
        elif hits:
            reason = "Matches: " + ", ".join(dict.fromkeys(hits[:3]))
        elif query:
            reason = "A highly rated pick from the collection"
        else:
            reason = "Popular pick"
        result["reason"] = reason
        results.append(result)
    return results


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/recommend":
            params = parse_qs(parsed.query)
            payload = {
                "results": recommend(
                    params.get("q", [""])[0],
                    params.get("genre", [""])[0],
                    params.get("sort", ["match"])[0],
                    6,
                ),
                "count": len(MOVIES),
            }
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path not in ("/", "/index.html"):
            self.send_error(404)
            return
        body = (HERE / "index.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass


def main() -> None:
    requested_port = int(os.environ.get("MOVIE_APP_PORT", "8765"))
    server = None
    for port in range(requested_port, requested_port + 25):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if server is None:
        raise SystemExit("Could not find an available local port. Set MOVIE_APP_PORT to choose another one.")
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"Movie recommender is ready: {url}")
    print("Keep this window open while you use the app. Press Ctrl+C to stop it.")
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nMovie recommender stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
