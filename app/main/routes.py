# app/main/routes.py
from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from . import bp
from .forms import AddSkillForm, AddAvailabilityForm, SearchForm, ProfileEditForm, MessageForm, BookingRequestForm, PostForm, CommentForm
from .. import db
from ..models import User, Skill, AvailabilitySlot, Booking, Message, Connection, BookingRequest, Post, PostLike, PostComment
from datetime import datetime
from sqlalchemy import and_, or_
import secrets
import string

def generate_google_meet_link():
    """Generate a unique Google Meet link"""
    meeting_code = ''.join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(10))
    meeting_code = '-'.join([meeting_code[i:i+3] for i in range(0, 9, 3)])
    return f"https://meet.google.com/{meeting_code}"

def check_connection_status(user1_id, user2_id):
    """Helper function to check if two users are connected"""
    connection = Connection.query.filter(
        ((Connection.sender_id == user1_id) & (Connection.recipient_id == user2_id)) |
        ((Connection.sender_id == user2_id) & (Connection.recipient_id == user1_id))
    ).first()
    return connection.status if connection else None

@bp.route('/')
def index():
    users = User.query.order_by(User.username).all()
    return render_template('index.html', users=users)

@bp.route('/explore', methods=['GET', 'POST'])
@login_required
def explore():
    form = SearchForm()
    results = []
    
    if form.validate_on_submit():
        query = User.query.filter(User.id != current_user.id)
        
        if form.name.data:
            query = query.filter(User.username.ilike(f"%{form.name.data}%"))
        
        if form.skill.data:
            query = query.join(User.skills).filter(Skill.name.ilike(f"%{form.skill.data}%"))
        
        if form.department.data:
            query = query.filter(User.department.ilike(f"%{form.department.data}%"))
        
        if form.date.data:
            query = query.join(AvailabilitySlot).filter(
                and_(
                    AvailabilitySlot.is_booked == False,
                    AvailabilitySlot.start_time >= form.date.data
                )
            )
        
        results = query.distinct().all()
    
    for user in results:
        user.connection_status = check_connection_status(current_user.id, user.id)
    
    return render_template('main/explore.html', form=form, results=results)

@bp.route('/user/<username>', methods=['GET', 'POST'])
def profile(username):
    user = User.query.filter_by(username=username).first_or_404()
    add_skill_form = None
    add_slot_form = None
    profile_form = None
    connection_status = None

    if current_user.is_authenticated:
        if current_user.id != user.id:
            connection_status = check_connection_status(current_user.id, user.id)
        
        if current_user.id == user.id:
            add_skill_form = AddSkillForm(prefix='skill')
            add_slot_form = AddAvailabilityForm(prefix='slot')
            profile_form = ProfileEditForm(prefix='profile')

            if profile_form.validate_on_submit() and profile_form.submit_profile.data:
                user.department = profile_form.department.data
                user.role = profile_form.role.data
                sk_name = (profile_form.add_skill.data or "").strip()
                if sk_name:
                    sk = Skill.query.filter_by(name=sk_name).first()
                    if not sk:
                        sk = Skill(name=sk_name)
                        db.session.add(sk)
                    if sk not in user.skills:
                        user.skills.append(sk)
                db.session.commit()
                flash('Profile updated', 'success')
                return redirect(url_for('main.profile', username=username))

            if add_skill_form.validate_on_submit() and add_skill_form.submit.data:
                name = add_skill_form.name.data.strip()
                if name:
                    skill = Skill.query.filter_by(name=name).first()
                    if not skill:
                        skill = Skill(name=name)
                        db.session.add(skill)
                    if skill not in user.skills:
                        user.skills.append(skill)
                        db.session.commit()
                        flash(f'Skill "{skill.name}" added.', 'success')
                    else:
                        flash('You already have that skill.', 'info')
                return redirect(url_for('main.profile', username=username))

            if add_slot_form.validate_on_submit() and add_slot_form.submit.data:
                try:
                    start_time = add_slot_form.start_time.data
                    duration = int(add_slot_form.duration_minutes.data)
                except Exception:
                    flash('Invalid date/time or duration', 'danger')
                    return redirect(url_for('main.profile', username=username))

                if start_time < datetime.utcnow():
                    flash('Start time must be in the future', 'warning')
                else:
                    slot = AvailabilitySlot(provider_id=user.id, start_time=start_time, duration_minutes=duration)
                    db.session.add(slot)
                    db.session.commit()
                    flash('Availability slot added.', 'success')
                return redirect(url_for('main.profile', username=username))

    available_slots = user.availability.filter_by(is_booked=False).order_by(AvailabilitySlot.start_time).all()
    return render_template('main/profile.html',
                           user=user,
                           add_skill_form=add_skill_form,
                           add_slot_form=add_slot_form,
                           profile_form=profile_form,
                           available_slots=available_slots,
                           connection_status=connection_status)

@bp.route('/book/<int:slot_id>', methods=['GET', 'POST'])
@login_required
def book_slot(slot_id):
    slot = AvailabilitySlot.query.get_or_404(slot_id)
    provider = slot.provider
    form = BookingRequestForm()
    
    if provider.id == current_user.id:
        flash("You cannot book your own slot.", 'warning')
        return redirect(url_for('main.profile', username=provider.username))
    
    if slot.is_booked:
        flash("This slot is already booked.", 'warning')
        return redirect(url_for('main.profile', username=provider.username))
    
    connection_status = check_connection_status(current_user.id, provider.id)
    
    if connection_status != 'accepted':
        flash("You must be connected with this person to book a session.", 'warning')
        return redirect(url_for('main.profile', username=provider.username))
    
    existing_request = BookingRequest.query.filter_by(
        slot_id=slot_id,
        status='pending'
    ).first()
    
    if existing_request:
        flash("There is already a pending booking request for this slot.", 'warning')
        return redirect(url_for('main.profile', username=provider.username))
    
    if form.validate_on_submit():
        if not provider.skills:
            flash("Provider has no skills listed; cannot determine skill for booking.", 'warning')
            return redirect(url_for('main.profile', username=provider.username))
        
        primary_skill = provider.skills[0]
        
        booking_request = BookingRequest(
            learner_id=current_user.id,
            provider_id=provider.id,
            slot_id=slot.id,
            skill_id=primary_skill.id,
            message=form.message.data
        )
        
        db.session.add(booking_request)
        db.session.commit()
        
        flash("Booking request sent! The provider will need to accept it.", "success")
        return redirect(url_for('main.profile', username=provider.username))
    
    return render_template('main/booking_request.html', 
                         slot=slot, 
                         provider=provider, 
                         form=form)

@bp.route('/dashboard')
@login_required
def dashboard():
    learning = Booking.query.filter_by(learner_id=current_user.id).order_by(Booking.created_at.desc()).all()
    providing = Booking.query.filter_by(provider_id=current_user.id).order_by(Booking.created_at.desc()).all()

    recent_received = current_user.messages_received.order_by(Message.timestamp.desc()).limit(5).all()
    unread_count = current_user.messages_received.filter_by(is_read=False).count()
    
    pending_connections = Connection.query.filter_by(recipient_id=current_user.id, status='pending').count()
    
    pending_booking_requests = current_user.booking_requests_received.filter_by(status='pending').count()
    
    return render_template('main/dashboard.html', learning=learning, providing=providing,
                           recent_received=recent_received, unread_count=unread_count,
                           pending_connections=pending_connections,
                           pending_booking_requests=pending_booking_requests)

@bp.route('/connections')
@login_required
def connections():
    accepted = []
    pending_received = []
    pending_sent = []
    
    accepted_sent = current_user.connections_sent.filter_by(status='accepted').all()
    accepted_received = current_user.connections_received.filter_by(status='accepted').all()
    
    for conn in accepted_sent:
        accepted.append(conn.recipient)
    for conn in accepted_received:
        accepted.append(conn.sender)
    
    pending_recv = current_user.connections_received.filter_by(status='pending').all()
    for conn in pending_recv:
        pending_received.append(conn)
    
    pending_s = current_user.connections_sent.filter_by(status='pending').all()
    for conn in pending_s:
        pending_sent.append(conn)
    
    return render_template('main/connections.html', 
                         accepted=accepted, 
                         pending_received=pending_received,
                         pending_sent=pending_sent)

@bp.route('/connect/<username>', methods=['POST'])
@login_required
def send_connection(username):
    recipient = User.query.filter_by(username=username).first_or_404()
    
    if recipient.id == current_user.id:
        flash("You cannot connect with yourself.", "warning")
        return redirect(url_for('main.profile', username=username))
    
    existing = Connection.query.filter(
        ((Connection.sender_id == current_user.id) & (Connection.recipient_id == recipient.id)) |
        ((Connection.sender_id == recipient.id) & (Connection.recipient_id == current_user.id))
    ).first()
    
    if existing:
        if existing.status == 'accepted':
            flash("You are already connected.", "info")
        elif existing.status == 'pending':
            flash("Connection request already sent.", "info")
        elif existing.status == 'rejected':
            existing.status = 'pending'
            existing.sender_id = current_user.id
            existing.recipient_id = recipient.id
            existing.updated_at = datetime.utcnow()
            db.session.commit()
            flash("Connection request re-sent!", "success")
    else:
        connection = Connection(
            sender_id=current_user.id, 
            recipient_id=recipient.id, 
            status='pending',
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.session.add(connection)
        db.session.commit()
        flash(f"Connection request sent to {recipient.username}!", "success")
    
    return redirect(url_for('main.profile', username=username))

@bp.route('/accept_connection/<int:connection_id>', methods=['POST'])
@login_required
def accept_connection(connection_id):
    connection = Connection.query.get_or_404(connection_id)
    
    if connection.recipient_id != current_user.id:
        abort(403)
    
    connection.status = 'accepted'
    connection.updated_at = datetime.utcnow()
    db.session.commit()
    
    flash(f"You are now connected with {connection.sender.username}!", "success")
    return redirect(url_for('main.connections'))

@bp.route('/reject_connection/<int:connection_id>', methods=['POST'])
@login_required
def reject_connection(connection_id):
    connection = Connection.query.get_or_404(connection_id)
    
    if connection.recipient_id != current_user.id:
        abort(403)
    
    connection.status = 'rejected'
    connection.updated_at = datetime.utcnow()
    db.session.commit()
    
    flash("Connection request rejected.", "info")
    return redirect(url_for('main.connections'))

@bp.route('/remove_connection/<int:connection_id>', methods=['POST'])
@login_required
def remove_connection(connection_id):
    connection = Connection.query.get_or_404(connection_id)
    
    if connection.sender_id != current_user.id and connection.recipient_id != current_user.id:
        abort(403)
    
    db.session.delete(connection)
    db.session.commit()
    
    flash("Connection removed.", "info")
    return redirect(url_for('main.connections'))

@bp.route('/booking_requests')
@login_required
def booking_requests():
    pending_received = current_user.booking_requests_received.filter_by(status='pending').all()
    
    sent_requests = current_user.booking_requests_sent.filter(
        BookingRequest.status.in_(['pending', 'accepted', 'rejected'])
    ).order_by(BookingRequest.created_at.desc()).all()
    
    return render_template('main/booking_requests.html',
                         pending_received=pending_received,
                         sent_requests=sent_requests)

@bp.route('/accept_booking/<int:request_id>', methods=['POST'])
@login_required
def accept_booking(request_id):
    booking_request = BookingRequest.query.get_or_404(request_id)
    
    if booking_request.provider_id != current_user.id:
        abort(403)
    
    if booking_request.status != 'pending':
        flash("This booking request is no longer pending.", "warning")
        return redirect(url_for('main.booking_requests'))
    
    if booking_request.slot.is_booked:
        flash("This time slot is no longer available.", "warning")
        booking_request.status = 'rejected'
        db.session.commit()
        return redirect(url_for('main.booking_requests'))
    
    booking_request.status = 'accepted'
    booking_request.updated_at = datetime.utcnow()
    
    booking_request.slot.is_booked = True
    
    meet_link = generate_google_meet_link()
    
    booking = Booking(
        learner_id=booking_request.learner_id,
        provider_id=booking_request.provider_id,
        skill_id=booking_request.skill_id,
        slot_id=booking_request.slot_id,
        status='confirmed',
        google_meet_link=meet_link
    )
    db.session.add(booking)
    
    message_body = f"""<div style="padding: 10px; background: #f0f9ff; border-left: 4px solid #667eea; border-radius: 8px;">
<strong>🎉 Great News!</strong><br><br>
Your booking request for <strong>{booking_request.slot.start_time.strftime('%B %d, %Y at %I:%M %p')}</strong> has been confirmed.<br><br>
<strong>🎥 Google Meet Link:</strong><br>
<a href="{meet_link}" target="_blank" style="color: #667eea; text-decoration: none; word-break: break-all;">{meet_link}</a><br><br>
<em>Please join 5 minutes before the scheduled time. Looking forward to a productive session!</em>
</div>"""
    
    auto_message = Message(
        sender_id=current_user.id,
        recipient_id=booking_request.learner_id,
        body=message_body
    )
    db.session.add(auto_message)
    
    provider_message = f"""<div style="padding: 10px; background: #f0fdf4; border-left: 4px solid #10b981; border-radius: 8px;">
<strong>✅ Booking Accepted</strong><br><br>
You have accepted a booking request from <strong>{booking_request.learner.username}</strong> for <strong>{booking_request.slot.start_time.strftime('%B %d, %Y at %I:%M %p')}</strong>.<br><br>
<strong>🎥 Google Meet Link:</strong><br>
<a href="{meet_link}" target="_blank" style="color: #10b981; text-decoration: none; word-break: break-all;">{meet_link}</a><br><br>
<em>Remember to join 5 minutes early. This link has been shared with the learner.</em>
</div>"""
    
    provider_auto_message = Message(
        sender_id=current_user.id,
        recipient_id=current_user.id,
        body=provider_message
    )
    db.session.add(provider_auto_message)
    
    db.session.commit()
    
    flash(f"Booking request accepted! A confirmation message with Google Meet link has been sent to {booking_request.learner.username}.", "success")
    return redirect(url_for('main.booking_requests'))

@bp.route('/reject_booking/<int:request_id>', methods=['POST'])
@login_required
def reject_booking(request_id):
    booking_request = BookingRequest.query.get_or_404(request_id)
    
    if booking_request.provider_id != current_user.id:
        abort(403)
    
    if booking_request.status != 'pending':
        flash("This booking request is no longer pending.", "warning")
        return redirect(url_for('main.booking_requests'))
    
    booking_request.status = 'rejected'
    booking_request.updated_at = datetime.utcnow()
    
    db.session.commit()
    
    flash("Booking request rejected.", "info")
    return redirect(url_for('main.booking_requests'))

@bp.route('/messages')
@login_required
def messages():
    sent_users = db.session.query(User).join(Message, User.id == Message.recipient_id).filter(Message.sender_id == current_user.id).distinct().all()
    recv_users = db.session.query(User).join(Message, User.id == Message.sender_id).filter(Message.recipient_id == current_user.id).distinct().all()
    all_partners = {u.id: u for u in (sent_users + recv_users)}.values()
    
    connected_partners = []
    for partner in all_partners:
        connection_status = check_connection_status(current_user.id, partner.id)
        if connection_status == 'accepted':
            connected_partners.append(partner)
    
    return render_template('main/messages.html', partners=connected_partners)

@bp.route('/message/<username>', methods=['GET','POST'])
@login_required
def message_user(username):
    recipient = User.query.filter_by(username=username).first_or_404()
    form = MessageForm()
    
    connection_status = check_connection_status(current_user.id, recipient.id)
    
    if connection_status != 'accepted':
        flash("You must be connected with this person to send messages.", "warning")
        return redirect(url_for('main.profile', username=username))
    
    if form.validate_on_submit():
        if recipient.id == current_user.id:
            flash("You cannot message yourself.", "warning")
            return redirect(url_for('main.messages'))
        msg = Message(sender_id=current_user.id, recipient_id=recipient.id, body=form.body.data)
        db.session.add(msg)
        db.session.commit()
        flash("Message sent.", "success")
        return redirect(url_for('main.message_user', username=username))
    unread = Message.query.filter_by(sender_id=recipient.id, recipient_id=current_user.id, is_read=False).all()
    for m in unread:
        m.is_read = True
    if unread:
        db.session.commit()
    conv = Message.query.filter(
        ((Message.sender_id==current_user.id) & (Message.recipient_id==recipient.id)) |
        ((Message.sender_id==recipient.id) & (Message.recipient_id==current_user.id))
    ).order_by(Message.timestamp.asc()).all()
    return render_template('main/message_thread.html', recipient=recipient, form=form, conv=conv)

@bp.route('/posts')
@login_required
def posts():
    connected_user_ids = []
    
    sent_connections = current_user.connections_sent.filter_by(status='accepted').all()
    received_connections = current_user.connections_received.filter_by(status='accepted').all()
    
    for conn in sent_connections:
        connected_user_ids.append(conn.recipient_id)
    for conn in received_connections:
        connected_user_ids.append(conn.sender_id)
    
    connected_user_ids.append(current_user.id)
    
    posts = Post.query.filter(Post.author_id.in_(connected_user_ids)).order_by(Post.created_at.desc()).all()
    
    for post in posts:
        post.is_liked = PostLike.query.filter_by(user_id=current_user.id, post_id=post.id).first() is not None
        post.like_count = post.likes.count()
        post.comment_count = post.comments.count()
    
    return render_template('main/posts.html', posts=posts, form=CommentForm())

@bp.route('/create_post', methods=['GET', 'POST'])
@login_required
def create_post():
    form = PostForm()
    if form.validate_on_submit():
        post = Post(
            author_id=current_user.id,
            title=form.title.data,
            content=form.content.data
        )
        db.session.add(post)
        db.session.commit()
        flash('Your post has been shared!', 'success')
        return redirect(url_for('main.posts'))
    
    return render_template('main/create_post.html', form=form)

@bp.route('/like_post/<int:post_id>', methods=['POST'])
@login_required
def like_post(post_id):
    post = Post.query.get_or_404(post_id)
    
    existing_like = PostLike.query.filter_by(user_id=current_user.id, post_id=post_id).first()
    
    if existing_like:
        db.session.delete(existing_like)
        db.session.commit()
        flash('Post unliked', 'info')
    else:
        like = PostLike(user_id=current_user.id, post_id=post_id)
        db.session.add(like)
        db.session.commit()
        flash('Post liked!', 'success')
    
    return redirect(url_for('main.posts'))

@bp.route('/comment_post/<int:post_id>', methods=['POST'])
@login_required
def comment_post(post_id):
    post = Post.query.get_or_404(post_id)
    form = CommentForm()
    
    if form.validate_on_submit():
        comment = PostComment(
            user_id=current_user.id,
            post_id=post_id,
            content=form.content.data
        )
        db.session.add(comment)
        db.session.commit()
        flash('Comment added!', 'success')
    
    return redirect(url_for('main.posts'))

@bp.route('/delete_post/<int:post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    
    if post.author_id != current_user.id:
        abort(403)
    
    db.session.delete(post)
    db.session.commit()
    flash('Post deleted', 'info')
    return redirect(url_for('main.posts'))
