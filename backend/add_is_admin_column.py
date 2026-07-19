#!/usr/bin/env python3
"""
Migration script to add the is_admin column to the user table and grant
admin privileges to the default admin account (admin@ecomomhoney.com).

Run from the backend/ directory: python add_is_admin_column.py
"""

from app import app, db, User
from sqlalchemy import inspect, text


def migrate():
    with app.app_context():
        inspector = inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('user')]

        if 'is_admin' not in columns:
            dialect = db.engine.dialect.name
            default_clause = 'DEFAULT 0' if dialect == 'sqlite' else 'DEFAULT FALSE'
            with db.engine.connect() as conn:
                conn.execute(text(f"ALTER TABLE user ADD COLUMN is_admin BOOLEAN NOT NULL {default_clause}"))
                conn.commit()
            print('Added is_admin column to user table.')
        else:
            print('is_admin column already exists.')

        admin = User.query.filter_by(email='admin@ecomomhoney.com').first()
        if admin and not admin.is_admin:
            admin.is_admin = True
            db.session.commit()
            print('Granted is_admin to admin@ecomomhoney.com.')
        elif admin:
            print('admin@ecomomhoney.com already has is_admin.')
        else:
            print('No default admin user found - run insert_admin.py to create one.')


if __name__ == '__main__':
    migrate()
