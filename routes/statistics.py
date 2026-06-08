from flask import Blueprint, jsonify
from datetime import datetime
from database import get_db_connection

statistics_bp = Blueprint('statistics', __name__, url_prefix='/api/statistics')

@statistics_bp.route('', methods=['GET'])
def get_statistics():
    try:
        now = datetime.now()
        today = now.date()
        current_hour = now.hour
        with get_db_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT 
                    SUM(e.water_usage) as total_water,
                    SUM(e.electric_usage) as total_electric,
                    SUM(e.gas_usage) as total_gas,
                    COUNT(CASE WHEN e.water_usage > b.water_threshold 
                                OR e.electric_usage > b.electric_threshold 
                                OR e.gas_usage > b.gas_threshold THEN 1 END) as over_limit_count
                FROM buildings b
                LEFT JOIN energy_hourly e ON b.id = e.building_id AND e.record_date = %s AND e.hour = %s
            """, (today, current_hour))
            stats = cursor.fetchone()
            return jsonify({
                'code': 200,
                'data': {
                    'total_water': float(stats['total_water'] or 0),
                    'total_electric': int(stats['total_electric'] or 0),
                    'total_gas': float(stats['total_gas'] or 0),
                    'over_limit_count': stats['over_limit_count'] or 0
                },
                'message': 'success'
            })
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500