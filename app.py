from flask import Flask
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler
import atexit

from config import Config
from database import init_db_pool
from routes import register_blueprints
from services.energy_updater import perform_energy_update

app = Flask(__name__)
app.config.from_object(Config)

# CORS 配置
CORS(app, resources={r"/*": {"origins": "*"}})

# 初始化数据库连接池
init_db_pool()

# 注册蓝图
register_blueprints(app)

# 启动定时任务（每30分钟执行一次）
scheduler = BackgroundScheduler()
scheduler.add_job(func=perform_energy_update, trigger='interval', minutes=30, id='energy_update_job')
scheduler.start()
atexit.register(lambda: scheduler.shutdown())

if __name__ == '__main__':
    print("=" * 50)
    print("智慧能源管理系统后端服务")
    print("服务地址: http://localhost:5000")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=True)