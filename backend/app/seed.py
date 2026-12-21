"""Seed data for the express-notes-api sample project and CLI seed script."""
from __future__ import annotations

import bcrypt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal, engine
from app.models import Exercise, Feature, Question, Repo, Step, UsageEvent, User

SAMPLE_TITLE = "express-notes-api"
SAMPLE_SOURCE_URL = "demo:express-notes-api"
SAMPLE_LANGUAGES = ["JavaScript", "Express"]
SAMPLE_FILE_COUNT = 38
SAMPLE_SUMMARY = (
    "A REST API for personal notes. Users register and log in with JWT, "
    "create and search notes, and are protected by a per-client rate limiter. "
    "Routes call services, services call a small data layer."
)
SAMPLE_ARCHITECTURE = "request → rateLimiter → authMiddleware → routes → services → db"

SAMPLE_FEATURES = [
    {
        "feature_key": "jwt-authentication",
        "title": "JWT authentication",
        "description": "Register, login and token checks",
        "files_involved": ["src/middleware/auth.js", "src/services/authService.js"],
    },
    {
        "feature_key": "notes-crud",
        "title": "Notes CRUD",
        "description": "Create, read, update, delete notes",
        "files_involved": ["src/routes/notes.js", "src/services/notesService.js"],
    },
    {
        "feature_key": "rate-limiter",
        "title": "Rate limiter",
        "description": "Per-client request limit with a time window",
        "files_involved": ["src/middleware/rateLimit.js"],
    },
    {
        "feature_key": "note-search",
        "title": "Note search",
        "description": "Keyword search with ranking",
        "files_involved": ["src/services/searchService.js"],
    },
]

SAMPLE_QUESTIONS = [
    {
        "feature_key": "jwt-authentication",
        "type": "conceptual",
        "difficulty": "easy",
        "question": "Why does the app verify the JWT in middleware instead of inside every route?",
        "answer": (
            "Middleware runs once for every protected route, so authentication stays in one place. "
            "Routes can then assume req.user exists, which avoids duplicated checks and the risk of forgetting one."
        ),
        "source_file": "src/middleware/auth.js",
        "line_start": 8,
        "line_end": 31,
        "validation_score": 0.96,
    },
    {
        "feature_key": "rate-limiter",
        "type": "trade-off",
        "difficulty": "medium",
        "question": "The rate limiter keeps counters in memory. What breaks when you run two server instances?",
        "answer": (
            "Each instance has its own counters, so a client can make up to max requests per instance. "
            "A shared store such as Redis fixes this, at the cost of a network call per request."
        ),
        "source_file": "src/middleware/rateLimit.js",
        "line_start": 4,
        "line_end": 27,
        "validation_score": 0.95,
    },
    {
        "feature_key": "rate-limiter",
        "type": "debugging",
        "difficulty": "medium",
        "question": "Users report they are never rate limited after a while. Which part of the limiter is the likely cause?",
        "answer": (
            "The window reset. If the stored start time is never refreshed after the window passes, "
            "or counters are never cleared, the logic stays in the wrong state. "
            "Check how now() is compared with the window start."
        ),
        "source_file": "src/middleware/rateLimit.js",
        "line_start": 14,
        "line_end": 22,
        "validation_score": 0.94,
    },
    {
        "feature_key": "rate-limiter",
        "type": "what-if",
        "difficulty": "hard",
        "question": "What happens if two requests from the same user arrive at the same moment?",
        "answer": (
            "In a single Node process the handlers run one at a time, so the count stays correct. "
            "With a shared store, a read-then-write on the counter can race, so you would need an atomic increment."
        ),
        "source_file": "src/middleware/rateLimit.js",
        "line_start": 10,
        "line_end": 18,
        "validation_score": 0.93,
    },
    {
        "feature_key": "jwt-authentication",
        "type": "conceptual",
        "difficulty": "easy",
        "question": "Why are passwords hashed with bcrypt rather than a fast hash like SHA-256?",
        "answer": (
            "bcrypt is deliberately slow and salted, which makes brute-forcing leaked hashes expensive. "
            "Fast hashes let attackers test billions of guesses per second."
        ),
        "source_file": "src/services/authService.js",
        "line_start": 12,
        "line_end": 24,
        "validation_score": 0.97,
    },
    {
        "feature_key": "note-search",
        "type": "trade-off",
        "difficulty": "hard",
        "question": "Search ranks notes by keyword count. What would you change to scale to 1M notes?",
        "answer": (
            "Move from scanning in application code to a database full-text index, or a search engine. "
            "Counting keywords per request is O(n) and will not scale."
        ),
        "source_file": "src/services/searchService.js",
        "line_start": 6,
        "line_end": 40,
        "validation_score": 0.92,
    },
]

RATE_LIMITER_SCAFFOLD = """function createLimiter(max, windowMs, now = Date.now) {
  // Step 1: return an object with an allow(key) method
  // Step 2: allow up to `max` calls per key
  // Step 3: start counting again once `windowMs` has passed
}
"""

RATE_LIMITER_REFERENCE = """function createLimiter(max, windowMs, now = Date.now) {
  const hits = new Map();
  return {
    allow(key) {
      const t = now();
      const h = hits.get(key);
      if (!h || t - h.start >= windowMs) {
        hits.set(key, { start: t, count: 1 });
        return true;
      }
      if (h.count >= max) return false;
      h.count++;
      return true;
    }
  };
}
"""

_NODE_LOAD_HELPER = """const fs = require("fs");
const vm = require("vm");
const assert = require("assert");
const code = fs.readFileSync("limiter.js", "utf8");
const sandbox = { Map, Date, console, module: { exports: {} }, exports: {} };
vm.runInNewContext(code + "\\n;globalThis.__exported = (typeof createLimiter === 'function' ? createLimiter : (module.exports.createLimiter || module.exports));", sandbox);
const createLimiter = sandbox.__exported;
assert.strictEqual(typeof createLimiter, "function", "Expected function createLimiter to be defined");
"""

RATE_LIMITER_STEPS = [
    {
        "order": 1,
        "title": "Return a limiter object",
        "instructions": "Create createLimiter so it returns an object with an allow method.",
        "hints": [
            "Your function must return something.",
            "Return an object literal with a method named allow.",
            "return { allow(key) { return true; } };",
        ],
        "test_code": _NODE_LOAD_HELPER + """
const limiter = createLimiter(2, 1000, () => 0);
assert.ok(limiter && typeof limiter === "object", "createLimiter must return an object");
assert.strictEqual(typeof limiter.allow, "function", "Returned object must have an allow(key) method");
console.log("Step 1 passed");
""",
    },
    {
        "order": 2,
        "title": "Limit requests per key",
        "instructions": "allow(key) should return true for the first max calls and false afterwards, tracked separately per key.",
        "hints": [
            "You need to remember a count for each key.",
            "Use a Map from key to a number.",
            "Increment on each call; return false once the count is over max.",
        ],
        "test_code": _NODE_LOAD_HELPER + """
const limiter = createLimiter(2, 1000, () => 100);
assert.strictEqual(limiter.allow("alice"), true, "1st request for alice should be allowed");
assert.strictEqual(limiter.allow("alice"), true, "2nd request for alice should be allowed");
assert.strictEqual(limiter.allow("alice"), false, "3rd request for alice exceeds max=2");
assert.strictEqual(limiter.allow("bob"), true, "bob has a separate counter and should be allowed");
assert.strictEqual(limiter.allow("bob"), true, "2nd request for bob should be allowed");
assert.strictEqual(limiter.allow("bob"), false, "3rd request for bob should be blocked");
console.log("Step 2 passed");
""",
    },
    {
        "order": 3,
        "title": "Reset after the window",
        "instructions": "Once windowMs has passed, a key should be allowed again. Use the injected now() for time.",
        "hints": [
            "Store when each key's window started.",
            "Compare now() - start with windowMs.",
            "If the window has passed, reset the count to 1 and the start to now().",
        ],
        "test_code": _NODE_LOAD_HELPER + """
let now = 1000;
const limiter = createLimiter(2, 500, () => now);
assert.strictEqual(limiter.allow("k1"), true);
assert.strictEqual(limiter.allow("k1"), true);
assert.strictEqual(limiter.allow("k1"), false);
now += 499;
assert.strictEqual(limiter.allow("k1"), false, "Should still be blocked before windowMs elapses");
now += 1;
assert.strictEqual(limiter.allow("k1"), true, "Should reset once windowMs has passed");
assert.strictEqual(limiter.allow("k1"), true, "Second call in new window should be allowed");
assert.strictEqual(limiter.allow("k1"), false, "Third call in new window should be blocked");
console.log("Step 3 passed");
""",
    },
]


def populate_sample_repo(db: Session, repo: Repo, title_override: str | None = None) -> Repo:
    """Populate a Repo record with the express-notes-api sample features, questions, and exercise."""
    repo.title = title_override or SAMPLE_TITLE
    repo.status = "ready"
    repo.progress_step = "Building exercises and verifying tests"
    repo.summary = SAMPLE_SUMMARY
    repo.architecture = SAMPLE_ARCHITECTURE
    repo.languages = list(SAMPLE_LANGUAGES)
    repo.file_count = SAMPLE_FILE_COUNT
    repo.error_message = None
    db.flush()

    feature_by_key: dict[str, Feature] = {}
    for idx, feat_data in enumerate(SAMPLE_FEATURES):
        feature = Feature(
            repo_id=repo.id,
            feature_key=feat_data["feature_key"],
            title=feat_data["title"],
            description=feat_data["description"],
            files_involved=list(feat_data["files_involved"]),
            sort_order=idx,
        )
        db.add(feature)
        db.flush()
        feature_by_key[feat_data["feature_key"]] = feature

    for q_data in SAMPLE_QUESTIONS:
        feat = feature_by_key.get(q_data["feature_key"])
        db.add(
            Question(
                repo_id=repo.id,
                feature_id=feat.id if feat else None,
                type=q_data["type"],
                difficulty=q_data["difficulty"],
                question=q_data["question"],
                answer=q_data["answer"],
                source_file=q_data["source_file"],
                line_start=q_data["line_start"],
                line_end=q_data["line_end"],
                validation_score=q_data["validation_score"],
            )
        )

    rate_feature = feature_by_key["rate-limiter"]
    exercise = Exercise(
        feature_id=rate_feature.id,
        title="Build the Rate limiter",
        language="javascript",
        scaffold_files={"limiter.js": RATE_LIMITER_SCAFFOLD},
        reference_files={"limiter.js": RATE_LIMITER_REFERENCE},
        verified=True,
        pass_rate=100.0,
    )
    db.add(exercise)
    db.flush()

    for step_data in RATE_LIMITER_STEPS:
        db.add(
            Step(
                exercise_id=exercise.id,
                order=step_data["order"],
                title=step_data["title"],
                instructions=step_data["instructions"],
                test_code=step_data["test_code"],
                hints=list(step_data["hints"]),
            )
        )

    db.commit()
    db.refresh(repo)
    return repo


def run_cli_seed() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        email = "demo@repolearn.dev"
        user = db.scalar(select(User).where(User.email == email))
        if not user:
            pw_hash = bcrypt.hashpw(b"DemoPass123!", bcrypt.gensalt()).decode("utf-8")
            user = User(email=email, display_name="Demo Student", password_hash=pw_hash)
            db.add(user)
            db.flush()

        existing_repo = db.scalar(
            select(Repo).where(Repo.owner_id == user.id, Repo.source_url == SAMPLE_SOURCE_URL)
        )
        if not existing_repo:
            repo = Repo(
                owner_id=user.id,
                title=SAMPLE_TITLE,
                source_url=SAMPLE_SOURCE_URL,
                status="queued",
                progress_step="Queued",
            )
            db.add(repo)
            db.flush()
            populate_sample_repo(db, repo)
            db.add(UsageEvent(user_id=user.id, event_type="repo_created"))
            db.commit()
            print(f"Seeded demo user ({email} / DemoPass123!) and sample repo '{SAMPLE_TITLE}'.")
        else:
            print(f"Demo user ({email}) and sample repo already exist.")


if __name__ == "__main__":
    run_cli_seed()
