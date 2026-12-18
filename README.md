# Reel Good — Movie RAG Agent

This browser app uses the supplied 32 movie catalogue with Sentence Transformers embeddings, an in-memory ChromaDB vector collection, and a LangGraph agent powered by Gemini.

## Run from VS Code (Windows)

1. Open this complete folder in VS Code and open Terminal > New Terminal.
2. Install dependencies: `python -m pip install -r requirements.txt`
3. Create a Gemini API key in Google AI Studio. In PowerShell, set it for this terminal session: `$env:GOOGLE_API_KEY='paste-your-key-here'`
4. Start the app: `python movie_recommender.py`
5. The first start downloads the embedding model. The app opens in your browser when ready. Keep the terminal open.

Each new terminal needs the API key set again. Never commit or share your key. The movie index is rebuilt in memory at startup; the app runs locally and sends each prompt to Gemini.

## Files

- `movie_recommender.py` — embedding retrieval, ChromaDB, LangGraph/Gemini agent, local web server
- `movies.json` — catalogue extracted from the supplied source
- `index.html` — browser UI
- `requirements.txt` — Python packages
- `Run Movie Recommender.bat` — Windows launcher (expects `GOOGLE_API_KEY` already set)
