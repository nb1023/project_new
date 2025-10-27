#!/usr/bin/env python3
"""
Script to display user credentials for SkillBridge Connect
"""

from app import create_app
from app.models import User
from passlib.hash import pbkdf2_sha256 as hasher

def show_user_credentials():
    app = create_app()
    with app.app_context():
        users = User.query.all()
        
        print("=" * 80)
        print("SKILLBRIDGE CONNECT - USER CREDENTIALS")
        print("=" * 80)
        print()
        print("DEFAULT PASSWORD FOR ALL USERS: 'password123'")
        print("(You can change this by logging in and updating your profile)")
        print()
        print("-" * 80)
        print(f"{'ID':<4} {'Username':<20} {'Email':<35} {'Role':<10}")
        print("-" * 80)
        
        for user in users:
            print(f"{user.id:<4} {user.username:<20} {user.email:<35} {user.role:<10}")
        
        print("-" * 80)
        print()
        print("QUICK LOGIN EXAMPLES:")
        print("• Username: nikita, Password: password123")
        print("• Username: alex_chen, Password: password123")
        print("• Username: sarah_johnson, Password: password123")
        print("• Username: mike_rodriguez, Password: password123")
        print()
        print("ROLES:")
        print("• mentor: Can provide mentoring sessions")
        print("• mentee: Can book mentoring sessions")
        print("• both: Can both provide and book sessions")
        print("=" * 80)

if __name__ == "__main__":
    show_user_credentials()
