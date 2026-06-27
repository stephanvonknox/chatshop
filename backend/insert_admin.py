from app import app, db
from app import User

with app.app_context():
    admin_email = 'admin@ecomomhoney.com'
    admin_password = 'admin123'

    # Check if admin already exists
    existing_admin = User.query.filter_by(email=admin_email).first()
    if existing_admin:
        print('Admin user already exists.')
    else:
        # Create admin user
        admin_user = User(
            email=admin_email.lower(),
            first_name='Admin',
            last_name='User',
            is_active=True
        )
        admin_user.set_password(admin_password)
        db.session.add(admin_user)
        db.session.commit()
        print('Admin user created successfully.')