"""TV bearer write-bridge for i3lockchain-pipeline playtime, leases, and track interactions."""
import re
from flask import Blueprint, current_app, g, jsonify, request, session
from flask_login import login_user
from extensions import csrf


tv_pipeline_bp = Blueprint('tv_pipeline', __name__)
WRITE_PATH = re.compile(
    r'^/(?:'
    r'api/listening/playback-lease'
    r'|track/\d+/playtime'
    r'|like/\d+'
    r'|boost/\d+'
    r'|follow_track/\d+'
    r'|track/\d+/comment'
    r')$'
)


@tv_pipeline_bp.after_request
def pipeline_api_headers(response):
    if request.path.startswith('/api/tv/'):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        if getattr(g, '_tv_suppress_set_cookie', False) or request.path.startswith('/api/tv/backend/'):
            session.clear()
            session.modified = False
            response.headers.pop('Set-Cookie', None)
    return response


@tv_pipeline_bp.post('/api/tv/backend/<path:target>')
@csrf.exempt
def backend_write(target):
    path = '/' + target
    if not WRITE_PATH.fullmatch(path):
        return jsonify(error='This endpoint is not available on TV.'), 403
    from routes.auth.tv_auth_routes import tv_user
    user = tv_user()
    if user is None:
        return jsonify(authenticated=False, error='TV token required.'), 401
    from musicchain.security.session_security import bind_session_identity
    login_user(user, remember=False)
    bind_session_identity(user)
    session.modified = False
    g._tv_suppress_set_cookie = True
    try:
        endpoint, values = current_app.url_map.bind_to_environ(request.environ).match(path, method='POST')
    except Exception:
        return jsonify(error='Endpoint unavailable.'), 404
    response = current_app.make_response(current_app.view_functions[endpoint](**values))
    if response.is_json:
        payload = response.get_json()
        if isinstance(payload, dict) and 'session_cookie' in payload:
            payload.pop('session_cookie', None)
            response.set_data(current_app.json.dumps(payload))
    return response
