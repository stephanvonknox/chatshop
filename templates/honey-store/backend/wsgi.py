# backend/wsgi.py
#
# Phase A: wsgi.py used to be the gunicorn entry point. The template is
# now meant to be cloned per-app by ``python -m superapp.app``; gunicorn
# targets the generated clone's wsgi.py, not this one. The original
# DispatcherMiddleware import is preserved here behind a guard so anyone
# pointing gunicorn at this file gets a clear error.

import sys

sys.stderr.write(
    "\n[wsgi.py] templates/honey-store/backend/wsgi.py is a template\n"
    "artifact, not a gunicorn target. Run the superapp instead:\n\n"
    "    python -m superapp.app\n"
)
sys.exit(2)

# --- preserved for reference; never reached ---
from backend.app import create_app  # noqa: E402
from werkzeug.wrappers import Response  # noqa: E402
from werkzeug.middleware.dispatcher import DispatcherMiddleware  # noqa: E402

flask_app = create_app()
application = DispatcherMiddleware(Response('Not Found', status=404), {
    '/': flask_app
})
