from flask import Blueprint, request, jsonify
import bcrypt
from datetime import datetime
from database import get_db_connection
from utils.jwt_utils import generate_token, login_required

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')
    confirm = data.get('confirm_password', '')

    if not username or not password:
        return jsonify({'code': 400, 'message': '用户名和密码不能为空'}), 400
    if password != confirm:
        return jsonify({'code': 400, 'message': '两次输入的密码不一致'}), 400
    if len(password) < 6:
        return jsonify({'code': 400, 'message': '密码至少6位'}), 400

    with get_db_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT userId FROM users WHERE userName = %s", (username,))
        if cursor.fetchone():
            return jsonify({'code': 400, 'message': '用户名已存在'}), 400

        salt = bcrypt.gensalt()
        pwd_hash = bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (userName, passwordHash, role, createdAt) VALUES (%s, %s, 'operator', NOW())",
            (username, pwd_hash)
        )
        conn.commit()
        user_id = cursor.lastrowid

    token = generate_token(user_id, username, 'operator')
    return jsonify({
        'code': 200,
        'data': {
            'token': token,
            'user': {'userId': user_id, 'username': username, 'role': 'operator'}
        },
        'message': '注册成功'
    })

@auth_bp.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '')

        if not username or not password:
            return jsonify({'code': 400, 'message': '用户名和密码不能为空'}), 400

        with get_db_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT userId, userName, passwordHash, role FROM users WHERE userName = %s", (username,))
            user = cursor.fetchone()

        if not user:
            return jsonify({'code': 401, 'message': '用户名或密码错误'}), 401

        if not bcrypt.checkpw(password.encode('utf-8'), user['passwordHash'].encode('utf-8')):
            return jsonify({'code': 401, 'message': '用户名或密码错误'}), 401

        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET lastLogin = NOW() WHERE userId = %s", (user['userId'],))
            conn.commit()

        token = generate_token(user['userId'], user['userName'], user['role'])

        return jsonify({
            'code': 200,
            'data': {
                'token': token,
                'user': {
                    'userId': user['userId'],
                    'username': user['userName'],
                    'role': user['role']
                }
            },
            'message': '登录成功'
        })
    except Exception as e:
        print(f"登录错误: {e}")
        return jsonify({'code': 500, 'message': str(e)}), 500

@auth_bp.route('/me', methods=['GET'])
@login_required
def get_current_user():
    user = request.user
    return jsonify({
        'code': 200,
        'data': {
            'userId': user['user_id'],
            'username': user['username'],
            'role': user['role']
        },
        'message': 'success'
    })