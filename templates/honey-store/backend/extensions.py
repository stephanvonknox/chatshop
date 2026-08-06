"""Flask extension instances, unbound from any app until init_app() is called.

Feature domains/model.py files need `db.Model`/`db.Column` at class-definition
(import) time, and app.py needs the same `db` object to call db.init_app(app).
A constructor-bound `db = SQLAlchemy(app)` inside app.py itself (the old
pattern) would force every feature model file to `from app import db` --
which deadlocks the same way the auth guards did (backend/security/
auth_guard.py's docstring explains why: this codebase imports app.py under
two different sys.modules identities depending on the test file). This module
has zero dependency on app.py in either direction, so both app.py and every
feature's domains/model.py can import it freely."""
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

db = SQLAlchemy()
migrate = Migrate()
limiter = Limiter(get_remote_address, default_limits=[], storage_uri='memory://')
