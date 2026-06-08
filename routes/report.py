from flask import Blueprint, request, jsonify
from datetime import datetime, timedelta
import numpy as np
from database import get_db_connection

report_bp = Blueprint('report', __name__, url_prefix='/api/report')

@report_bp.route('/export', methods=['POST'])
def export_report():
    try:
        data = request.get_json()
        report_type = data.get('type', 'summary')
        start_date_str = data.get('start_date')
        end_date_str = data.get('end_date')
        include_prediction = data.get('include_prediction', False)
        building_id = data.get('building_id', None)
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date() if start_date_str else None
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date() if end_date_str else None
        with get_db_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            if building_id:
                cursor.execute("SELECT id, name, category_name, water_threshold, electric_threshold, gas_threshold FROM buildings WHERE id = %s", (building_id,))
            else:
                cursor.execute("SELECT id, name, category_name, water_threshold, electric_threshold, gas_threshold FROM buildings")
            buildings = cursor.fetchall()
            if start_date and end_date:
                cursor.execute("""
                    SELECT building_id, record_date,
                           SUM(water_usage) as total_water,
                           SUM(electric_usage) as total_electric,
                           SUM(gas_usage) as total_gas
                    FROM energy_data
                    WHERE record_date BETWEEN %s AND %s
                    GROUP BY building_id, record_date
                    ORDER BY building_id, record_date
                """, (start_date, end_date))
                rows = cursor.fetchall()
                energy_map = {}
                total_water_all = 0.0
                total_electric_all = 0
                total_gas_all = 0.0
                for row in rows:
                    bid = row['building_id']
                    date_str = row['record_date'].strftime('%Y-%m-%d')
                    if bid not in energy_map:
                        energy_map[bid] = {}
                    energy_map[bid][date_str] = {
                        'water': float(row['total_water']),
                        'electric': int(row['total_electric']),
                        'gas': float(row['total_gas'])
                    }
                    total_water_all += float(row['total_water'])
                    total_electric_all += int(row['total_electric'])
                    total_gas_all += float(row['total_gas'])
                summary = {
                    'total_water': round(total_water_all, 1),
                    'total_electric': int(total_electric_all),
                    'total_gas': round(total_gas_all, 1)
                }
            else:
                cursor.execute("""
                    SELECT b.id, b.name,
                           COALESCE(e.water_usage, 0) as water,
                           COALESCE(e.electric_usage, 0) as electric,
                           COALESCE(e.gas_usage, 0) as gas
                    FROM buildings b
                    LEFT JOIN (
                        SELECT building_id, water_usage, electric_usage, gas_usage
                        FROM energy_data e1
                        WHERE (building_id, record_date) IN (
                            SELECT building_id, MAX(record_date)
                            FROM energy_data
                            GROUP BY building_id
                        )
                    ) e ON b.id = e.building_id
                """)
                latest = cursor.fetchall()
                summary = {
                    'total_water': round(sum(float(row['water']) for row in latest), 1),
                    'total_electric': int(sum(int(row['electric']) for row in latest)),
                    'total_gas': round(sum(float(row['gas']) for row in latest), 1)
                }
                energy_map = None
            alerts = []
            if report_type in ('alert', 'summary'):
                alert_where = ""
                params = []
                if start_date and end_date:
                    start_dt = datetime.combine(start_date, datetime.min.time())
                    end_dt = datetime.combine(end_date, datetime.max.time())
                    alert_where = "WHERE a.alert_time BETWEEN %s AND %s"
                    params = [start_dt, end_dt]
                cursor.execute(f"""
                    SELECT a.id, a.building_id, a.alert_type, a.current_value, a.threshold_value,
                           a.message, a.alert_time, a.is_resolved,
                           b.name as building_name
                    FROM alerts a
                    JOIN buildings b ON a.building_id = b.id
                    {alert_where}
                    ORDER BY a.alert_time DESC
                """, tuple(params))
                alerts = cursor.fetchall()
                for alert in alerts:
                    alert['alert_time'] = alert['alert_time'].strftime('%Y-%m-%d %H:%M:%S')
            predictions = None
            if include_prediction:
                pred_building_id = building_id if building_id else buildings[0]['id']
                cursor.execute("""
                    SELECT electric_usage
                    FROM energy_data
                    WHERE building_id = %s
                    ORDER BY record_date DESC
                    LIMIT 14
                """, (pred_building_id,))
                hist = cursor.fetchall()
                if len(hist) >= 7:
                    hist_vals = [float(row['electric_usage']) for row in reversed(hist)]
                    y = np.array(hist_vals)
                    x = np.arange(len(y))
                    coeffs = np.polyfit(x, y, 1)
                    a, b = coeffs
                    future_x = np.arange(14, 21)
                    pred_vals = a * future_x + b
                    pred_vals = np.maximum(pred_vals, 0)
                    predictions = [int(round(v)) for v in pred_vals]
                else:
                    predictions = [0]*7
            buildings_detail = []
            if report_type in ('detail', 'summary'):
                for b in buildings:
                    bid = b['id']
                    item = {
                        'id': bid,
                        'name': b['name'],
                        'category': b['category_name'],
                        'water_threshold': float(b['water_threshold']) if b['water_threshold'] else None,
                        'electric_threshold': int(b['electric_threshold']) if b['electric_threshold'] else None,
                        'gas_threshold': float(b['gas_threshold']) if b['gas_threshold'] else None
                    }
                    if start_date and end_date and energy_map and bid in energy_map:
                        details = []
                        total_water = 0.0
                        total_electric = 0
                        total_gas = 0.0
                        date_range = [start_date + timedelta(days=i) for i in range((end_date - start_date).days + 1)]
                        for d in date_range:
                            date_str = d.strftime('%Y-%m-%d')
                            if date_str in energy_map[bid]:
                                vals = energy_map[bid][date_str]
                                details.append({
                                    'date': date_str,
                                    'water': vals['water'],
                                    'electric': vals['electric'],
                                    'gas': vals['gas']
                                })
                                total_water += vals['water']
                                total_electric += vals['electric']
                                total_gas += vals['gas']
                            else:
                                details.append({
                                    'date': date_str,
                                    'water': 0,
                                    'electric': 0,
                                    'gas': 0
                                })
                        item['details'] = details
                        item['total_water'] = round(total_water, 1)
                        item['total_electric'] = int(total_electric)
                        item['total_gas'] = round(total_gas, 1)
                    else:
                        cursor.execute("""
                            SELECT water_usage, electric_usage, gas_usage
                            FROM energy_data
                            WHERE building_id = %s
                            ORDER BY record_date DESC
                            LIMIT 1
                        """, (bid,))
                        latest_row = cursor.fetchone()
                        if latest_row:
                            item['water'] = float(latest_row['water_usage'])
                            item['electric'] = int(latest_row['electric_usage'])
                            item['gas'] = float(latest_row['gas_usage'])
                        else:
                            item['water'] = 0
                            item['electric'] = 0
                            item['gas'] = 0
                    buildings_detail.append(item)
            cursor.close()
        return jsonify({
            'code': 200,
            'data': {
                'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'report_type': report_type,
                'time_range': {
                    'start': start_date.strftime('%Y-%m-%d') if start_date else None,
                    'end': end_date.strftime('%Y-%m-%d') if end_date else None
                },
                'summary': summary,
                'buildings': buildings_detail,
                'alerts': alerts,
                'predictions': predictions
            },
            'message': 'success'
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'code': 500, 'message': str(e)}), 500