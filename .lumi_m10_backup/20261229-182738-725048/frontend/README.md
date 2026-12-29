# Lumi — frontend milestone 1
Copy the complete supplied Lumi_Assets folder into public/Lumi_Assets. Do not replace its tokens or icons.
Start FastAPI from the project root: python -m scripts.assistant_cli serve.
In frontend: npm install; npm run dev. Open http://127.0.0.1:5173.
Retrieve local access token using python -m scripts.assistant_cli token in the backend root. Paste into the connection form; no persistent token or Redux token state.
Tests: npm run build; npm run lint; npm test; npx playwright install chromium; npm run test:e2e.
Playwright uses synthetic responses only in tests. Frontend uses real backend data.
Settings API uses the known ConfigManager source precedence. Environment and .env overrides are read-only. Key presence is not provider verification. Later screens are explicitly marked unavailable until their milestone.
