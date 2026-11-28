# Aervana — Permanent Project Rules & Architecture Charter

> **Status:** Canonical Engineering Constitution (Created in Phase 0)  
> **Mandate:** Read this file completely before every development phase and every significant modification. Update only when an architectural or development rule is explicitly approved to change.

---

## 1. Project Overview

**Application:** Aervana  
**Tagline:** *Breathe Better. Live Brighter.*  
**Design Identity:** *Aervana Environmental Luxury* — premium climate-tech and wellness aesthetic combining luxury minimalism, subtle glassmorphism, Deep Forest Green & Emerald accents, Warm Ivory & Pure White backgrounds, refined typography, and clinical AQI telemetry rigor.  
**Core Purpose:** Aervana is an AI-powered environmental lifestyle assistant (not merely a passive AQI dashboard or generic chatbot) that combines real environmental data, household context, a deterministic Python decision engine, and Google Gemini natural-language explanations to guide families and communities through severe winter smog and urban air pollution.

---

## 2. Problem Statement

Create a GenAI-powered assistant that helps families and communities navigate severe winter smog and urban air pollution. The application must suggest low-emission daily routines, indoor air quality improvements, and sustainable alternatives tailored to users' locations and lifestyles, while clearly explaining the direct impact of their choices.

### Core Demonstration Pillars
1. **Smart, dynamic assistant** grounded in live/cached environmental context and user state.
2. **Logical decision-making** based on household sensitivity, home setup, location, and weather dispersion.
3. **Practical, real-world usability** across mobile, tablet, and desktop workflows.
4. **Clean, maintainable, secure, and well-tested code** ready for public GitHub submission and free-tier deployment.

---

## 3. Fixed Technology Stack

No dependency outside this stack or any paid/billing-dependent service may be introduced without explicit user approval.

| Layer | Approved Technologies |
| :--- | :--- |
| **Frontend** | React.js, Vite, Tailwind CSS, React Router, Axios, Recharts, Lucide React |
| **Maps** | React Leaflet + OpenStreetMap tiles |
| **Backend** | Python 3.10+, FastAPI, Pydantic (v2), Uvicorn |
| **Database** | MongoDB Atlas M0 Free Tier (512 MB), PyMongo |
| **AI / LLM** | Google Gemini API via Google AI Studio (`google-genai` official Python SDK) |
| **Environmental Data** | OpenAQ API v3 (measured station telemetry), Open-Meteo Air Quality, Weather Forecast & Geocoding APIs |
| **Testing** | Backend: `pytest`, `httpx` / FastAPI `TestClient`, `mongomock` (or isolated test DB); Frontend: `vitest`, `@testing-library/react`, `@playwright/test` (responsive + E2E) |
| **Deployment** | Render Free Tier (Backend Web Service + Frontend Static Site) |

---

## 4. Folder Structure

```text
Aervana/
├── .env.example
├── .gitignore
├── README.md
├── project_rules.md
├── evaluation_traceability.md
├── Global_Master_Prompt.txt
├── stitch_aervana_environmental_intelligence_platform/   # Design reference only (read-only)
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                      # FastAPI app factory, lifespan, middleware, routers
│   │   ├── core/
│   │   │   ├── config.py                # Pydantic BaseSettings from environment variables
│   │   │   ├── security.py              # Password hashing, JWT creation/verification, auth deps
│   │   │   ├── database.py              # MongoDB PyMongo client, DB handle, index initialization
│   │   │   ├── rate_limit.py            # Per-IP/user rate limiting safeguards
│   │   │   └── exceptions.py            # Standard error envelope & domain exceptions
│   │   ├── models/                      # Pydantic schemas (requests, responses, domain DTOs)
│   │   │   ├── common.py
│   │   │   ├── auth.py
│   │   │   ├── user.py
│   │   │   ├── household.py
│   │   │   ├── environment.py
│   │   │   ├── action_plan.py
│   │   │   ├── simulator.py
│   │   │   ├── ai.py
│   │   │   └── community.py
│   │   ├── services/
│   │   │   ├── external/
│   │   │   │   ├── openaq_client.py     # OpenAQ v3 async/httpx client + rate-limit header tracking
│   │   │   │   ├── openmeteo_client.py  # Open-Meteo Air Quality, Weather & Geocoding client
│   │   │   │   └── gemini_client.py     # Google GenAI SDK wrapper + retry/fallback logic
│   │   │   ├── engine/
│   │   │   │   ├── aqi_calculator.py    # Deterministic US EPA AQI breakpoint engine
│   │   │   │   ├── emissions.py         # Deterministic transport/lifestyle CO2e calculator
│   │   │   │   ├── dispersion.py        # Wind/humidity/hourly window analysis
│   │   │   │   ├── decision_engine.py   # Rule-based recommendation & conflict-resolution engine
│   │   │   │   └── indoor_advisor.py    # Ventilation, HEPA purifier & cooking exhaust advisor
│   │   │   ├── environment_service.py   # Cache-first aggregation, staleness & fallback orchestration
│   │   │   ├── action_plan_service.py   # Plan generation, persistence, status transitions
│   │   │   ├── ai_service.py            # Context assembly, prompt grounding, PII stripping, chat history
│   │   │   ├── auth_service.py
│   │   │   └── community_service.py
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── router.py
│   │   │       ├── auth.py
│   │   │       ├── profile.py
│   │   │       ├── environment.py
│   │   │       ├── action_plan.py
│   │   │       ├── indoor.py
│   │   │       ├── simulator.py
│   │   │       ├── ai.py
│   │   │       ├── community.py
│   │   │       └── health.py
│   │   └── utils/
│   │       ├── datetime_utils.py
│   │       └── geo.py                   # Haversine distance, grid key normalization
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── unit/
│   │   └── integration/
│   └── requirements.txt
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── public/
    │   └── assets/                      # Local brand logo, curated illustrations/photos
    ├── src/
    │   ├── main.jsx
    │   ├── App.jsx
    │   ├── router.jsx
    │   ├── styles/
    │   │   └── index.css                # Tailwind directives, font imports, tabular-nums helpers
    │   ├── api/
    │   │   ├── client.js                # Configured Axios instance, auth interceptors, error normalization
    │   │   ├── authApi.js
    │   │   ├── profileApi.js
    │   │   ├── environmentApi.js
    │   │   ├── actionPlanApi.js
    │   │   ├── simulatorApi.js
    │   │   ├── aiApi.js
    │   │   └── communityApi.js
    │   ├── context/
    │   │   ├── AuthContext.jsx
    │   │   └── LocationContext.jsx
    │   ├── hooks/
    │   ├── utils/
    │   │   ├── aqiHelpers.js            # Status badge mapping, formatting, timestamps
    │   │   └── formatters.js
    │   ├── components/
    │   │   ├── layout/                  # AppShell, Sidebar (260px), TopHeader, MobileBottomNav (5 tabs)
    │   │   ├── common/                  # StatusBadge, MetricCard, DataSourceTag, EmptyState, ErrorBanner
    │   │   ├── environment/             # AqiHeroCard, PollutantCard, TrendChart (Recharts), StationMap (Leaflet)
    │   │   ├── action-plan/             # ActionCard, TimelineSection, ExplanationDrawer
    │   │   ├── ai/                      # ConversationSidebar, StructuredAiCard, PromptChips, ChatInput
    │   │   └── simulator/               # CommuteForm, EmissionBars, MethodologyCard
    │   ├── pages/
    │   │   ├── LandingPage.jsx
    │   │   ├── LoginPage.jsx
    │   │   ├── RegisterPage.jsx
    │   │   ├── OnboardingPage.jsx
    │   │   ├── OverviewPage.jsx
    │   │   ├── AirQualityPage.jsx
    │   │   ├── DailyActionPlanPage.jsx
    │   │   ├── AiAssistantPage.jsx
    │   │   ├── ImpactSimulatorPage.jsx
    │   │   ├── CommunityPage.jsx
    │   │   └── ProfileSettingsPage.jsx
    │   └── tests/
    │       ├── unit/
    │       └── e2e/                     # Responsive viewport & workflow Playwright specs
```

---

## 5. System Architecture

Aervana follows a **clean three-tier decoupled architecture** with strict separation between data ingestion, deterministic reasoning, and LLM narrative synthesis:

1. **Presentation Layer (React SPA):**
   - Public Marketing Landing + Authenticated App Shell.
   - Communicates exclusively with the FastAPI backend via Axios over `/api/v1/*`.
   - Zero API keys, zero raw pollutant-to-AQI heuristics hardcoded as source of truth; displays data provenance, timestamps, and stale/demo indicators returned by the backend.
2. **Application & Intelligence Layer (FastAPI + Python Decision Engine):**
   - **API Routers** handle HTTP validation (Pydantic), auth dependency resolution, and response serialization only—no business logic in route handlers.
   - **Environment Orchestrator** queries MongoDB cache first; if stale/missing, fetches OpenAQ v3 (station measurements) and Open-Meteo (Air Quality + Weather Forecast) concurrently via `httpx.AsyncClient`, normalizes units, computes US EPA AQI deterministically, and persists cached snapshots with provenance flags.
   - **Deterministic Decision Engine** evaluates environmental state + household profile to generate prioritized daily actions, indoor ventilation/purifier guidance, and commute impact figures.
   - **Gemini Synthesis Layer** receives **already computed** telemetry, rule outputs, and anonymized household traits to generate clear, empathetic explanations and conversational responses.
3. **Persistence Layer (MongoDB Atlas M0):**
   - Stores user accounts, household profiles, TTL-bounded environmental snapshots, daily action plans, commute impact simulations, sustainability logs, AI conversations, community challenges, and alerts.

---

## 6. Coding Conventions

- **Python (Backend):**
  - Follow PEP 8, 4-space indentation, explicit type annotations on all functions/methods, and `async def` for I/O-bound endpoints and `httpx` calls.
  - Keep functions single-purpose, shallowly nested, and under ~40–50 lines; extract reusable helpers.
  - Zero `print()` debugging in committed code—use structured Python `logging` (`INFO`/`WARNING`/`ERROR`) with correlation IDs and scrubbed secrets.
  - Never put business logic or raw MongoDB queries inside API route files.
- **JavaScript / React (Frontend):**
  - Functional components and custom hooks only; JSX in `.jsx` files.
  - Extract shared UI primitives into `components/common/` before duplicating card, badge, or form markup.
  - Keep API calls isolated in `src/api/` and formatting/status mapping in `src/utils/`.
  - Avoid inline style blocks except where required by Leaflet/Recharts containers.

---

## 7. Naming Conventions

- **Python Files & Symbols:** `snake_case` for modules, functions, variables; `PascalCase` for classes and Pydantic models; `UPPER_SNAKE_CASE` for constants and emission/breakpoint tables.
- **React / JS Files & Symbols:** `PascalCase` for React components and page files (`OverviewPage.jsx`, `StatusBadge.jsx`); `camelCase` for utilities, hooks (`useMediaQuery.js`), variables, and API functions; `UPPER_SNAKE_CASE` for static constants.
- **MongoDB Collections & Fields:** `snake_case` plural collection names (`users`, `family_profiles`, `preferences`, `revoked_tokens`, `environmental_snapshots`, `action_plans`, `impact_simulations`, `ai_conversations`, `community_challenges`, `challenge_participations`, `notifications`); `snake_case` document keys; ISO-8601 UTC timestamps (`datetime` in UTC).
- **API Routes:** Lowercase kebab-case nouns (`/api/v1/action-plan/today`, `/api/v1/indoor-advisor/guidance`), versioned under `/api/v1`.
- **Tailwind & CSS Tokens:** Use canonical semantic tokens (`primary`, `secondary`, `tertiary`, `surface`, `surface-container-lowest`, `outline-variant`, `soft-amber`, `warning-orange`, `critical-red`, `information-blue`) paired with the approved Forest Green, Emerald, Ivory, and White brand palette.

---

## 8. Frontend Standards (Stitch Reference Alignment)

All frontend components must adhere faithfully to the **Aervana Environmental Luxury** design system (layout structure, typography hierarchy, and semantic severity rigor from the Stitch prototypes combined with the approved Forest Green / Emerald / Ivory brand palette):

- **Color System (Canonical Tailwind Hexes):**
  - `primary`: `#123C32` (Deep Forest Green), `on-primary`: `#FFFFFF`, `primary-container`: `#E6F2ED`, `on-primary-container`: `#0B261F`
  - `secondary`: `#1E6F56` (Emerald), `on-secondary`: `#FFFFFF`, `secondary-container`: `#D3EBE2`, `on-secondary-container`: `#0C2E24`
  - `tertiary`: `#8AB09E` (Sage Mist), `tertiary-container`: `#DCECE4`, `on-tertiary-container`: `#102B22`
  - `surface`: `#F7F8F4` (Warm Ivory canvas), `surface-container-lowest`: `#FFFFFF` (Pure White card), `surface-container-low`: `#EEF1EC`, `surface-container`: `#E6F2ED`, `surface-container-high`: `#E1E6E0`
  - `on-surface`: `#18201D`, `on-surface-variant`: `#47524E`, `outline`: `#727D78`, `outline-variant`: `#E6EAE6`
  - Severity Semantics (NEVER decorative): Good (`#1E6F56` / `#E6F2ED`), Moderate (`#E9AA4A`), Sensitive Groups (`#E57B43`), Unhealthy/Critical (`#D9534F`), Info/Weather (`#4D7B8A`).
- **Typography:**
  - Display & Headlines: `Plus Jakarta Sans`
  - Interface Titles, Body & Labels: `Inter`
  - Telemetry, Timestamps, Formulas & Station IDs: `JetBrains Mono` + `tabular-nums`
- **Icons & Visuals:**
  - Use **Lucide React** icons cleanly mapped to the Stitch semantic iconography (active navigation items visually emphasized with `primary-container` pill + `primary` ink).
  - Use **Recharts** inside `ResponsiveContainer` for 24h/7d pollutant curves and weekly impact charts, maintaining the calm Stitch stroke/palette aesthetics.
  - Use **React Leaflet + OpenStreetMap** for interactive nearby station maps, with custom severity-colored station pins and explicit sample/live attribution.
  - Replace external `lh3.googleusercontent.com` prototype URLs with local static assets under `frontend/public/assets/`.
- **Shapes, Glassmorphism & Motion:**
  - Radii: `sm` 6px, `DEFAULT` 10px, `md` 12px, `lg` 16px, `xl` 20px, `full` 9999px.
  - Tonal surface layering + `1px` `outline-variant` borders; minimal ambient shadow (`0 1px 3px rgba(18,60,50,0.04)`).
  - Subtle glassmorphism applied purposefully to sticky navigation bars, floating preview strips, and overlay drawers (`bg-surface-container-lowest/85 backdrop-blur-md`).
  - Calm motion: `120ms ease-out` (`state-change`), `220ms cubic-bezier(0.2, 0, 0, 1)` (`surface-enter`). No decorative pulsing dots.
- **Voice & Transparency:**
  - Calm, non-alarmist tone; sentence case headings/labels; Title Case only for brand and primary nav items.
  - Always show units (`µg/m³`, `mg/m³`, `°C`, `km/h`, `kg CO₂`), timestamps, source labels, and explicit `Sample` / `Estimated` / `Unavailable` badges where applicable.

---

## 9. Backend Standards

- Structure FastAPI with modular `APIRouter`s under `/api/v1`, explicit `response_model` schemas on every endpoint, and dependency injection (`Depends(...)`) for DB handles, settings, services, and authenticated user context.
- Validate all incoming request payloads, query params, and external JSON responses with **Pydantic v2** (`Field` constraints, `Literal`/`Enum` types, `ge`/`le` bounds).
- Keep routes thin: validate -> call service -> return Pydantic response.
- Configure explicit CORS allowlist (`CORS_ORIGINS` env var; never wildcard `*` when credentials/auth headers are sensitive in production).
- Implement `/api/v1/health` reporting app status and non-secret dependency connectivity check (`mongodb`, configuration readiness).

---

## 10. Database Conventions (MongoDB Atlas M0)

- **Connection:** Single shared `MongoClient` initialized during FastAPI lifespan (`app/core/database.py`) with `serverSelectionTimeoutMS=5000` and bounded connection pool (`maxPoolSize=20`) suitable for M0 free tier limits.
- **Indexes:** Explicitly created at startup (idempotent `create_index`):
  - `users`: unique index on `email`.
  - `family_profiles`: unique index on `user_id`.
  - `preferences`: unique index on `user_id`.
  - `revoked_tokens`: unique index on `jti` + TTL index on `expires_at` (`expireAfterSeconds=0`).
  - `environmental_snapshots`: compound index `(location_key, fetched_at DESC)` + TTL index on `expires_at` (`expireAfterSeconds=0`) to keep M0 storage lean.
  - `action_plans`: unique compound index `(user_id, plan_date, location_key)`.
  - `impact_simulations`: compound index `(user_id, created_at DESC)`.
  - `sustainability_logs`: compound index `(user_id, date DESC)`.
  - `ai_conversations`: compound index `(user_id, updated_at DESC)`.
  - `community_challenges`: unique index on `slug`.
  - `challenge_participations`: unique compound index `(user_id, challenge_id)`.
  - `notifications`: compound index `(user_id, created_at DESC)` + TTL index on `expires_at`.
- **Integrity & Serialization:** Never return raw `ObjectId` or `password_hash` to clients; map `_id` cleanly to `id: str` in repository/service layer.

---

## 11. API Integration Standards (OpenAQ v3 & Open-Meteo)

- **OpenAQ API v3 (`https://api.openaq.org/v3`):**
  - **Important Feasibility Constraint:** OpenAQ v1 and v2 were permanently retired on January 31, 2025 (`410 Gone`). All integration MUST target **OpenAQ v3** using header `X-API-Key: <OPENAQ_API_KEY>`.
  - Respect `x-ratelimit-limit`, `x-ratelimit-remaining`, and `x-ratelimit-reset` headers; track remaining quota and avoid fan-out bursts.
  - OpenAQ `/v3/locations` can return inactive legacy stations (e.g., 2018 sensors) alongside live monitors; sort candidates by `datetimeLast.utc` descending before querying `/latest`, deduplicate duplicate sensors per parameter, and honor the 25 km maximum radius cap.
  - Only show stations returned by OpenAQ with valid WGS84 coordinates (or `[]` when no API key / no nearby active station exists). Never invent station coordinates or measurements.
  - Handle sensor gaps gracefully: if a pollutant (e.g., CO or SO₂) is absent or stale (> 6 hours), fall back only to clearly labeled regional Open-Meteo CAMS data or mark `is_available: false` and render `"—"` / `"Measurement unavailable"`.
- **Open-Meteo APIs (`air-quality-api.open-meteo.com/v1/air-quality`, `api.open-meteo.com/v1/forecast`, `geocoding-api.open-meteo.com/v1/search`):**
  - Note: Open-Meteo Air Quality requires the dedicated `air-quality-api.open-meteo.com` subdomain (`api.open-meteo.com/v1/air-quality` returns HTTP 404).
  - Free tier requires no API key, uses CC BY 4.0 attribution (`"Open-Meteo (Copernicus CAMS & National Weather Models)"`), and restricts free usage to non-commercial applications.
  - **Shared-IP Rate Limit Mitigation (Render):** Open-Meteo enforces 600 req/min, 5,000 req/hr, and 10,000 req/day per IP; Render free tier shares outbound IPs. Therefore:
    - Always round location coordinates to 2 decimal places (`~1.1 km` grid `location_key`) before querying/caching.
    - Enforce **15–30 minute MongoDB + in-memory TTL caching** on environmental snapshots and **24-hour caching** on geocoding results.
    - Use `httpx.AsyncClient` with explicit timeouts (`connect=4s, read=8s`) and bounded retries (max 2 on transient `5xx`/network).
    - On `429` or upstream timeout, serve the most recent cached snapshot flagged `is_stale: true` with original timestamp; only fall back to explicitly labeled `is_demo: true` illustrative snapshots if zero cached/live data exists.

---

## 12. Gemini Integration Standards

- Use the official **`google-genai`** Python SDK (`from google import genai`) configured with `GEMINI_API_KEY` from backend environment variables.
  - Primary model & ordered fallback chain (`GEMINI_MODEL` + `GEMINI_FALLBACK_MODELS`): `gemini-4-hydrogen` -> `gemini-3.8-flash` -> `gemini-3.6-flash` -> `gemini-3.5-flash-lite` -> `gemini-3.1-flash-lite` -> `gemini-3-flash-preview` -> `gemini-2.5-flash` -> `gemini-2.5-flash-lite`.
- **Resilience:** Automatically step sequentially across the ordered Gemini fallback chain on `429 RESOURCE_EXHAUSTED`, `404`, `503`, timeouts, or invalid JSON within bounded latency, then gracefully fall back to deterministic Python templates if all models fail or no API key is configured.
- **Strict Grounding & Responsibility Boundary:**
  - **Python computes all numbers:** AQI, pollutant thresholds, CO₂e savings, distances, priority scores, and rule selections are computed deterministically BEFORE calling Gemini.
  - **Gemini synthesizes language:** Gemini explains *why* a rule applies, tailors tone for household composition, and answers conversational follow-up questions in structured JSON/markdown matching the Stitch `ai_assistant` response layout (`badge`, `short_answer`, `environmental_context`, `recommended_actions`, `why_it_matters`).
  - **Never ask Gemini to invent** live AQI values, station readings, emission factors, or medical diagnoses.
  - **Prompt Privacy (Free Tier Compliance):** Because Google AI Studio free-tier inputs may be reviewed to improve Google products, **never** transmit user emails, passwords, full names, or precise street addresses to Gemini—pass only city/zone name, generalized household age/sensitivity traits (e.g., `"1 child (6-10), 1 senior (65+), asthma sensitivity"`), and computed telemetry.
  - **Resilience:** Implement exponential backoff on `429 RESOURCE_EXHAUSTED` (max 2 short retries within HTTP budget) and a deterministic template-based fallback response so the AI Assistant and Action Plan Explanations always degrade gracefully if quota is exhausted or offline.
  - **Guardrails:** Instruct Gemini to provide calm, non-alarmist environmental hygiene guidance and include a non-medical disclaimer when health sensitivities are discussed.

---

## 13. Decision-Engine Logic

The Python decision engine (`backend/app/services/engine/`) operates deterministically across 4 modules:
1. **AQI & Pollutant Classifier (`aqi_calculator.py`):** Evaluates raw concentrations, computes US EPA sub-indices, determines dominant pollutant and severity tier (`0..5` -> `good`, `moderate`, `sensitive`, `unhealthy`, `very_unhealthy`, `hazardous`), and marks incomplete datasets transparently.
2. **Dispersion & Window Analyzer (`dispersion.py`):** Inspects 24h hourly PM2.5/PM10 forecast + wind speed (`km/h`) + humidity (`%`) to detect stagnation/inversion risk (e.g., wind < `8 km/h` + high morning PM2.5) and identify optimal 1–2 hour afternoon outdoor/ventilation windows.
3. **Household Rule Evaluator & Conflict Resolver (`decision_engine.py` & `indoor_advisor.py`):**
   - Evaluates household sensitivity multiplier (`child`, `senior`, `respiratory/cardiovascular`, `pregnancy`) against current & forecasted AQI tiers.
   - Generates candidate actions across 4 slots (`morning`, `afternoon`, `evening`, `night`) and 4 categories (`indoor_air`, `outdoor_activity`, `commute`, `family_protection`).
   - Resolves contradictory advice deterministically (e.g., if ambient AQI > `150`, suppress open-window ventilation unless paired with low-AQI window + HEPA purge; prioritize transit/masking for commuters).
   - Assigns each action a deterministic `rule_id`, `priority` (`high`/`medium`/`low`), `reason` (citing exact numbers), `estimated_minutes`, `target_groups`, and `estimated_co2_saved_kg` where applicable.
4. **Commute & Lifestyle Impact Engine (`emissions.py`):** Computes deterministic before/after carbon footprints and comparative breakdowns.

---

## 14. Environmental Calculation Standards

1. **US EPA AQI Standard (40 CFR Part 58 Appendix G):**
   - Piecewise linear interpolation:
     $$I_p = \frac{I_{\text{Hi}} - I_{\text{Lo}}}{BP_{\text{Hi}} - BP_{\text{Lo}}}(C_p - BP_{\text{Lo}}) + I_{\text{Lo}}$$
   - Overall AQI = `round(max(valid_sub_indices))`; `dominant_pollutant` = pollutant yielding maximum sub-index.
   - Always label both the raw pollutant concentration (e.g., `PM2.5: 50.4 µg/m³`) and the calculated `US EPA AQI` (e.g., `138`) separately—never conflate concentration with index value.
2. **Transport Emission Factors (DEFRA / US EPA Passenger Transport Averages, `kg CO₂e / passenger-km`):**
   - Petrol car (single occupancy): `0.192`
   - Diesel car (single occupancy): `0.171`
   - Carpooling (2 occupants): `0.096`
   - Electric vehicle (grid mix average): `0.065`
   - Public transport / Metro: `0.035`
   - Cycling / Walking: `0.000`
3. **Commute Savings Formulas:**
   - $\text{Weekly Avoided (kg)} = \max(0, EF_{\text{base}} - EF_{\text{alt}}) \times D_{\text{daily}} \times N_{\text{days}}$
   - $\text{Monthly Avoided (kg)} = \text{Weekly Avoided} \times 4.33$
   - $\text{Yearly Avoided (kg)} = \text{Weekly Avoided} \times 52$
4. **Scientific Boundary Rule:** Clearly separate **carbon emissions (`kg CO₂e` avoided)**, **local pollutant emissions**, **personal exposure (`µg/m³` inhaled/mitigated)**, and **ambient neighborhood AQI**. Never claim that one individual's trip directly lowers neighborhood AQI.

---

## 15. Security Rules

- Store all secrets (`MONGODB_URI`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `OPENAQ_API_KEY`) strictly in backend `.env` (Render environment variables in production). Never expose secrets in `frontend/` or commit `.env` files.
- Hash passwords using Argon2id (`pwdlib` / `argon2-cffi`) or `bcrypt` (work factor >= 12); never log or return password hashes.
- Issue signed HS256 JWT tokens with explicit `exp` (short-lived access token, e.g., 60 min, plus refresh/session handling or secure re-auth) and verify `sub` & user existence on protected routes.
- Enforce strict authorization: every profile, action plan, simulation, sustainability log, notification, and AI conversation query MUST filter by `user_id == current_user.id` (IDOR prevention).
- Enforce Pydantic input validation (`min_length`, `max_length`, numeric bounds, prompt length limits <= 1,500 chars) to protect against malformed inputs and prompt-stuffing/DoS.
- Apply rate limiting on `/api/v1/auth/*` (brute-force protection) and `/api/v1/ai/*` (Gemini quota protection).
- Avoid `dangerouslySetInnerHTML`, `eval()`, or unescaped HTML rendering in React (especially for Gemini responses—render structured fields or sanitized markdown safely).
- Configure CORS explicitly via `CORS_ORIGINS` and add secure response headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`).

---

## 16. Performance Rules

- **Cache-First Environmental Data:** Avoid redundant upstream API calls using coordinate-rounded grid keys (`0.01°` ~ 1.1 km) and 15–30 minute snapshot TTL in MongoDB + optional small in-memory LRU cache (`cachetools` / dict with TTL).
- **Concurrent Upstream Fetching:** Use `asyncio.gather` with `httpx.AsyncClient` so OpenAQ v3, Open-Meteo Air Quality, and Open-Meteo Weather run in parallel rather than sequentially.
- **Database Efficiency (M0 Free Tier):** Project only needed fields, paginate conversation/simulation lists (`limit <= 50`), enforce TTL expiration on transient `environmental_snapshots` and `notifications`, and reuse a single `MongoClient`.
- **Frontend Performance:** Route-based code splitting (`React.lazy` + `Suspense`), memoized chart/map transforms, and debounced location search (`>= 300ms`) and simulator sliders.

---

## 17. Error Handling

- **Uniform Backend Error Envelope:** Every `4xx`/`5xx` API response must return a structured JSON envelope:
  ```json
  {
    "error": {
      "code": "RESOURCE_NOT_FOUND",
      "message": "Human-readable calm explanation without stack traces.",
      "details": null
    }
  }
  ```
- **Never Leak Internals:** Suppress raw Python tracebacks, DB connection strings, and third-party API keys in production responses.
- **Graceful Degradation:**
  - Missing pollutant sensor -> show `"Measurement unavailable"` (`is_available: false`) without crashing AQI calculation if another primary pollutant is valid.
  - Upstream OpenAQ failure -> fall back to Open-Meteo Air Quality + cached data with explicit source attribution.
  - Gemini failure / `429` -> return deterministic structured fallback advice derived directly from the Python decision engine with a gentle notice.
- **Frontend Resilience:** React ErrorBoundary around main routes, inline retry actions, optimistic/rollback state handling on action checklist toggles, and distinct loading skeletons vs. empty states vs. error banners.

---

## 18. Responsive Design (Mandatory Cross-Device Standard)

> **CRITICAL RULE:** Every UI modification—no matter how small (element, component, page, navigation, chart, map, form, card, modal, drawer, table, or layout)—**MUST be validated on mobile, tablet, and desktop** before the task can be marked complete.

- **Mandatory Validation Widths:**
  - **Mobile:** `320px`, `360px`, `375px`, `390px`, `430px`
  - **Tablet:** `768px` (and portrait/landscape)
  - **Desktop:** `1024px`, `1280px`, `1440px`, `1920px`
- **Architectural Breakpoints & Layouts:**
  - **Mobile (`320px–767px`):** Dedicated single-column stacked layout (never shrink desktop layouts), compact sticky top header, and sticky 5-tab bottom navigation bar (`Home`, `Air Quality`, `My Plan`, `AI`, `Profile`) with `min-h-[44px]` touch targets.
  - **Tablet (`768px–1023px`):** 2-column adaptive content grids with compact collapsible navigation drawer / tablet top nav.
  - **Desktop (`1024px+`):** Persistent `260px` left sidebar + fluid main area (`max-w-[1360px]` inside app shell, `max-w-[1200px]` on marketing landing).
- **Zero-Defect Gates:** Zero horizontal overflow (`scrollWidth <= innerWidth`), zero clipped or overlapping text/badges, `min-h-[44px]` interactive controls on touch devices, responsive Recharts `ResponsiveContainer`, and bounded Leaflet map heights across breakpoints.

---

## 19. Accessibility (WCAG 2.1 AA Target)

- Never communicate AQI severity or task priority by color alone—always pair with text labels, units, and icons.
- Semantic HTML landmarks (`<header>`, `<nav>`, `<main>`, `<aside>`, `<article>`, `<footer>`) and proper heading hierarchy (`h1` -> `h2` -> `h3`).
- Explicit `aria-label` on icon-only buttons (notifications, send, close drawer), `<label>` associations on all form inputs/sliders/checkboxes, and visible focus rings (`focus-visible:ring-2 focus-visible:ring-secondary`).
- Minimum contrast >= 4.5:1 for normal text and >= 3:1 for large text/UI borders (note: amber/orange status badges use dark `#191B22` `on-surface` text on tinted `/15` or `/20` surfaces for high legibility).
- Full keyboard navigation for location switcher, modals/drawers (`Escape` closes, focus trapped), checklist items, and simulator sliders.

---

## 20. Testing

- **Backend Testing (`pytest`):**
  - **Unit tests:** US EPA AQI breakpoint boundary cases, incomplete/missing sensor handling, dispersion window scoring, household decision-engine rules & conflict resolution, emission calculation accuracy, and prompt PII sanitization.
  - **Integration tests:** FastAPI `TestClient` tests with mocked MongoDB (`mongomock`) and mocked external HTTP clients (`respx`/`httpx.MockTransport`) covering auth, IDOR protection, cache hit/miss/stale fallback, action plan CRUD, simulator persistence, and Gemini fallback.
- **Frontend Testing (`Vitest` + `React Testing Library` + `Playwright`):**
  - **Unit/Component tests:** AQI badge rendering, unavailable-pollutant state, action completion toggle, simulator formula sync, chat prompt submission & structured card rendering.
  - **Responsive & E2E tests (Playwright):** Automated viewport sweeps across `320, 360, 375, 390, 430, 768, 1024, 1280, 1440, 1920` asserting `document.documentElement.scrollWidth <= window.innerWidth`, navigation visibility, and core user journeys.
- **Honesty Rule:** Never claim a feature works or tests pass unless actually executed after the final edit with observed passing output.

---

## 21. Deployment (Render Free Tier)

- **Backend Service:** Render Web Service (Python runtime), build `pip install -r requirements.txt`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- **Frontend Service:** Render Static Site, build `npm ci && npm run build`, publish `dist/`, with SPA rewrite rule (`/* -> /index.html`).
- **Environment Configuration:** Inject `VITE_API_BASE_URL` at frontend build time; configure `MONGODB_URI`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `OPENAQ_API_KEY`, `CORS_ORIGINS`, `ENVIRONMENT=production` on backend service.
- **Free Tier Awareness:** Account for Render cold-start spin-down (health check endpoint + graceful frontend loading state during backend wake-up) and shared outbound IP caching for Open-Meteo.

---

## 22. GitHub Submission Standards

- Clean public repository with zero committed secrets, `.env`, `node_modules`, `__pycache__`, or private user data.
- Root `.gitignore` covering Python, Node/Vite, Playwright artifacts, IDE files, and `.env*` (except `.env.example`).
- Root `.env.example` documenting every required and optional variable with safe placeholders.
- Clear commit history aligned with development phases.

---

## 23. Documentation Standards

- Root `README.md` must document: chosen vertical, problem statement, system architecture & data flow, decision-engine logic, environmental standards & assumptions, setup & local run instructions (backend + frontend), environment variables, API endpoints summary, MongoDB schema overview, testing commands, and Render deployment guide.
- FastAPI auto-generated OpenAPI (`/docs`, `/redoc`) kept accurate via complete Pydantic docstrings, examples, and response models.
- Phase completion reports follow the exact 13-item format required by `Global_Master_Prompt.txt`.
