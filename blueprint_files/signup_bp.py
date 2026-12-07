from flask import Blueprint, request, redirect, url_for, render_template, flash
from flask_bcrypt import Bcrypt
from flask_login import current_user


bcrypt = Bcrypt()


