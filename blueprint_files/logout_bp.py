from flask import Blueprint, redirect, url_for, request, flash
from flask_login import logout_user, current_user

logout_bp = Blueprint('logout', __name__)



