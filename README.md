# RepoLearn

Turn any code repository into an interactive engineering lab: architecture summary, detected features, code-grounded interview Q&A, and a step-by-step sandbox with automated tests.

## Stack
- **Frontend**: React 18, Vite, TypeScript, React Router, Tailwind CSS, `@monaco-editor/react`
- **Backend**: Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, PyJWT, bcrypt, Anthropic SDK, Razorpay SDK
- **Database**: PostgreSQL (via `docker-compose.yml`) or SQLite for quick local runs

## 1. Environment Setup

Copy the example environment file into `backend/.env`:

```bash
cp .env.example backend/.env
```

- Leave `ANTHROPIC_API_KEY=` blank to run end-to-end with the seeded `express-notes-api` sample project.
- Leave `RAZORPAY_*` blank to demo billing via the clearly-labelled Mock Checkout modal.
- For PostgreSQL, set `DATABASE_URL=postgresql+psycopg://repolearn:repolearn@localhost:5432/repolearn` in `backend/.env`. For quick local runs, keep `DATABASE_URL=sqlite:///./repolearn.db`.

## 2. Database & Migrations

Start PostgreSQL with Docker Compose (optional if using SQLite):

```bash
docker compose up -d postgres
```

Run Alembic migrations and seed the demo account (`demo@repolearn.dev` / `DemoPass123!`):

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
```

## 3. Run the Backend

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

## 4. Run the Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## 5. Run Tests

Backend tests (auth, rate-limiting, pipeline JSON validation & retry, exercise verifier, sandbox runner, plan limits, and Razorpay webhook signatures):

```bash
cd backend
pytest -v
```

Frontend typecheck & production build:

```bash
cd frontend
npm run build
```

## 6. Optional Docker Sandbox Runner

To isolate student code execution inside throwaway `--network none` containers instead of `SubprocessRunner`:

```bash
docker build -f backend/Dockerfile.sandbox -t repolearn-sandbox:latest backend
```

Then set `RUNNER=docker` in `backend/.env`.
