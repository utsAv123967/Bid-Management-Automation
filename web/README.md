# TM Web UI (Next.js + Tailwind)

## Run

1. Open terminal in this folder:
   - `cd web`
2. Install deps:
   - `npm install`
3. Start dev server:
   - `npm run dev`
4. Open:
   - `http://localhost:3000`

## Notes

- This Next.js app calls the Python pipeline via `python -m src.web_bridge`.
- Run from `web/` so the app can resolve the repo root correctly.
- Ensure your Python dependencies are installed in the root repo:
  - `pip install -r ../requirements.txt`
- If chatbot/summarizer uses OpenAI, set `OPENAI_API_KEY` in root `.env`.
