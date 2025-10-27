# app/models.py
from . import db, login
from flask_login import UserMixin
from passlib.hash import pbkdf2_sha256 as hasher
from datetime import datetime, timedelta

# association table for many-to-many user<->skill
user_skills = db.Table(
    'user_skills',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('skill_id', db.Integer, db.ForeignKey('skill.id'), primary_key=True)
)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, index=True, nullable=False)
    email = db.Column(db.String(120), unique=True, index=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    # new profile fields
    department = db.Column(db.String(120), nullable=True)     # e.g., "Engineering", "Design"
    role = db.Column(db.String(20), default='mentee', nullable=False)  # 'mentor', 'mentee', 'both'

    # relationships
    skills = db.relationship('Skill', secondary=user_skills, backref=db.backref('users', lazy='dynamic'))
    availability = db.relationship('AvailabilitySlot', backref='provider', lazy='dynamic')
    bookings_made = db.relationship('Booking', foreign_keys='Booking.learner_id', backref='learner', lazy='dynamic')
    bookings_received = db.relationship('Booking', foreign_keys='Booking.provider_id', backref='provided', lazy='dynamic')

    # messaging relationships
    messages_sent = db.relationship('Message', foreign_keys='Message.sender_id', backref='sender', lazy='dynamic')
    messages_received = db.relationship('Message', foreign_keys='Message.recipient_id', backref='recipient', lazy='dynamic')

    # connection relationships
    connections_sent = db.relationship('Connection', foreign_keys='Connection.sender_id', backref='sender', lazy='dynamic')
    connections_received = db.relationship('Connection', foreign_keys='Connection.recipient_id', backref='recipient_user', lazy='dynamic')

    # booking request relationships
    booking_requests_sent = db.relationship('BookingRequest', foreign_keys='BookingRequest.learner_id', backref='learner', lazy='dynamic')
    booking_requests_received = db.relationship('BookingRequest', foreign_keys='BookingRequest.provider_id', backref='provider', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = hasher.hash(password)

    def check_password(self, password):
        try:
            return hasher.verify(password, self.password_hash)
        except Exception:
            return False

    def __repr__(self):
        return f"<User {self.username}>"

@login.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class Skill(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, index=True, nullable=False)

    def __repr__(self):
        return f"<Skill {self.name}>"

class AvailabilitySlot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    start_time = db.Column(db.DateTime, index=True, nullable=False)
    duration_minutes = db.Column(db.Integer, default=60, nullable=False)
    is_booked = db.Column(db.Boolean, default=False, nullable=False)

    # one-to-one relationship to Booking
    booking = db.relationship('Booking', backref='slot', uselist=False)

    def end_time(self):
        return self.start_time + timedelta(minutes=self.duration_minutes)

    def __repr__(self):
        return f"<Slot {self.id} provider={self.provider_id} at {self.start_time} booked={self.is_booked}>"

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    learner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    skill_id = db.Column(db.Integer, db.ForeignKey('skill.id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('availability_slot.id'), unique=True, nullable=False)
    status = db.Column(db.String(20), default='confirmed', nullable=False)
    google_meet_link = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    skill = db.relationship('Skill')

    def __repr__(self):
        return f"<Booking {self.id} learner={self.learner_id} provider={self.provider_id} slot={self.slot_id}>"

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    body = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True, nullable=False)
    is_read = db.Column(db.Boolean, default=False, nullable=False)

    def __repr__(self):
        return f"<Message {self.id} from {self.sender_id} to {self.recipient_id}>"

class Connection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)  # 'pending', 'accepted', 'rejected'
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    recipient = db.relationship('User', foreign_keys=[recipient_id])

    def __repr__(self):
        return f"<Connection {self.id} from {self.sender_id} to {self.recipient_id} status={self.status}>"

class BookingRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    learner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    provider_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('availability_slot.id'), nullable=False)
    skill_id = db.Column(db.Integer, db.ForeignKey('skill.id'), nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)  # 'pending', 'accepted', 'rejected'
    message = db.Column(db.Text, nullable=True)  # Optional message from learner
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    slot = db.relationship('AvailabilitySlot', backref='booking_request')
    skill = db.relationship('Skill', backref='booking_requests')

    def __repr__(self):
        return f"<BookingRequest {self.id} from {self.learner_id} to {self.provider_id} status={self.status}>"

class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    author = db.relationship('User', backref='posts')
    likes = db.relationship('PostLike', backref='post', lazy='dynamic', cascade='all, delete-orphan')
    comments = db.relationship('PostComment', backref='post', lazy='dynamic', cascade='all, delete-orphan')

    def __repr__(self):
        return f"<Post {self.id} by {self.author_id}: {self.title[:50]}...>"

class PostLike(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'post_id', name='unique_post_like'),)
    
    def __repr__(self):
        return f"<PostLike {self.id} by {self.user_id} on post {self.post_id}>"

class PostComment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    author = db.relationship('User', backref='post_comments')
    
    def __repr__(self):
        return f"<PostComment {self.id} by {self.user_id} on post {self.post_id}>"
