from flask import Blueprint, render_template
from flask_login import login_required, current_user

# Blueprint name 'seed_node' makes endpoints resolve as 'seed_node.<view>'
# e.g. url_for('seed_node.seed_a_node_page') used by the profile dropdown in
# base.html. Registering this endpoint fixes the BuildError that occurred when
# the dashboard rendered the dropdown before the route existed.
seed_node_bp = Blueprint('seed_node', __name__)


@seed_node_bp.route('/seed-a-node/')
@login_required
def seed_a_node_page():
    """Landing page for users who want to seed / run a MusicChain network node."""
    title = "MusicChain-Seed a Node"
    return render_template('seed_a_node.html', title=title, user=current_user)


@seed_node_bp.route('/referral-grants/')
@login_required
def referral_grants_page():
    """Referral grants overview for users who seed / run a node."""
    title = "MusicChain-Referral Grants"
    return render_template('referral_grants.html', title=title, user=current_user)
