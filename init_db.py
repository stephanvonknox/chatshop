#!/usr/bin/env python3
"""Initialize database schema with OAuth support"""

import sys
sys.path.insert(0, '/var/www/html/honey/backend')

from app import app, db

with app.app_context():
    db.create_all()
    print('✅ Database schema created successfully with OAuth support')
