# backend/wsgi.py
from backend.app import create_app
from werkzeug.wrappers import Response
from werkzeug.middleware.dispatcher import DispatcherMiddleware

flask_app = create_app()

application = DispatcherMiddleware(Response('Not Found', status=404), {
    '/': flask_app
})
