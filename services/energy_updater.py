import random
import traceback
from datetime import datetime
from database import get_db_connection
from services.alert_handler import handle_alerts


def calculate_energy_usage(building, current_hour, current_date):
    """
    返回 (water_usage, electric_usage, gas_usage)
    系数已大幅降低，确保正常情况远低于典型阈值
    """
    base_water = float(building.get('base_water') or 0.0)
    base_electric = float(building.get('base_electric') or 0.0)
    base_gas = float(building.get('base_gas') or 0.0)

    # 时段系数（大幅降低高峰值）
    if 7 <= current_hour <= 11:          # 早高峰
        time_factor = 0.85
    elif 18 <= current_hour <= 22:        # 晚高峰
        time_factor = 0.90
    elif current_hour <= 5 or current_hour >= 23:  # 深夜
        time_factor = 0.50
    else:                                 # 其他时段
        time_factor = 0.70

    # 周末系数（几乎不增加）
    weekend_factor = 1.02 if current_date.weekday() >= 5 else 1.0

    # 季节系数（夏季/冬季轻微增加）
    month = current_date.month
    if 6 <= month <= 8:          # 夏季
        electric_season = 1.05
        gas_season = 1.0
    elif 12 <= month <= 2:       # 冬季
        electric_season = 1.02
        gas_season = 1.05
    else:
        electric_season = 1.0
        gas_season = 1.0

    # 随机扰动范围缩小到 ±2%
    water_random = 0.98 + random.random() * 0.04
    electric_random = 0.98 + random.random() * 0.04
    gas_random = 0.98 + random.random() * 0.04

    water_usage = base_water * time_factor * weekend_factor * water_random
    electric_usage = base_electric * time_factor * weekend_factor * electric_season * electric_random
    gas_usage = base_gas * time_factor * weekend_factor * gas_season * gas_random

    return round(water_usage, 1), int(electric_usage), round(gas_usage, 1)

def perform_energy_update():
    """定时执行能耗更新，每小时最多强制注入1条告警，且避免重复告警"""
    now = datetime.now()
    today = now.date()
    current_hour = now.hour

    try:
        with get_db_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT id, name, base_water, base_electric, base_gas,
                       water_threshold, electric_threshold, gas_threshold
                FROM buildings
            """)
            buildings = cursor.fetchall()

            if not buildings:
                print("警告：没有楼宇数据，跳过能耗更新")
                return

            # 记录每个楼宇在本小时已经告警过的能源类型（避免重复告警）
            alerted_types = {b['id']: set() for b in buildings}

            # ========== 1. 正常模拟所有楼宇 ==========
            for b in buildings:
                building_id = b['id']
                building_name = b['name']

                water_usage, electric_usage, gas_usage = calculate_energy_usage(b, current_hour, today)

                # 插入小时数据
                cursor.execute("""
                    INSERT INTO energy_hourly (building_id, record_date, hour, water_usage, electric_usage, gas_usage, is_real_time)
                    VALUES (%s, %s, %s, %s, %s, %s, 1)
                    ON DUPLICATE KEY UPDATE
                        water_usage = VALUES(water_usage),
                        electric_usage = VALUES(electric_usage),
                        gas_usage = VALUES(gas_usage),
                        is_real_time = 1
                """, (building_id, today, current_hour, water_usage, electric_usage, gas_usage))

                # 获取阈值（None 表示无限制）
                water_thr = float(b['water_threshold']) if b['water_threshold'] is not None else None
                electric_thr = float(b['electric_threshold']) if b['electric_threshold'] is not None else None
                gas_thr = float(b['gas_threshold']) if b['gas_threshold'] is not None else None

                # 告警辅助函数：必须超过阈值 5% 才触发，避免轻微波动
                def should_alert(usage, threshold):
                    return threshold is not None and usage > threshold * 1.05

                # 处理正常告警并记录已告警类型
                if should_alert(water_usage, water_thr):
                    handle_alerts(building_id, 'water', water_usage, water_thr, building_name)
                    alerted_types[building_id].add('water')
                if should_alert(electric_usage, electric_thr):
                    handle_alerts(building_id, 'electric', electric_usage, electric_thr, building_name)
                    alerted_types[building_id].add('electric')
                if should_alert(gas_usage, gas_thr):
                    handle_alerts(building_id, 'gas', gas_usage, gas_thr, building_name)
                    alerted_types[building_id].add('gas')

            # ========== 2. 强制注入告警（最多1条，且只选尚未告警的类型） ==========
            num_alerts = random.randint(1, 3)   # 原1-2，现0-1
            if num_alerts > 0 and buildings:
                # 随机抽取楼宇，最多 min(num_alerts, len(buildings))
                candidates = random.sample(buildings, min(num_alerts, len(buildings)))
                for b in candidates:
                    building_id = b['id']
                    building_name = b['name']
                    # 找出本楼宇尚未告警的能源类型
                    available_types = [t for t in ['water', 'electric', 'gas'] if t not in alerted_types[building_id]]
                    if not available_types:
                        continue
                    energy_type = random.choice(available_types)

                    # 获取对应阈值
                    if energy_type == 'water':
                        threshold = b['water_threshold']
                        if threshold is None:
                            continue
                        threshold = float(threshold)
                        forced_value = round(threshold * random.uniform(1.1, 1.3), 1)
                        cursor.execute("""
                            UPDATE energy_hourly
                            SET water_usage = %s
                            WHERE building_id = %s AND record_date = %s AND hour = %s
                        """, (forced_value, building_id, today, current_hour))
                        handle_alerts(building_id, 'water', forced_value, threshold, building_name)
                        print(f"[强制告警] {building_name} 用水量 {forced_value} 超过阈值 {threshold}")

                    elif energy_type == 'electric':
                        threshold = b['electric_threshold']
                        if threshold is None:
                            continue
                        threshold = float(threshold)
                        forced_value = int(threshold * random.uniform(1.1, 1.5))
                        cursor.execute("""
                            UPDATE energy_hourly
                            SET electric_usage = %s
                            WHERE building_id = %s AND record_date = %s AND hour = %s
                        """, (forced_value, building_id, today, current_hour))
                        handle_alerts(building_id, 'electric', forced_value, threshold, building_name)
                        print(f"[强制告警] {building_name} 用电量 {forced_value} 超过阈值 {threshold}")

                    else:  # gas
                        threshold = b['gas_threshold']
                        if threshold is None:
                            continue
                        threshold = float(threshold)
                        forced_value = round(threshold * random.uniform(1.1, 1.5), 1)
                        cursor.execute("""
                            UPDATE energy_hourly
                            SET gas_usage = %s
                            WHERE building_id = %s AND record_date = %s AND hour = %s
                        """, (forced_value, building_id, today, current_hour))
                        handle_alerts(building_id, 'gas', forced_value, threshold, building_name)
                        print(f"[强制告警] {building_name} 燃气用量 {forced_value} 超过阈值 {threshold}")

                    # 记录已强制告警，避免重复
                    alerted_types[building_id].add(energy_type)

            conn.commit()   # 提交所有更改

        # ========== 3. 同步日表 ==========
        #for b in buildings:
            #ync_energy_data(b['id'], today)

        print(f"[能耗更新] {now.strftime('%Y-%m-%d %H:%M:%S')} 完成，强制注入告警数: {num_alerts}")

    except Exception as e:
        print("能耗更新失败：", str(e))
        traceback.print_exc()
        raise   # 重新抛出异常，让调用方处理


# 若此模块被直接执行，可测试运行（需要正确配置数据库）
if __name__ == "__main__":
    perform_energy_update()