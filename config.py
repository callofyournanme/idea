import os

class Config:
    # JWT
    SECRET_KEY = os.getenv('JWT_SECRET', 'your-secret-key-change-in-production')
    JWT_ALGORITHM = 'HS256'
    JWT_EXPIRATION_HOURS = 24

    # 数据库
    DB_CONFIG = {
        'host': 'localhost',
        'port': 3306,
        'user': 'root',
        'password': '123456',
        'database': 'energy_management_system',
        'charset': 'utf8mb4',
        'pool_name': 'mypool',
        'pool_size': 10
    }

    # CORS 允许的前端地址
    CORS_ORIGIN = 'http://localhost:8080'