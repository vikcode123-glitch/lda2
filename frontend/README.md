# Lumi — Local Desktop Assistant (frontend M1–M10)
Copy the complete supplied Lumi_Assets folder into public/Lumi_Assets. Do not replace its tokens or icons.
Start FastAPI from the project root: python -m scripts.assistant_cli serve.
In frontend: npm install; npm run dev. Open http://127.0.0.1:5173.
Retrieve local access token using python -m scripts.assistant_cli token in the backend root. Paste into the connection form; no persistent token or Redux token state.
Tests: npm run build; npm run lint; npm test; npx playwright install chromium; npm run test:e2e.
Playwright uses synthetic responses only in tests. Frontend uses real backend data.
Settings API uses the known ConfigManager source precedence. Environment and .env overrides are read-only. Key presence is not provider verification. See [M10 shipping guide](docs/M10-shipping.md) for the production launcher, testing, monitoring, quality and backup instructions. Run `python -m scripts.start_lumi --build` from the backend root after installing frontend dependencies.
