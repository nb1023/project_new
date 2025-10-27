# create_seed.py
# Usage: python create_seed.py
from app import create_app, db
from app.models import User, Skill, AvailabilitySlot
from datetime import datetime, timedelta

app = create_app()
with app.app_context():
    # avoid duplicating seed data
    if User.query.filter_by(username="alice").first():
        print("Seed data already exists. Delete app.db to reseed fresh.")
        exit(0)

    # Create skills
    s_python = Skill(name="Python")
    s_data = Skill(name="Data Science")
    s_web = Skill(name="Web Development")
    db.session.add_all([s_python, s_data, s_web])
    db.session.commit()

    # Providers
    alice = User(username="alice", email="alice@example.com")
    alice.set_password("password")
    alice.skills.append(s_python)
    alice.skills.append(s_data)

    bob = User(username="bob", email="bob@example.com")
    bob.set_password("password")
    bob.skills.append(s_web)

    carol = User(username="carol", email="carol@example.com")
    carol.set_password("password")
    carol.skills.append(s_data)
    carol.skills.append(s_web)

    db.session.add_all([alice, bob, carol])
    db.session.commit()

    # Add availability (future slots)
    now = datetime.utcnow() + timedelta(days=1)
    slots = []
    slots.append(AvailabilitySlot(provider_id=alice.id, start_time=now.replace(hour=10, minute=0), duration_minutes=60))
    slots.append(AvailabilitySlot(provider_id=alice.id, start_time=now.replace(hour=15, minute=0), duration_minutes=30))
    slots.append(AvailabilitySlot(provider_id=bob.id, start_time=(now + timedelta(days=1)).replace(hour=9, minute=0), duration_minutes=60))
    slots.append(AvailabilitySlot(provider_id=carol.id, start_time=(now + timedelta(days=2)).replace(hour=18, minute=0), duration_minutes=30))

    db.session.add_all(slots)
    db.session.commit()
    print("Seeded providers, skills, and availability.")
