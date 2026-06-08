from flask import jsonify

def success(data=None, message='success', code=200):
    return jsonify({'code': code, 'data': data, 'message': message}), code

def error(message='error', code=500):
    return jsonify({'code': code, 'message': message}), code