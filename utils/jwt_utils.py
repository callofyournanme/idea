import jwt
from functools import wraps
from flask import request, jsonify
from datetime import datetime, timedelta
from config import Config

def generate_token(user_id, username, role):
    payload = {
        'user_id': user_id,
        'username': username,
        'role': role,
        'exp': datetime.utcnow() + timedelta(hours=Config.JWT_EXPIRATION_HOURS)
    }
    return jwt.encode(payload, Config.SECRET_KEY, algorithm=Config.JWT_ALGORITHM)

def verify_token(token):
    try:
        return jwt.decode(token, Config.SECRET_KEY, algorithms=[Config.JWT_ALGORITHM])
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({'code': 401, 'message': '缺少认证令牌'}), 401
        parts = auth_header.split()
        if parts[0].lower() != 'bearer' or len(parts) != 2:
            return jsonify({'code': 401, 'message': '令牌格式错误'}), 401
        payload = verify_token(parts[1])
        if not payload:
            return jsonify({'code': 401, 'message': '令牌无效或已过期'}), 401
        request.user = payload
        return f(*args, **kwargs)
    return decorated