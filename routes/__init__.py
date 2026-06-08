from .auth import auth_bp
from .buildings import buildings_bp
from .energy import energy_bp
from .statistics import statistics_bp
from .alerts import alerts_bp
from .prediction import prediction_bp
from .report import report_bp

def register_blueprints(app):
    app.register_blueprint(auth_bp)
    app.register_blueprint(buildings_bp)
    app.register_blueprint(energy_bp)
    app.register_blueprint(statistics_bp)
    app.register_blueprint(alerts_bp)
    app.register_blueprint(prediction_bp)
    app.register_blueprint(report_bp)