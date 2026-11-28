# Aervana — *Breathe Better. Live Brighter.*

> A GenAI-powered, context-aware environmental lifestyle assistant that combines live neighborhood air quality, weather dispersion telemetry, household sensitivity rules, deterministic carbon-impact calculations, and Google Gemini explanations to help families navigate severe winter smog and urban air pollution.

---

## 1. Project Overview

**Aervana** is a full-stack environmental intelligence and sustainable lifestyle web application designed for individuals, parents, commuters, and households living in urban areas affected by recurring smog, high PM2.5/PM10 episodes, and heavy traffic pollution. Instead of offering only a passive AQI dashboard or an ungrounded chatbot, Aervana combines live monitoring station measurements, atmospheric dispersion context, household equipment and routine data, deterministic Python rules, and schema-validated Google Gemini explanations.

---

## 2. Chosen Vertical

**Environmental Sustainability & Personal Urban Air-Quality Lifestyle Assistant (Climate-Tech & Household Wellness).**

---

## 3. Problem Statement

Urban residents and families face recurring severe air-pollution events—especially winter thermal inversions and peak-hour corridor smog—without practical, personalized guidance:

- Public AQI numbers rarely explain *what* a specific household (e.g., young children, older adults, remote workers vs. daily car commuters, homes with or without HEPA filtration) should actually do across morning, afternoon, evening, and night.
- Raw pollutant concentrations (`µg/m³`, `mg/m³`) and composite AQI indices are frequently confused or missing without clear explanations.
- Generic AI chatbots often invent air quality readings, omit data freshness warnings, or confuse personal carbon footprint reductions with direct neighborhood AQI drops.

---

## 4. Proposed Solution

Aervana integrates real atmospheric data, deterministic Python reasoning, and grounded GenAI into one responsive workspace featuring:

1. **Live Air Quality & Weather Explorer:** Real OpenAQ v3 station discovery mapped with React Leaflet + OpenStreetMap, US EPA AQI calculation, 6 tracked pollutants (`PM2.5`, `PM10`, `NO₂`, `O₃`, `SO₂`, `CO`), 24-hour / 7-day trends, and weather dispersion conditions.
2. **Context-Aware Decision Engine (*My Plan*):** Deterministic rule evaluation across household sensitivity, home filtration/exhaust, daily commute, outdoor habits, preferences, and prior completion history, enhanced with schema-validated Gemini explanations and practical alternatives.
3. **Context-Aware AI Assistant:** Persistent multi-thread conversational advisor grounded strictly in live/cached telemetry, household profile, active recommendations, and deterministic commute math, with PII stripped before external LLM calls.
4. **Sustainable Lifestyle Impact Simulator:** Reproducible transport, household electricity conservation, and plant-forward meal-swap CO₂e calculator paired with comparative Recharts visuals and documented methodology.
5. **Community Challenges, Goals & Analytics:** Honest activity tracking, cohort challenges, personal goals, unlocked achievement badges, and recommendation compliance history backed strictly by stored MongoDB records.

---

## 5. Approach & Logic

Aervana follows a **strict deterministic-first separation of concerns**:

1. **Ingest & Validate Telemetry:** Query MongoDB/L1 caches first; when expired or refreshed, fetch OpenAQ v3 stations and Open-Meteo air quality + weather forecasts concurrently (`asyncio.gather`), validate units (`µg/m³`, `mg/m³`, `ppb`, `ppm`), compute US EPA sub-indices, and tag freshness/staleness transparently.
2. **Evaluate Deterministic Rules & Math:** Python calculates AQI values, detects winter inversion / stagnation risks (`wind < 8 km/h`, low temperature, elevated PM2.5), resolves conflicting advice (e.g., never recommending open-window cross-ventilation when `AQI >= 151` or `PM2.5 >= 55.5 µg/m³`), and computes exact CO₂e emission differentials.
3. **Synthesize Language with Guardrails:** Google Gemini receives **only anonymized household traits + Python-verified telemetry/numbers**, must conform to strict Pydantic JSON schemas, and undergoes automated safety, medical-overclaim, and numeric consistency checks—falling back seamlessly to rich deterministic Python templates if quota is exhausted or guardrails reject output.

---

## 6. How the Assistant Works

The conversational assistant (`backend/app/services/ai_service.py`) supports persistent multi-thread chat with context-prioritized starter suggestions covering seven core user intents:

- *"How is air quality in my location?"*
- *"What should my family do today?"*
- *"Should I plan outdoor exercise?"*
- *"How can I improve indoor air quality?"*
- *"What alternatives can I use for commuting?"*
- *"Why is PM2.5 important?"*
- *"How should I plan my day during winter smog?"*

**Execution Flow per Turn:**
1. Validates prompt length (`2–1,500` chars) and authenticates ownership of the thread.
2. Assembles 8 live context inputs (location, live/cached AQI snapshot, weather forecast, family profile, user preferences, today's plan actions, calculated commute savings, and the latest 6 turns).
3. Strips direct PII (`email`, `full_name`, `user_id`) via `build_anonymized_prompt_context`.
4. Calls `GeminiClient.generate_structured_json` across an ordered fallback model chain and validates output against unsafe ventilation/exercise advice, medical diagnosis/cure claims, and fabricated AQI figures when data is missing.
5. Persists structured assistant cards (short answer, factual environmental line, recommended steps, rationale, follow-up chips, source attribution, non-medical disclaimer) capped cleanly at 60 turns per thread for MongoDB Atlas M0 efficiency.

---

## 7. Context-Aware Decision-Making

The Python decision engine (`backend/app/services/engine/`) processes **10 dimensions** (`context_processor.py`, `env_validator.py`, `decision_engine.py`):

1. **User Location** (`latitude`, `longitude`, neighborhood label)
2. **Air Quality Data** (`AQI` tier `0–5`, `PM2.5`, `PM10`, dominant pollutant)
3. **Weather & Dispersion** (temperature, humidity, wind speed/direction, precipitation, 24h best outdoor window, stagnation & cold-inversion flags)
4. **Family Profile** (household size, `infants_toddlers`, `children`, `adults`, `older_adults`, `sensitive_respiratory`)
5. **Work / Study Routine** (remote/WFH vs. office/hybrid commuters)
6. **Transportation Habits** (mode, round-trip distance, weekly commute days)
7. **Outdoor Activity Habits** (morning walk, evening walk, outdoor fitness, kids' play, mostly indoors)
8. **Indoor Environment** (home type, HEPA purifier count, kitchen exhaust availability)
9. **User Preferences** (temperature unit `°C`/`°F`, alert threshold, notifications, privacy minimal mode)
10. **Previous Action Outcomes** (prior completed/skipped rules from recent plans adjust recommendation scoring)

Actions are bucketed into `morning`, `afternoon`, `evening`, and `night` slots across seven categories (`pollution_daily_routine`, `indoor_air`, `outdoor_activity`, `transportation`, `sustainable_lifestyle`, `family_precautions`, `weather_planning`). Missing or stale (`> 180` min) feeds trigger conservative exposure guards rather than fabricated safety claims.

---

## 8. Architecture

Aervana is structured as a decoupled three-tier application that can run as dual local dev servers or as a **single unified web service** in production (`backend/app/main.py` serving the built Vite SPA in `frontend/dist/` alongside `/api/v1/*`):

```text
                        ┌───────────────────────────────────────┐
                        │        Browser (React 18 SPA)         │
                        │  Tailwind CSS · Recharts · Leaflet    │
                        └───────────────────┬───────────────────┘
                                            │ HTTPS (Same-Origin /api/v1/*)
                        ┌───────────────────▼───────────────────┐
                        │     Single Web Service (Render)       │
                        │  FastAPI + Uvicorn                    │
                        │  ├── Static SPA Serving (frontend/dist│
                        │  ├── Auth / Security / Rate Limit     │
                        │  ├── L1 Cache + Single-Flight Lock    │
                        │  ├── Deterministic Engine + Calculators│
                        │  └── Guardrailed Gemini Client        │
                        └───┬───────────────┬───────────────┬───┘
                            │               │               │
         ┌──────────────────▼──┐   ┌────────▼────────┐   ┌──▼───────────────────┐
         │   MongoDB Atlas M0  │   │ OpenAQ API v3 & │   │ Google Gemini API    │
         │   (PyMongo + TTL    │   │ Open-Meteo APIs │   │ (google-genai SDK    │
         │    Indexes)         │   │ (Async httpx)   │   │  8-model fallback)   │
         └─────────────────────┘   └─────────────────┘   └──────────────────────┘
```

---

## 9. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React `18.3.1`, Vite `5.4.x`, Tailwind CSS `3.4.15`, React Router `6.28.0`, Axios `1.7.9`, Recharts `2.13.3`, React Leaflet `4.2.1` + Leaflet `1.9.4`, Lucide React `0.460.0` |
| **Backend** | Python `3.10+`, FastAPI `0.111.0`, Uvicorn `0.29.0`, Pydantic `2.13.4`, Pydantic Settings `2.14.2`, HTTPX `0.28.1` |
| **Database** | MongoDB Atlas M0 Free Tier (`pymongo==4.17.0`) with TTL and lookup indexes |
| **Auth & Security** | Argon2id (`argon2-cffi==25.1.0`), HS256 JWT (`python-jose==3.5.0`) with `jti` revocation |
| **AI Synthesis** | Google Gemini API via official `google-genai==2.33.0` SDK |
| **External Telemetry** | OpenAQ API v3, Open-Meteo Air Quality, Weather Forecast & Geocoding APIs, OpenStreetMap tiles |
| **Testing** | Backend: `pytest==9.1.1`; Frontend: `vitest`, `@testing-library/react`, `jsdom` |
| **Hosting** | Single Free Tier Web Service on Render (`render.yaml`) |

---

## 10. Environmental API Integration

- **OpenAQ API v3 (`https://api.openaq.org/v3`):** Authenticates via `X-API-Key`, discovers stations within a bounded 25 km radius, sorts candidates by `datetimeLast` descending to prioritize active sensors over retired monitors, deduplicates sensors per parameter, tracks `x-ratelimit-*` headers, and returns only stations with valid WGS84 coordinates (never synthetic monitors).
- **Open-Meteo APIs (CC BY 4.0 attribution):**
  - Air Quality: `https://air-quality-api.open-meteo.com/v1/air-quality` (`pm2_5`, `pm10`, `nitrogen_dioxide`, `sulphur_dioxide`, `ozone`, `carbon_monoxide`, plus 7-day/24h hourly series)
  - Weather Forecast: `https://api.open-meteo.com/v1/forecast` (temperature, apparent temperature, humidity, precipitation, WMO code, wind speed & direction, 12-hour forecast)
  - Geocoding: `https://geocoding-api.open-meteo.com/v1/search` (cached in-memory for 24 hours)
- **Quota & Reliability Controls:** Coordinates are snapped to ~1.1 km (`0.01°`) grid keys; concurrent reads share a per-zone `asyncio.Lock` single-flight guard backed by a 120s L1 memory cache and 20-minute MongoDB TTL snapshots; upstream timeouts serve cached stale snapshots transparently rather than fabricating data.

---

## 11. Gemini Integration

Implemented in `backend/app/services/external/gemini_client.py` using the official `google-genai` async SDK:

- **Ordered Fallback Chain:** Steps automatically across configured models on `429 RESOURCE_EXHAUSTED`, `404`, `503`, timeouts, or invalid JSON within bounded latency budgets:
  1. `gemini-4-hydrogen`
  2. `gemini-3.8-flash`
  3. `gemini-3.6-flash`
  4. `gemini-3.5-flash-lite`
  5. `gemini-3.1-flash-lite`
  6. `gemini-3-flash-preview`
  7. `gemini-2.5-flash`
  8. `gemini-2.5-flash-lite`
- **Reasoning Budget Optimization:** Applies `ThinkingConfig(thinking_level="low")` on Gemini 3+/4 non-lite models to keep chat and plan explanation latency responsive.
- **Deterministic Fallback:** If `GEMINI_API_KEY` is omitted, auth fails, or all fallback models exhaust quota, Aervana returns complete, context-accurate guidance generated deterministically in Python.

---

## 12. Impact Calculation Methodology

- **US EPA AQI (`aqi_calculator.py`):** Uses 40 CFR Part 58 Appendix G breakpoints including the 2024 revised `PM2.5` thresholds (`0.0–9.0 µg/m³` -> `0–50 Good`, `9.1–35.4` -> `51–100 Moderate`, `35.5–55.4` -> `101–150 Unhealthy for Sensitive Groups`, `55.5–125.4` -> `151–200 Unhealthy`, `125.5–225.4` -> `201–300 Very Unhealthy`, `225.5–325.4` -> `301–500 Hazardous`), converting `ppb`, `ppm`, `µg/m³`, and `mg/m³` cleanly and separating calculated index from raw pollutant mass concentration.
- **Emissions Engine (`emissions.py`, DEFRA / US EPA Passenger Averages in `kg CO₂e / passenger-km`):**
  - Petrol car (single occupant): `0.192`
  - Diesel car (single occupant): `0.171`
  - Carpooling (2+ occupants): `0.096` (or `0.192 * size_mult / passengers`)
  - Electric vehicle (`0.15 kWh/km` × grid carbon intensity): `0.065` base / dynamic (`0.10`, `0.433`, `0.71 kg CO₂e/kWh`)
  - Public transportation / Metro: `0.035`
  - Cycling / Walking: `0.000`
  - Vehicle size multipliers: Compact `0.85`, Standard `1.00`, Large SUV `1.25`
  - Plant-forward meal swap differential: `2.5 kg CO₂e / meal` (Poore & Nemecek 2018 / UN FAO conservative differential)
- **Scientific Boundary:** Simulator outputs explicitly separate **carbon emissions (`kg CO₂e` avoided)**, **local tailpipe exhaust**, **personal inhaled exposure**, and **ambient neighborhood AQI** (never claiming a single user's commute lowers city-wide AQI).

---

## 13. Assumptions

- Monthly and yearly CO₂e projections scale deterministic weekly savings by `4.33` weeks/month and `52` weeks/year.
- EV energy consumption assumes `0.15 kWh/km` average drivetrain efficiency across selectable utility grid mixes (`0.10`, `0.433`, or `0.71 kg CO₂e/kWh`).
- Open-Meteo regional CAMS values older than `180` minutes and OpenAQ station readings older than `360` minutes are flagged stale (`is_stale: true`).
- Community activity logs apply documented per-unit CO₂e weights (`active_travel`: `0.77`, `low_carbon_commute`: `1.54`, `energy_saving`: `1.30`, `zero_waste`: `0.35`, `daily_habits`: `0.50 kg CO₂e`) strictly to user-stored check-ins and completed actions.

---

## 14. Installation

### Prerequisites
- Python `3.10+`
- Node.js `18+` (recommended `20+`) and `npm`
- MongoDB Atlas M0 cluster connection string (free tier)
- Optional: OpenAQ v3 API key and Google AI Studio Gemini API key

### Setup
```bash
# 1. Clone repository
git clone https://github.com/rishiklucky/Aervana.git
cd Aervana

# 2. Install backend dependencies
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# 3. Install frontend dependencies
cd ../frontend
npm ci
cp .env.example .env
```

---

## 15. Environment Variables

Configure these in `backend/.env` locally or in the Render Web Service **Environment** panel:

| Variable | Required | Purpose | Example / Production Value |
| :--- | :---: | :--- | :--- |
| `ENVIRONMENT` | Yes | Controls runtime mode & strict secret enforcement | `production` (or `development` locally) |
| `MONGODB_URI` | Yes | MongoDB Atlas SRV connection string | `mongodb+srv://user:pass@cluster.mongodb.net/?retryWrites=true&w=majority` |
| `MONGODB_DB_NAME` | Yes | MongoDB database name | `aervana` |
| `JWT_SECRET_KEY` | Yes | >= 32-char random HS256 signing secret | Generate via `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `JWT_ALGORITHM` | No | Allowed: `HS256`, `HS384`, `HS512` | `HS256` |
| `JWT_EXPIRE_MINUTES` | No | Access token lifetime (minutes) | `60` |
| `CORS_ORIGINS` | Yes | Comma-separated explicit origins (no `*`) | `https://your-service.onrender.com` |
| `OPENAQ_API_KEY` | Recommended | Enables live OpenAQ v3 ground monitor readings | Your OpenAQ v3 key (gracefully degrades without it) |
| `GEMINI_API_KEY` | Recommended | Enables natural-language AI explanations & chat | Your Google AI Studio key (falls back deterministically if omitted) |
| `GEMINI_MODEL` | No | Primary Gemini model | `gemini-4-hydrogen` |
| `GEMINI_FALLBACK_MODELS` | No | Ordered comma-separated fallback model chain | `gemini-4-hydrogen,gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3-flash-preview,gemini-2.5-flash,gemini-2.5-flash-lite` |
| `ENV_CACHE_TTL_MINUTES` | No | Snapshot cache duration in MongoDB | `20` |
| `RATE_LIMIT_AUTH_PER_MINUTE` | No | Auth endpoint brute-force limit per IP/min | `15` |
| `RATE_LIMIT_AI_PER_MINUTE` | No | AI/explain endpoint quota limit per IP/min | `10` |
| `VITE_API_BASE_URL` | Build-time | API base path baked into React bundle | `/api/v1` (single service & Vite proxy) |
| `VITE_APP_NAME` | Build-time | Frontend display name | `Aervana` |

---

## 16. Running Frontend & Backend

### Development Mode (Hot Reload)
```bash
# Terminal 1 — FastAPI Backend (port 8000)
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2 — Vite React Dev Server (port 5173, proxies /api -> 8000)
cd frontend
npm run dev
```

### Single-Web-Service Mode (Production Mirror)
```bash
# From repository root:
npm ci --prefix frontend && npm run build --prefix frontend
uvicorn --app-dir backend app.main:app --host 0.0.0.0 --port 8000
```
When `frontend/dist/index.html` exists, FastAPI automatically serves static bundles at `/assets/*`, handles SPA deep-route fallbacks (`/` -> `/dashboard`, `/my-plan`, etc.), and serves `/api/v1/*` and `/docs` from a single process.

---

## 17. Testing

```bash
# Backend unit, integration, decision-engine, security, efficiency & deployment suites
cd backend
python -m pytest -v

# Frontend unit & component workflow suite + production build check
cd ../frontend
npm test
npm run build
```

Observed results after final changes:
- Backend: **`57 passed`** across `test_phase1` through `test_phase10`.
- Frontend: **`13 passed`** in Vitest + clean `vite build`.

---

## 18. Security

- **Password Storage:** Argon2id (`time_cost=2`, `memory_cost=65536`, `parallelism=2`) with constant-work dummy verification when an unknown email logs in to mitigate email-enumeration timing channels.
- **Session & Token Protection:** Signed HS256 JWT tokens with `sub`, `jti`, `iat`, and explicit expiration; logged-out `jti` values persist in `revoked_tokens` (MongoDB TTL-indexed); production configuration fails fast on weak or default `JWT_SECRET_KEY` values or `none` algorithm.
- **Data Access & Isolation:** Database queries exclude `password_hash` via projections (`{"password_hash": 0}`), reject cross-user IDOR attempts (`403 Forbidden`), and sanitize upstream validation/server errors into structured JSON envelopes without stack traces.
- **HTTP Hardening & Privacy:** Sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and `Cache-Control: no-store` on `/api/v1/auth` and `/api/v1/profile`; sliding-window rate limits guard auth, AI, and geocoding endpoints; Gemini prompts omit PII completely.

---

## 19. Application Views

Aervana provides 11 responsive views validated across `320px–1920px`:

- **Landing Page (`/`)**: Value proposition, architecture preview, and sign-in/register CTAs.
- **Auth & Onboarding (`/login`, `/register`, `/onboarding`)**: Show/hide password toggle, validation feedback, and 4-step household setup wizard.
- **Dashboard (`/dashboard`)**: Live US EPA AQI summary, household advisories, weather metrics, and 7-day trend bar chart.
- **Air Quality (`/air-quality`)**: 6 pollutant breakdown cards, US EPA breakpoint drawer, 24h/7d area chart, weather conditions, and interactive Leaflet OpenStreetMap monitoring stations map.
- **My Plan (`/my-plan`)**: Morning/afternoon/evening/night recommendations filterable by focus group, completion toggles, AI *Explain Why & Alternatives*, and action history.
- **AI Assistant (`/ai-assistant`)**: Persistent thread sidebar, context badges, structured answer cards, suggested follow-ups, and mobile keyboard-safe composer.
- **Impact Simulator (`/impact-simulator`)**: Commute mode comparison, electricity/diet inputs, comparative CO₂e charts, documented formulas, and saved scenarios.
- **Community & Analytics (`/community`)**: Real cohort challenges, personal sustainability goals, unlocked badges, check-in logger, and weekly/monthly progress charts.
- **Profile & Settings (`/settings`)**: Account management, full household profile editor, temperature unit & alert thresholds, and sign-out controls.

---

## 20. Deployment (Single Web Service on Render Free Tier)

### Step-by-Step Deployment Guide

1. **Prepare MongoDB Atlas (Free M0 Tier):**
   - Create an M0 Free cluster in MongoDB Atlas.
   - Create a database user with read/write access on the `aervana` database.
   - Under **Network Access**, allow connections from your Render service outbound IPs (or `0.0.0.0/0` for Render free tier dynamic egress).
   - Copy the SRV URI (`mongodb+srv://<username>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority`).

2. **Push Code to GitHub:**
   - Ensure `backend/.env` and `frontend/.env` are untracked (`git status` shows clean ignores) and push `main` to `https://github.com/rishiklucky/Aervana`.

3. **Create the Single Web Service on Render:**
   - Log in to [Render](https://render.com) -> **New +** -> **Web Service** (or **Blueprint** using the included [render.yaml](file:///c:/MRU/4-2/Aervana/render.yaml)).
   - Connect your GitHub repository (`rishiklucky/Aervana`), branch `main`, runtime **Python 3**, plan **Free**.
   - **Build Command:**
     ```bash
     pip install -r backend/requirements.txt && npm ci --prefix frontend && npm run build --prefix frontend
     ```
   - **Start Command:**
     ```bash
     uvicorn --app-dir backend app.main:app --host 0.0.0.0 --port $PORT
     ```
   - **Health Check Path:** `/api/v1/health`

4. **Set Production Environment Variables in Render:**
   - `ENVIRONMENT` = `production`
   - `PYTHON_VERSION` = `3.11.9`
   - `NODE_VERSION` = `20.18.0`
   - `VITE_API_BASE_URL` = `/api/v1`
   - `VITE_APP_NAME` = `Aervana`
   - `MONGODB_URI` = *(your Atlas connection URI)*
   - `MONGODB_DB_NAME` = `aervana`
   - `JWT_SECRET_KEY` = *(32+ byte random token)*
   - `JWT_ALGORITHM` = `HS256`
   - `JWT_EXPIRE_MINUTES` = `60`
   - `CORS_ORIGINS` = `https://<your-render-service>.onrender.com`
   - `OPENAQ_API_KEY` = *(your OpenAQ v3 API key)*
   - `GEMINI_API_KEY` = *(your Google AI Studio Gemini API key)*
   - `GEMINI_MODEL` = `gemini-4-hydrogen`
   - `GEMINI_FALLBACK_MODELS` = `gemini-4-hydrogen,gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3-flash-preview,gemini-2.5-flash,gemini-2.5-flash-lite`
   - `ENV_CACHE_TTL_MINUTES` = `20`
   - `RATE_LIMIT_AUTH_PER_MINUTE` = `15`
   - `RATE_LIMIT_AI_PER_MINUTE` = `10`

5. **Post-Deploy Verification:**
   - Open `https://<your-render-service>.onrender.com/api/v1/health` and confirm `status: "ok"` and `database.status: "connected"`.
   - Open `https://<your-render-service>.onrender.com/`, register a test account, verify dashboard telemetry, maps, plan generation, AI chat, simulator, and browser refresh on `/dashboard`.

---

## 21. Limitations

- **Free-Tier Cold Starts:** Render free-tier web services spin down after idle periods (~30–60s cold boot on the first request).
- **In-Process L1 Caches & Rate Limiters:** Single-process memory caches reset across service restarts and are not shared if horizontally scaled across multiple workers without Redis.
- **OpenAQ Regional Coverage:** Station availability depends on active local government/community sensors returning non-stale measurements within 25 km; sparse regions fall back transparently to Open-Meteo Copernicus CAMS modeled air quality.
- **Client Token Persistence:** JWT tokens reside in `localStorage` for SPA simplicity (`SecurityHeadersMiddleware` and zero raw HTML injection mitigate XSS risk).

---

## 22. Future Improvements

- Push/email advisory notifications wired to threshold crossings (`daily_summary_opt_in`).
- Redis-backed distributed rate limiting and shared L1 environmental caching for multi-worker deployments.
- Multi-day predictive air-quality alerts combining boundary-layer stagnation forecasts with household calendar routines.
- Internationalized air-quality standards selector alongside US EPA (`CPCB India`, `WHO Guidelines`, `EU CAQI`).
