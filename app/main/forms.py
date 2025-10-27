# app/main/forms.py
from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, SubmitField, IntegerField, TextAreaField
from wtforms.fields import DateTimeLocalField
from wtforms.validators import DataRequired, NumberRange, Optional, Length
from datetime import datetime

class AddSkillForm(FlaskForm):
    name = StringField('Skill name', validators=[DataRequired()])
    submit = SubmitField('Add Skill')

class AddAvailabilityForm(FlaskForm):
    start_time = DateTimeLocalField('Start time', format='%Y-%m-%dT%H:%M', validators=[DataRequired()], default=datetime.utcnow)
    duration_minutes = SelectField('Duration (minutes)', choices=[('30','30'), ('60','60')], default='60', validators=[DataRequired()])
    submit = SubmitField('Add Slot')

class SearchForm(FlaskForm):
    name = StringField('Name', validators=[Optional()])
    skill = StringField('Skill', validators=[Optional()])
    department = StringField('Department', validators=[Optional()])
    date = DateTimeLocalField('Available on (optional)', format='%Y-%m-%dT%H:%M', validators=[Optional()])
    submit = SubmitField('Search')

class ProfileEditForm(FlaskForm):
    department = StringField('Department', validators=[Optional()])
    role = SelectField('Role', choices=[('mentor','Mentor'),('mentee','Mentee'),('both','Both')], validators=[DataRequired()])
    add_skill = StringField('Add skill', validators=[Optional()])
    submit_profile = SubmitField('Save Profile')

class MessageForm(FlaskForm):
    body = TextAreaField('Message', validators=[DataRequired()])
    submit = SubmitField('Send')

class BookingRequestForm(FlaskForm):
    message = TextAreaField('Message (optional)', validators=[Optional()], render_kw={'placeholder': 'Add a message to your booking request...'})
    submit = SubmitField('Send Booking Request')

class PostForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired(), Length(max=200)], render_kw={'placeholder': 'What would you like to share?'})
    content = TextAreaField('Content', validators=[DataRequired()], render_kw={'placeholder': 'Share your thoughts, learnings, or insights...', 'rows': 6})
    submit = SubmitField('Share Post')

class CommentForm(FlaskForm):
    content = TextAreaField('Comment', validators=[DataRequired()], render_kw={'placeholder': 'Write a comment...', 'rows': 3})
    submit = SubmitField('Post Comment')
