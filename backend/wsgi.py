# backend/wsgi.py
from backend.app import app as flask_app
from werkzeug.wrappers import Response
from werkzeug.middleware.dispatcher import DispatcherMiddleware

application = DispatcherMiddleware(Response('Not Found', status=404), {
    '/': flask_app
})
