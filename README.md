# E190BO — a repo for one lab

repo template that is used for PSYC 139 Final Project ("VICE")

## Start here

1. Click **Use this template → Create a new repository**.
   - **Owner: your own account**, not a course organization. This is what keeps
     your Codespaces hours free.
   - **Visibility: Private.**
   - Do *not* use the Fork button. It gives you a public repo you cannot make
     private.
2. In your new repo: **Code → Codespaces → Create codespace on main**.
3. Wait for it to build. First time takes a few minutes; after that it resumes
   in seconds.
4. When the terminal prints the ready banner, run:

   ```bash
   bash demos/check_tools.sh     # every tool, with a ✅ or ❌
   python demos/hello_web.py     # then open port 8080 from the PORTS tab
   ```

   More one-command checks (Docker, Postgres, MCP, notebooks) are in
   [`demos/`](demos/README.md).

That is the whole setup. There is nothing to install on your laptop.

**Do this before the class where you first need it, not during it.** A cold
build in the first ten minutes of class is ten minutes you do not get back.

## Why a codespace

Everyone in this class gets the same Linux machine, with the same Python, the
same tools, and the same versions. When you hit an error, it is an error your
classmates and your instructors can reproduce — which is worth more to you than
anything you would gain from configuring it yourself.

It also means you can work from any computer, including a borrowed one.

## If you would rather work locally

Same environment, same file. Install [VS Code](https://code.visualstudio.com/),
the **Dev Containers** extension, and a container runtime (Docker Desktop is free
for students; Podman Desktop, Rancher Desktop and OrbStack also work). Then
**Dev Containers: Reopen in Container**.

You will need roughly 10 GB free. If you do not have it, use the codespace —
that is what it is for, and nobody is grading you on where you typed.

## Watch your hours

GitHub Education gives you 180 core-hours of Codespaces per month. On the 2-core
machine this template uses, that is about 90 hours of actual work — plenty, but
not infinite.

Codespaces stop themselves after 30 minutes idle. To stop one now:

```bash
gh codespace stop
```

Each lab's repo gets its own codespace, and stopped codespaces still use your
storage allowance. Once a lab's check-in is done, delete its codespace at
<https://github.com/codespaces>. Your code is safe on GitHub, as long as you
pushed it.

## Running things

Each lab's code lives in a `src/` folder, which you make in the lab's first
step. Run things from there:

```bash
cd src
uvicorn main:app --reload     # the API (and, from Lab 6 on, the page it serves)
pytest                        # the tests, with the API running in another terminal
```

VS Code pops up a **Ports** notification with a forwardable URL. That URL is
real and works on your phone — try it.

Postgres, when a lab needs it, runs from the top of the repo:
`docker compose up -d`.

`make dev` and `make test` are shortcuts for the two commands above, but the
labs teach the commands themselves: know what a shortcut stands for before you
lean on it.

## Running VICE

The API spec is `src/CONTRACT.md`. From the top of the repo:

```bash
pip install -r requirements.txt
uvicorn src.main:app --reload          # the API on :8000

cd frontend
npm install
npm run dev                            # the app on :5173, which forwards /api to :8000
```

`npm run build` writes `frontend/dist`, which the API then serves at `/`, so
in production one service runs both. On Render, one web service is enough:

* Build command: `pip install -r requirements.txt && cd frontend && npm ci && npm run build`
* Start command: `uvicorn src.main:app --host 0.0.0.0 --port $PORT`
* Environment: `DATABASE_URL` (Neon), `ANTHROPIC_API_KEY`, `VOYAGE_API_KEY`

Without `ANTHROPIC_API_KEY`, written answers are not scored (the student is
told) and match explanations return 503.

Screenshots of every page and the workflow diagrams are in [docs/](docs/README.md).

## Layout

```
src/                your lab's code: you make this folder in each lab
.devcontainer/      the environment definition — you should not need to touch it
requirements.txt    Python packages
docker-compose.yml  Postgres, for the labs that need it
.env.example        which environment variables exist (never real secrets)
demos/              one-command checks that each tool works
```

## Getting help

Zulip first — if you are stuck on setup, someone else is too.
