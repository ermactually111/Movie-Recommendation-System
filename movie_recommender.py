"""A small, local movie recommender built from the supplied RAG movie catalogue."""

from __future__ import annotations

import json
import html
import os
import re
import threading
import unicodedata
import webbrowser
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlparse


HERE = Path(__file__).resolve().parent
MOVIES = json.loads((HERE / "movies.json").read_text(encoding="utf-8"))
FILM_FACTS = {
    "Inception": ("Christopher Nolan", 148), "Interstellar": ("Christopher Nolan", 169),
    "The Matrix": ("Lana Wachowski and Lilly Wachowski", 136), "Toy Story": ("John Lasseter", 81),
    "Finding Nemo": ("Andrew Stanton", 100), "The Shawshank Redemption": ("Frank Darabont", 142),
    "The Godfather": ("Francis Ford Coppola", 175), "The Dark Knight": ("Christopher Nolan", 152),
    "Forrest Gump": ("Robert Zemeckis", 142), "Parasite": ("Bong Joon Ho", 132),
    "Spirited Away": ("Hayao Miyazaki", 125), "The Lion King": ("Roger Allers and Rob Minkoff", 88),
    "Mad Max: Fury Road": ("George Miller", 120), "La La Land": ("Damien Chazelle", 128),
    "The Grand Budapest Hotel": ("Wes Anderson", 99), "Whiplash": ("Damien Chazelle", 106),
    "Get Out": ("Jordan Peele", 104), "Coco": ("Lee Unkrich", 105), "The Martian": ("Ridley Scott", 144),
    "Arrival": ("Denis Villeneuve", 116), "Back to the Future": ("Robert Zemeckis", 116),
    "Amelie": ("Jean-Pierre Jeunet", 122), "Gladiator": ("Ridley Scott", 155),
    "The Silence of the Lambs": ("Jonathan Demme", 118), "Up": ("Pete Docter", 96),
    "Knives Out": ("Rian Johnson", 130), "Everything Everywhere All at Once": ("Daniel Kwan and Daniel Scheinert", 139),
    "The Pursuit of Happyness": ("Gabriele Muccino", 117), "Dune": ("Denis Villeneuve", 155),
    "Paddington 2": ("Paul King", 103), "Your Name": ("Makoto Shinkai", 106),
    "Oppenheimer": ("Christopher Nolan", 180),
}
FILM_WRITERS = {
    "Inception": "Christopher Nolan", "Interstellar": "Jonathan Nolan; Christopher Nolan",
    "The Matrix": "Lana Wachowski; Lilly Wachowski", "Toy Story": "John Lasseter; Pete Docter; Andrew Stanton; Joe Ranft",
    "Finding Nemo": "Andrew Stanton; Bob Peterson; David Reynolds", "The Shawshank Redemption": "Frank Darabont",
    "The Godfather": "Mario Puzo; Francis Ford Coppola", "The Dark Knight": "Jonathan Nolan; Christopher Nolan; David S. Goyer",
    "Forrest Gump": "Eric Roth", "Parasite": "Bong Joon Ho; Han Jin-won", "Spirited Away": "Hayao Miyazaki",
    "The Lion King": "Irene Mecchi; Jonathan Roberts; Linda Woolverton", "Mad Max: Fury Road": "George Miller; Brendan McCarthy; Nick Lathouris",
    "La La Land": "Damien Chazelle", "The Grand Budapest Hotel": "Wes Anderson; Hugo Guinness", "Whiplash": "Damien Chazelle",
    "Get Out": "Jordan Peele", "Coco": "Adrian Molina; Matthew Aldrich", "The Martian": "Drew Goddard",
    "Arrival": "Eric Heisserer", "Back to the Future": "Robert Zemeckis; Bob Gale", "Amelie": "Guillaume Laurant; Jean-Pierre Jeunet",
    "Gladiator": "David Franzoni; John Logan; William Nicholson", "The Silence of the Lambs": "Ted Tally",
    "Up": "Pete Docter; Bob Peterson", "Knives Out": "Rian Johnson", "Everything Everywhere All at Once": "Daniel Kwan; Daniel Scheinert",
    "The Pursuit of Happyness": "Steven Conrad", "Dune": "Jon Spaihts; Denis Villeneuve; Eric Roth",
    "Paddington 2": "Paul King; Simon Farnaby", "Your Name": "Makoto Shinkai", "Oppenheimer": "Christopher Nolan",
}
MORE_PLOT = {
    "Inception": "Dom Cobb is a specialist in entering dreams to steal secrets. Offered a chance to return to his family, he assembles a team for an unusually difficult job: planting an idea rather than taking one. The mission moves through layered dream worlds where time, memory and personal guilt complicate the plan.",
    "Interstellar": "As crops fail and dust storms threaten the future of humanity, former pilot Cooper joins a space mission through a wormhole. The crew searches for a world people can live on, while Cooper's separation from his children gives the journey a personal cost. The story combines exploration, family bonds and large-scale science fiction.",
    "The Matrix": "Hacker Thomas Anderson is contacted by a group who claim that everyday reality is an artificial system. After meeting Morpheus and Trinity, he learns why the machines created it and faces a choice about joining their resistance. The film blends action with questions about identity, freedom and perception.",
    "Toy Story": "When Andy receives Buzz Lightyear, his longtime favorite Woody worries that he has been replaced. A mishap leaves both toys away from home, forcing the jealous cowboy and confident space ranger to cooperate. Their journey turns a rivalry into a friendship and opens up the world of toys when humans are absent.",
    "Finding Nemo": "After his son Nemo is taken from the reef, cautious clownfish Marlin crosses the ocean to find him. He gets help from Dory, whose short-term memory makes the journey unpredictable. Meanwhile, Nemo meets other aquarium fish and looks for a way back to the sea. The adventure centers on trust, courage and family.",
    "The Shawshank Redemption": "Banker Andy Dufresne begins a life sentence at Shawshank prison, where he forms a lasting friendship with fellow inmate Red. Across many years, Andy uses patience, intelligence and his financial skills to navigate prison life and maintain hope. The drama follows their changing lives and the meaning of freedom.",
    "The Godfather": "When aging crime-family leader Vito Corleone is targeted by rivals, his reluctant son Michael is drawn into the family's affairs. What begins as an attempt to protect his relatives gradually changes Michael's place in the organization. The film is a family saga about loyalty, power and the cost of becoming a leader.",
    "The Dark Knight": "Batman and Gotham's allies try to weaken organized crime, but the Joker creates escalating crises designed to test the city's values. Harvey Dent's public role and Bruce Wayne's private responsibilities become entangled in the conflict. The film pairs a crime thriller with questions about order, sacrifice and vigilantism.",
    "Forrest Gump": "From a small-town childhood onward, Forrest's straightforward outlook carries him through major events and unexpected careers. He forms important relationships with Jenny, his mother and his army friend Bubba. Told through Forrest's memories, the film moves between personal milestones and decades of American history.",
    "Parasite": "The Kim family, struggling to make ends meet, gradually take jobs in the wealthy Park household by presenting themselves as unrelated specialists. Their plan appears successful until the home reveals a hidden history and the social arrangement begins to unravel. Bong Joon Ho's thriller uses dark comedy to explore class and inequality.",
    "Spirited Away": "Ten-year-old Chihiro enters a spirit world after her parents are transformed, and finds work at a bathhouse run by the witch Yubaba. With help from Haku and other unusual companions, she learns to be resourceful while trying to free her parents. The animated fantasy follows her growth through a richly imagined world.",
    "The Lion King": "Young Simba is led to believe he is responsible for his father Mufasa's death and leaves the Pride Lands. Years later, Nala and Rafiki help him face his past and decide whether to return. The animated musical follows Simba's path from exile to responsibility, with themes of family and renewal.",
    "Mad Max: Fury Road": "In a harsh desert wasteland, Max is captured by the War Boys and swept into Furiosa's attempt to escape with a group of women from ruler Immortan Joe. Their route becomes a relentless pursuit across the desert. The film tells its story through practical action, visual detail and a struggle for survival and freedom.",
    "La La Land": "In Los Angeles, aspiring actress Mia and jazz pianist Sebastian meet while trying to build careers. Their romance grows alongside their ambitions, but professional opportunities pull them in different directions. The musical follows the excitement and compromises of pursuing creative dreams while building a life with someone.",
    "The Grand Budapest Hotel": "At a fading European hotel, concierge Monsieur Gustave and lobby boy Zero become involved in the theft of a valuable painting and a dispute over an inheritance. Their travels bring them into contact with old friends, prison escapes and political upheaval. Wes Anderson frames the comedy as a story told across generations.",
    "Whiplash": "Ambitious drummer Andrew is accepted into a prestigious music conservatory ensemble led by demanding instructor Fletcher. Fletcher's methods push Andrew toward technical excellence while putting his health and relationships under pressure. The drama builds around ambition, discipline and the difference between mentorship and abuse.",
    "Get Out": "Photographer Chris visits the family estate of his girlfriend Rose, where polite hospitality is gradually undercut by unsettling behavior. A series of discoveries reveals that the visit is part of a much more dangerous plan. Jordan Peele's horror thriller combines suspense with satire about race and social power.",
    "Coco": "Young Miguel dreams of becoming a musician despite his family's ban on music. On the Day of the Dead, he enters the Land of the Dead and seeks help from charming trickster Hector to uncover his family's past. The animated adventure explores remembrance, belonging and the music that connects generations.",
    "The Martian": "After a storm forces his crew to evacuate Mars, astronaut Mark Watney is left behind and presumed dead. He uses botany, engineering and humor to keep himself alive while NASA and his crewmates work on a rescue. The science-adventure follows problem-solving under isolation and pressure.",
    "Arrival": "When mysterious spacecraft appear around the world, linguist Louise Banks is recruited to communicate with their occupants. As she studies the visitors' language, military tensions rise and the meaning of communication becomes central to the mission. The science-fiction drama focuses on language, perception and human connection.",
    "Back to the Future": "Teenager Marty McFly is accidentally sent from 1985 to 1955 in a time-traveling DeLorean built by Doc Brown. He must ensure his future parents meet while finding a way to return to his own time. The comedy-adventure turns a family history problem into a race against the clock.",
    "Amelie": "A shy Parisian waitress decides to improve the lives of people around her through small, secret acts of kindness. While helping neighbors and strangers, she becomes curious about a quiet man who collects discarded photo-booth pictures. The romantic comedy follows her playful imagination as she learns to take emotional risks herself.",
    "Gladiator": "Roman general Maximus is betrayed after Emperor Marcus Aurelius dies and is forced into slavery. He becomes a gladiator and rises through the arena circuit, where his victories bring him closer to Rome and the new emperor Commodus. The historical action drama follows revenge, honor and the return of political power.",
    "The Silence of the Lambs": "FBI trainee Clarice Starling is assigned to interview imprisoned psychiatrist Hannibal Lecter for insight into a serial killer known as Buffalo Bill. Their tense exchanges provide clues while Clarice pursues the case and confronts her own memories. The psychological thriller centers on investigation, manipulation and courage.",
    "Up": "After losing his wife Ellie, retired balloon salesman Carl ties thousands of balloons to his house and sets off for South America. Young Wilderness Explorer Russell becomes an unexpected passenger, and their journey brings them into contact with a rare bird and an old explorer. The adventure is about grief, companionship and finding new purpose.",
    "Knives Out": "After mystery novelist Harlan Thrombey dies, detective Benoit Blanc investigates the family and staff gathered at his estate. Conflicting accounts, hidden motives and a large inheritance complicate the case. Rian Johnson's mystery mixes a classic whodunit structure with modern family satire.",
    "Everything Everywhere All at Once": "Laundromat owner Evelyn Wang is pulled into a conflict spanning alternate universes while dealing with tax problems and tensions with her family. She discovers that different versions of herself have very different skills and lives. The science-fiction comedy uses multiverse action to tell a story about connection and acceptance.",
    "The Pursuit of Happyness": "After a series of financial setbacks leaves Chris Gardner and his young son without stable housing, Chris pursues an unpaid internship in a competitive brokerage program. He balances the demands of training with caring for his child and finding a place to sleep. The drama follows persistence through a difficult period.",
    "Dune": "Paul Atreides travels with his family to Arrakis, a desert planet that holds the valuable spice melange. A political betrayal scatters the Atreides household, leaving Paul to survive among the Fremen and reckon with visions of the future. Denis Villeneuve's science-fiction epic sets up a struggle over power, ecology and destiny.",
    "Paddington 2": "Paddington settles into life with the Brown family and takes a series of jobs to save for a special gift for Aunt Lucy. When the gift is stolen and Paddington is wrongly blamed, the Browns search for the real culprit. The family comedy combines a mystery with the bear's optimism and generosity.",
    "Your Name": "Tokyo student Taki and country girl Mitsuha begin waking up in each other's bodies, leaving notes to manage the switches. As they grow curious about one another, the phenomenon reveals a surprising connection across distance and time. Makoto Shinkai's animated romance blends everyday comedy with fantasy and longing.",
    "Oppenheimer": "Physicist J. Robert Oppenheimer leads the Los Alamos team developing the first atomic bomb during World War II. The story follows the scientific race, the weapon's consequences and later political scrutiny of Oppenheimer. Christopher Nolan's drama examines ambition, responsibility and the difficult legacy of scientific discovery.",
}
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
        if parsed.path == "/movie":
            title = parse_qs(parsed.query).get("title", [""])[0]
            movie = next((item for item in MOVIES if item["title"].casefold() == title.casefold()), None)
            if not movie:
                self.send_error(404, "Movie not found")
                return
            safe = {key: html.escape(str(movie[key])) for key in ("title", "genre", "cast", "overview", "review", "year", "rating")}
            director, runtime = FILM_FACTS.get(movie["title"], ("Not listed", 0))
            safe["director"] = html.escape(director)
            safe["runtime"] = f"{runtime // 60}h {runtime % 60}m" if runtime else "Not listed"
            safe["writers"] = html.escape(FILM_WRITERS.get(movie["title"], "Not listed"))
            safe["expanded_plot"] = html.escape(MORE_PLOT.get(movie["title"], movie["overview"]))
            trailer_query = quote_plus(f"{movie['title']} {movie['year']} official trailer")
            trailer_url = f"https://www.youtube.com/results?search_query={trailer_query}"
            imdb_url = "https://www.imdb.com/find/?q=" + quote_plus(f"{movie['title']} {movie['year']}")
            page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{safe['title']} — Reel Good</title>
<style>body{{margin:0;background:radial-gradient(ellipse at 50% -20%,#34324a 0,transparent 55%),#10131d;color:#f5f4f0;font:16px/1.7 system-ui,sans-serif}}main{{max-width:900px;margin:5vh auto;padding:24px}}a{{color:#9ce3c0}}.card{{background:#191e2b;border:1px solid #2c3445;border-radius:20px;padding:clamp(22px,5vw,48px)}}.genre{{color:#9ce3c0;letter-spacing:.08em;text-transform:uppercase;font-size:13px}}.rating{{color:#f1c66d;font-weight:700}}.facts{{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px;margin:25px 0}}.fact{{background:#111620;border:1px solid #303747;border-radius:12px;padding:14px}}.fact small{{display:block;color:#a8afbf;font-size:12px;text-transform:uppercase;letter-spacing:.07em}}h2{{font-size:19px;margin:28px 0 6px}}.button{{display:inline-block;margin:18px 10px 0 0;padding:13px 18px;border-radius:10px;background:#9ce3c0;color:#14221d;text-decoration:none;font-weight:700}}.secondary{{background:#293245;color:#f5f4f0}}.back{{display:inline-block;margin-bottom:20px}}.note{{color:#a8afbf;font-size:12px;margin-top:20px}}</style></head><body><main><a class="back" href="/">← Back to recommendations</a><article class="card"><div class="genre">{safe['genre']}</div><h1>{safe['title']} <small>({safe['year']})</small></h1><p class="rating">★ {safe['rating']} / 10</p><section class="facts"><div class="fact"><small>Director</small>{safe['director']}</div><div class="fact"><small>Writers</small>{safe['writers']}</div><div class="fact"><small>Runtime</small>{safe['runtime']}</div><div class="fact"><small>Genres</small>{safe['genre']}</div></section><h2>Story synopsis</h2><p>{safe['expanded_plot']}</p><h2>Quick overview</h2><p>{safe['overview']}</p><h2>Cast</h2><p>{safe['cast']}</p><h2>What to expect</h2><p>{safe['review']}</p><a class="button" href="{trailer_url}" target="_blank" rel="noopener noreferrer">Find the trailer on YouTube ↗</a><a class="button secondary" href="{imdb_url}" target="_blank" rel="noopener noreferrer">IMDb credits & details ↗</a><p class="note">Runtime, director and writer credits are reference facts. Ratings and short viewing notes are from the original demo catalogue.</p></article></main></body></html>'''.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            return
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
