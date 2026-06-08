from flask import Blueprint, request, jsonify
from datetime import datetime, timedelta
import numpy as np
import random
from database import get_db_connection
from services.lstm_predictor import LSTMPredictor
from services.prediction_utils import linear_predict, quadratic_predict, exponential_predict, moving_average_predict

prediction_bp = Blueprint('prediction', __name__, url_prefix='/api/prediction')

FIELD_MAP = {
    'electric': 'electric_usage',
    'water': 'water_usage',
    'gas': 'gas_usage'
}

@prediction_bp.route('', methods=['GET'])
def get_prediction():
    try:
        building_id = request.args.get('building_id', 1, type=int)
        method = request.args.get('method', 'linear')
        energy_type = request.args.get('energy_type', 'electric')
        history_days = request.args.get('history_days', 60, type=int)

        if energy_type not in FIELD_MAP:
            return jsonify({'code': 400, 'message': '不支持的能源类型'}), 400
        if method == 'lstm' and history_days not in [40, 60, 90]:
            return jsonify({'code': 400, 'message': 'history_days 必须是 40, 60 或 90'}), 400

        db_field = FIELD_MAP[energy_type]
        today = datetime.now().date()
        days_history = history_days if method == 'lstm' else 14
        start_date = today - timedelta(days=days_history)
        end_date = today

        with get_db_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(f"""
                SELECT record_date, {db_field} as value
                FROM energy_data
                WHERE building_id = %s AND record_date BETWEEN %s AND %s
                ORDER BY record_date ASC
            """, (building_id, start_date, end_date))
            rows = cursor.fetchall()

        if not rows and method == 'lstm':
            return jsonify({'code': 400, 'message': f'LSTM预测需要至少{history_days}天历史数据'}), 400

        # 补全缺失日期
        date_range = [start_date + timedelta(days=i) for i in range((end_date - start_date).days + 1)]
        value_by_date = {row['record_date']: float(row['value']) for row in rows}  # 关键：转为float

        values = []
        # 初始化默认值（根据能源类型）
        if energy_type == 'electric':
            last_val = 3000.0
        elif energy_type == 'water':
            last_val = 150.0
        else:
            last_val = 80.0

        for d in date_range:
            if d in value_by_date:
                last_val = value_by_date[d]
                values.append(last_val)
            else:
                # 缺失时加小扰动
                last_val = max(0, last_val + random.uniform(-20, 20))
                values.append(last_val)

        if method == 'lstm' and len(values) < history_days - 5:
            return jsonify({'code': 400, 'message': f'历史数据不足，实际只有{len(values)}天，需要至少{history_days}天'}), 400

        recent_14 = values[-14:]
        y = np.array(recent_14)
        history_7 = y[-7:].astype(int).tolist()

        # 预测
        if method == 'linear':
            predictions = linear_predict(y)
        elif method == 'quadratic':
            predictions = quadratic_predict(y)
        elif method == 'exponential':
            predictions = exponential_predict(y)
        elif method == 'moving_average':
            predictions = moving_average_predict(y)
        elif method == 'lstm':
            if history_days == 40:
                look_back, epochs, hidden_size = 14, 40, 64
            elif history_days == 60:
                look_back, epochs, hidden_size = 21, 60, 96
            else:
                look_back, epochs, hidden_size = 30, 80, 128
            predictor = LSTMPredictor(look_back=look_back, epochs=epochs, hidden_size=hidden_size)
            predictor.train(values)
            last_seq = values[-look_back:]
            preds, _ = predictor.predict_future(last_seq, days=7)
            predictions = np.array(preds)
        else:
            return jsonify({'code': 400, 'message': f'不支持的预测方法: {method}'}), 400

        predictions = np.maximum(predictions, 0)
        predict_vals = [int(round(v)) for v in predictions]

        history_dates = [(today - timedelta(days=6-i)).strftime('%m-%d') for i in range(7)]
        predict_dates = [(today + timedelta(days=i+1)).strftime('%m-%d') for i in range(7)]

        return jsonify({
            'code': 200,
            'data': {
                'history': history_7,
                'history_dates': history_dates,
                'predict': predict_vals,
                'predict_dates': predict_dates,
                'method': method,
                'energy_type': energy_type,
                'history_days_used': days_history if method == 'lstm' else 14
            }
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'code': 500, 'message': str(e)}), 500