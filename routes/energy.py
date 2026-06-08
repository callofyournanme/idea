from flask import Blueprint, request, jsonify
from datetime import datetime, timedelta, date
from database import get_db_connection
from services.energy_updater import perform_energy_update

energy_bp = Blueprint('energy', __name__, url_prefix='/api/energy')

@energy_bp.route('/realtime', methods=['GET'])
def get_realtime_energy():
    try:
        now = datetime.now()
        today = now.date()
        current_hour = now.hour
        with get_db_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT 
                    b.*,
                    e.water_usage,
                    e.electric_usage,
                    e.gas_usage,
                    CONCAT(e.record_date, ' ', LPAD(e.hour, 2, '0'), ':00') as last_update,
                    CASE 
                        WHEN e.water_usage > b.water_threshold THEN 1
                        WHEN e.electric_usage > b.electric_threshold THEN 1
                        WHEN e.gas_usage > b.gas_threshold THEN 1
                        ELSE 0
                    END as is_over_limit
                FROM buildings b
                LEFT JOIN energy_hourly e ON b.id = e.building_id 
                    AND e.record_date = %s AND e.hour = %s
                ORDER BY b.category, b.id
            """, (today, current_hour))
            data = cursor.fetchall()
            for item in data:
                if item['water_usage'] is None:
                    cursor2 = conn.cursor(dictionary=True)
                    cursor2.execute("""
                        SELECT water_usage, electric_usage, gas_usage, 
                               CONCAT(record_date, ' ', LPAD(hour, 2, '0'), ':00') as last_update
                        FROM energy_hourly
                        WHERE building_id = %s
                        ORDER BY record_date DESC, hour DESC
                        LIMIT 1
                    """, (item['id'],))
                    latest = cursor2.fetchone()
                    cursor2.close()
                    if latest:
                        item['water_usage'] = latest['water_usage']
                        item['electric_usage'] = latest['electric_usage']
                        item['gas_usage'] = latest['gas_usage']
                        item['last_update'] = latest['last_update']
                    else:
                        item['water_usage'] = 0
                        item['electric_usage'] = 0
                        item['gas_usage'] = 0
                        item['last_update'] = '暂无数据'
                item['is_over_limit'] = bool(item['is_over_limit'])
                item['threshold'] = {
                    'water': float(item['water_threshold']) if item['water_threshold'] is not None else 0,
                    'electric': int(item['electric_threshold']) if item['electric_threshold'] is not None else 0,
                    'gas': float(item['gas_threshold']) if item['gas_threshold'] is not None else 0
                }
            return jsonify({'code': 200, 'data': data, 'message': 'success'})
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500

@energy_bp.route('/update', methods=['POST'])
def update_energy():
    try:
        perform_energy_update()
        return jsonify({'code': 200, 'message': '实时数据更新成功'})
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500

@energy_bp.route('/compare', methods=['GET'])
def energy_compare():
    try:
        dimension = request.args.get('dimension', 'building')
        time_type = request.args.get('time_type', 'day')
        building_id = None
        if dimension.startswith('building:'):
            building_id = int(dimension.split(':')[1])
        with get_db_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            if building_id is not None:
                trend = []
                today = date.today()
                if time_type == 'day':
                    start_date = today - timedelta(days=6)
                    end_date = today
                    cursor.execute("""
                        SELECT record_date,
                               SUM(electric_usage) as total_electric,
                               SUM(water_usage) as total_water,
                               SUM(gas_usage) as total_gas
                        FROM energy_data
                        WHERE building_id = %s AND record_date BETWEEN %s AND %s
                        GROUP BY record_date
                        ORDER BY record_date ASC
                    """, (building_id, start_date, end_date))
                    rows = cursor.fetchall()
                    data_map = {row['record_date'].strftime('%Y-%m-%d'): row for row in rows}
                    for i in range(7):
                        d = (today - timedelta(days=6-i)).strftime('%Y-%m-%d')
                        if d in data_map:
                            row = data_map[d]
                            trend.append({'record_date': d, 'total_electric': row['total_electric'], 'total_water': row['total_water'], 'total_gas': row['total_gas']})
                        else:
                            trend.append({'record_date': d, 'total_electric': 0, 'total_water': 0, 'total_gas': 0})
                elif time_type == 'month':
                    year = 2026
                    months = [f"{year}-{m:02d}" for m in range(1,13)]
                    cursor.execute("""
                        SELECT YEAR(record_date) as yr, MONTH(record_date) as mon,
                               SUM(electric_usage) as total_electric,
                               SUM(water_usage) as total_water,
                               SUM(gas_usage) as total_gas
                        FROM energy_data
                        WHERE building_id = %s AND YEAR(record_date) = %s
                        GROUP BY YEAR(record_date), MONTH(record_date)
                        ORDER BY mon ASC
                    """, (building_id, year))
                    rows = cursor.fetchall()
                    data_map = {f"{row['yr']:04d}-{row['mon']:02d}": row for row in rows}
                    for month_str in months:
                        if month_str in data_map:
                            row = data_map[month_str]
                            trend.append({'record_date': month_str, 'total_electric': row['total_electric'], 'total_water': row['total_water'], 'total_gas': row['total_gas']})
                        else:
                            trend.append({'record_date': month_str, 'total_electric': 0, 'total_water': 0, 'total_gas': 0})
                elif time_type == 'year':
                    current_year = today.year
                    years = list(range(current_year-4, current_year+1))
                    cursor.execute("""
                        SELECT YEAR(record_date) as yr,
                               SUM(electric_usage) as total_electric,
                               SUM(water_usage) as total_water,
                               SUM(gas_usage) as total_gas
                        FROM energy_data
                        WHERE building_id = %s AND record_date >= DATE_SUB(CURDATE(), INTERVAL 5 YEAR)
                        GROUP BY YEAR(record_date)
                        ORDER BY yr ASC
                    """, (building_id,))
                    rows = cursor.fetchall()
                    data_map = {row['yr']: row for row in rows}
                    for yr in years:
                        if yr in data_map:
                            row = data_map[yr]
                            trend.append({'record_date': str(yr), 'total_electric': row['total_electric'], 'total_water': row['total_water'], 'total_gas': row['total_gas']})
                        else:
                            trend.append({'record_date': str(yr), 'total_electric': 0, 'total_water': 0, 'total_gas': 0})
                else:
                    return jsonify({'code': 400, 'message': '不支持的 time_type'}), 400
                return jsonify({'code': 200, 'data': {'type': 'single_building', 'building_id': building_id, 'trend': trend}, 'message': 'success'})
            else:
                cursor.execute("""
                    SELECT 
                        b.id,
                        b.name,
                        b.category_name,
                        COALESCE(SUM(e.electric_usage), 0) as electric,
                        COALESCE(SUM(e.water_usage), 0) as water,
                        COALESCE(SUM(e.gas_usage), 0) as gas
                    FROM buildings b
                    LEFT JOIN energy_data e ON b.id = e.building_id
                    WHERE e.record_date = (SELECT MAX(record_date) FROM energy_data)
                    GROUP BY b.id, b.name, b.category_name
                """)
                buildings_compare = cursor.fetchall()
                return jsonify({'code': 200, 'data': {'type': 'buildings_compare', 'buildings': buildings_compare}, 'message': 'success'})
    except Exception as e:
        return jsonify({'code': 500, 'message': str(e)}), 500