# CLAUDE.md

VICE is a career path optimizer for undergraduates. Students answer assessment questions (Likert and open-ended), and every answer is mapped into one shared profile schema. Jobs (from O*NET) are described in the same schema and ranked by match. The LLM turns free text into structured scores and explains each match. The spec is src/CONTRACT.md, the profile schema is defined in src/schema/profile.py, and the tests are in tests/.

## Stack (don't change it)
* Frontend: React, one assessment step per construct.
* Backend: FastAPI, deployed on Render.
* Database: Postgres + pgvector on Neon (production), selected only via DATABASE_URL.
* AI: Claude (structured JSON output) for scoring and explanations; Voyage AI for embeddings.
* Data: one-time O*NET import into Postgres.

## Commands (from project root)
* Run the app: uvicorn src.main:app --reload
* Run the tests: pytest tests/ -v (start the server only for integration tests)
* Import O*NET: python -m scripts.import_onet (needs DATABASE_URL; combines O*NET 31.0 with 30.2 work values; --source and --values-source for unzipped copies)
* Docker: docker compose up --build
* Production tests: only with explicit approval; use API_URL; never modify or delete production data.

## Environment variables
DATABASE_URL, ANTHROPIC_API_KEY, VOYAGE_API_KEY, API_URL

## Rules
* Never modify src/CONTRACT.md without explicit permission.
* Never modify, delete, skip, or weaken tests to make an implementation pass.
* Don't change API contracts to fit an implementation mistake; fix the implementation.
* Render LLM output and user text as text, never as raw HTML (no dangerouslySetInnerHTML).
* Validate every LLM response against its schema; never assume it is valid or complete.
* Local and production differ only by environment variables, never by hardcoded branches.
* Read this file and src/CONTRACT.md before changes to architecture or API behavior.
* Prefer targeted changes over rewrites; understand existing code first.

## Ask me before
* Adding a dependency.
* Deleting data or destructive database operations.
* Modifying protected files.
* Pushing commits, opening or merging pull requests.

## Testing
* Test API behavior against src/CONTRACT.md.
* Test invalid inputs and missing required fields.
* Mock Claude and Voyage calls in unit tests; use real calls only in designated integration tests.
