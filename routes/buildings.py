from flask import Blueprint, request, jsonify
from database import get_db_connection

buildings_bp = Blueprint('buildings', __name__, url_prefix='/api/buildings')

@buildings_bp.route('/', methods=['GET'])
def get_buildings():
    try:
        category = request.args.get('category')
        with get_db_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            if category:
                cursor.execute("SELECT * FROM buildings WHERE category = %s ORDER BY id", (category,))
            else:
                cursor.execute("SELECT * FROM buildings ORDER BY category, id")
            buildings = cursor.fetchall()
        return jsonify({'code': 200, 'data': buildings, 'message': 'success'})
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500