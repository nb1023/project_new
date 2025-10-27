#!/usr/bin/env python3
"""
Script to set default passwords for all users in SkillBridge Connect
"""

from app import create_app
from app.models import User, db
from passlib.hash import pbkdf2_sha256 as hasher

def set_default_passwords():
    app = create_app()
    with app.app_context():
        users = User.query.all()
        default_password = "password123"
        updated_count = 0
        
        print("Setting default passwords for all users...")
        print(f"Default password: {default_password}")
        print()
        
        for user in users:
            # Check if user already has a password set
            if not user.password_hash or user.password_hash == "":
                user.set_password(default_password)
                updated_count += 1
                print(f"✓ Set password for {user.username} ({user.email})")
            else:
                print(f"- {user.username} already has a password set")
        
        if updated_count > 0:
            db.session.commit()
            print(f"\n✓ Successfully updated passwords for {updated_count} users")
        else:
            print("\n✓ All users already have passwords set")
        
        print("\nYou can now login with any username and password 'password123'")

if __name__ == "__main__":
    set_default_passwords()
