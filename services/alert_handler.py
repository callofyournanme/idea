# services/alert_handler.py
from datetime import datetime
from database import get_db_connection

def handle_alerts(building_id, alert_type, current_value, threshold_value, building_name):
    """
    增强版告警处理：根据当前值与阈值的关系，决定触发/更新告警或自动解决。
    """
    if current_value > threshold_value:
        _trigger_or_update_alert(building_id, alert_type, current_value, threshold_value, building_name)
    else:
        _auto_resolve_alert(building_id, alert_type, building_name)

def _trigger_or_update_alert(building_id, alert_type, current_value, threshold_value, building_name):
    """超过阈值：触发新告警或更新现有未解决的告警"""
    now = datetime.now()
    # 计算超标比例并确定告警级别
    exceed_ratio = (current_value - threshold_value) / threshold_value
    if exceed_ratio >= 0.5:
        level = 'critical'
    elif exceed_ratio >= 0.2:
        level = 'warning'
    else:
        level = 'notice'

    message = f"{building_name}的{alert_type}用量为{current_value}，超过阈值{threshold_value} (超标{exceed_ratio*100:.1f}%)"

    with get_db_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        # 查找同一楼宇、同类型、未解决的告警
        cursor.execute("""
            SELECT id, exceed_count
            FROM alerts
            WHERE building_id = %s AND alert_type = %s AND is_resolved = 0
            ORDER BY alert_time DESC
            LIMIT 1
        """, (building_id, alert_type))
        existing = cursor.fetchone()

        if existing:
            # 更新：增加连续超标次数，刷新时间和消息
            new_exceed_count = existing['exceed_count'] + 1
            cursor.execute("""
                UPDATE alerts
                SET current_value = %s,
                    alert_time = %s,
                    message = %s,
                    alert_level = %s,
                    exceed_count = %s
                WHERE id = %s
            """, (current_value, now, message, level, new_exceed_count, existing['id']))
        else:
            # 插入新告警，连续超标次数初始为1
            cursor.execute("""
                INSERT INTO alerts
                (building_id, alert_type, current_value, threshold_value, message,
                 alert_time, is_resolved, alert_level, exceed_count)
                VALUES (%s, %s, %s, %s, %s, %s, 0, %s, 1)
            """, (building_id, alert_type, current_value, threshold_value, message,
                  now, level))
        conn.commit()

def _auto_resolve_alert(building_id, alert_type, building_name):
    """当能耗低于阈值时，自动解决该楼宇该类型的所有未解决告警"""
    with get_db_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT id FROM alerts
            WHERE building_id = %s AND alert_type = %s AND is_resolved = 0
        """, (building_id, alert_type))
        unresolved = cursor.fetchall()
        if unresolved:
            for alert in unresolved:
                cursor.execute("""
                    UPDATE alerts
                    SET is_resolved = 1,
                        resolve_time = NOW(),
                        resolution_note = '自动恢复：能耗已降至阈值以下'
                    WHERE id = %s
                """, (alert['id'],))
            conn.commit()
            print(f"[告警自动解决] {building_name} - {alert_type}")