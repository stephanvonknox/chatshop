# Runtime boundary

This directory is a **template bundle**, not a runnable app. It exists so
the superapp (`python -m superapp.app`) can copy it into a generated-app
workspace under `superapp/generated_apps/<slug>/`, rewrite the `.env` and
theme variables, and run *that copy*.

Direct invocation is rejected on purpose:

| Command | Status |
|---|---|
| `python app.py` | exits 2 with a pointer to `python -m superapp.app` |
| `python run.py` | exits 2 (legacy startup script; preserved for diff context) |
| `python wsgi.py` | exits 2 (legacy wsgi entry; preserved for diff context) |
| `gunicorn backend.wsgi:application` | exits 2 (target the *generated* copy's wsgi.py, not this one) |

The supported ways to run an instance of this template:

1. **As a generated app** (the main path):
   ```
   python -m superapp.app
   # open http://127.0.0.1:5055/, drop a styles.md, pick features, generate
   # superapp clones this directory into generated_apps/<slug>/ and runs that
   ```
2. **In tests only**: import `app` or `create_app` from `templates/honey-store/backend/app.py`. The test fixtures (`client`, `seeded`, etc.) bring this up in-process; they're the only path that should ever hit this directory's `app.py`.

If you want to run the *full* backend behavior locally without superapp for any reason, generate a bundle first (`python -m superapp.app ... --output=generated_apps/dev-honeystore`) and run the cloned copy.

See `PRODUCTION_READINESS.md` ("Phase A: runtime boundary") and `docs/ARCHITECTURE.md` for the broader context.
