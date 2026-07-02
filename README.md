# Argus — Starter Scaffold

This is Milestone 1 of the build: a notebook that prototypes the core agent + RAG
mechanics against synthetic data, before any FastAPI/Next.js scaffolding exists.
See `ROADMAP.md` for what comes after this notebook works end to end.

**Dev setup, matching the "Mongo Atlas from the start, everything else local" plan:**

## 1. MongoDB Atlas (cloud, free forever)
1. Create an account at cloud.mongodb.com and deploy a free **M0** cluster.
2. Database Access → add a database user (username/password).
3. Network Access → add your current IP. (For early dev only, `0.0.0.0/0` — allow
   from anywhere — is simpler while you're iterating from different networks, but
   lock this down to specific IPs before you have anything real in the cluster.)
4. Database → Connect → Drivers → copy the connection string. It looks like
   `mongodb+srv://<user>:<password>@<cluster>.mongodb.net/`.

## 2. Groq (free tier, no credit card)
Sign up at console.groq.com → API Keys → create one.

## 3. OpenAI (used sparingly — embeddings + eval judge only, see design doc §11/§13/§20)
Sign up at platform.openai.com → API Keys → create one. New accounts get a small
free credit that covers most of this phase.

## 4. Fill in your `.env`
```bash
cp .env.example .env
# then edit .env and paste in GROQ_API_KEY, OPENAI_API_KEY, MONGODB_URI, REDIS_URL
```

## 5. Python environment
```bash
uv sync
```
This creates `.venv` and installs everything from `pyproject.toml`. To run Jupyter:
```bash
uv run jupyter lab notebooks/01_prototype_agent.ipynb
```

## 6. Local Redis (everything except Mongo runs locally for now)
```bash
docker compose up -d
```

## 7. Run the notebook
```bash
uv run jupyter lab notebooks/01_prototype_agent.ipynb
```
Run cells top to bottom. It will: confirm your Atlas connection, generate a few
synthetic incidents with Groq, embed a couple of hardcoded runbooks with OpenAI,
and run a simplified 3-node LangGraph agent (Triage → Retrieve → Hypothesize) end
to end against one synthetic incident — the core mechanics from the design doc,
minus the tool-calling loop and human-approval interrupt, which come in Milestone 2.

**If something in this notebook doesn't run as-is:** it was written without the
ability to execute against a live API/DB, so treat it as a strong first draft, not
a tested artifact — the fastest way to debug it is inside Claude Code, where you
have network access and can iterate against your real keys.

Once it runs cleanly, move to `ROADMAP.md` → Milestone 2.
