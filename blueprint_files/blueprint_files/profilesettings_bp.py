from flask import Blueprint, render_template, session
from flask_login import  current_user

profilesettings_bp = Blueprint('profilesettings', __name__)

