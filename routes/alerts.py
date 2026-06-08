from flask import Blueprint, request, jsonify
from database import get_db_connection

alerts_bp = Blueprint('alerts', __name__, url_prefix='/api/alerts')

@alerts_bp.route('', methods=['GET'])
def get_alerts():
    try:
        resolved = request.args.get('resolved', 'false').lower() == 'true'
        limit = request.args.get('limit', 50, type=int)
        with get_db_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT 
                    a.id,
                    a.building_id,
                    a.alert_type,
                    a.current_value,
                    a.threshold_value,
                    a.message,
                    a.alert_time,
                    a.is_resolved,
                    a.alert_level,          # 新增
                    a.exceed_count,         # 新增
                    b.name as building_name,
                    b.category_name
                FROM alerts a
                LEFT JOIN buildings b ON a.building_id = b.id
                WHERE a.is_resolved = %s
                ORDER BY a.alert_time DESC
                LIMIT %s
            """, (resolved, limit))
            alerts = cursor.fetchall()
            for alert in alerts:
                if alert['alert_time']:
                    alert['alert_time'] = alert['alert_time'].strftime('%Y-%m-%d %H:%M:%S')
                if not alert['building_name']:
                    alert['building_name'] = f"楼宇ID:{alert['building_id']}"
            return jsonify({'code': 200, 'data': alerts, 'message': 'success'})
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500

@alerts_bp.route('/<int:alert_id>/resolve', methods=['PUT'])
def resolve_alert(alert_id):
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE alerts SET is_resolved = 1, resolve_time = NOW() WHERE id = %s", (alert_id,))
            affected = cursor.rowcount
        if affected > 0:
            return jsonify({'code': 200, 'message': '告警已解决'})
        else:
            return jsonify({'code': 404, 'message': '告警不存在'}), 404
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500