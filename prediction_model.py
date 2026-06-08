import numpy as np
from sklearn.preprocessing import PolynomialFeatures
from sklearn.linear_model import LinearRegression

def predict_electric_usage(history_values):
    """
    基于多项式回归 + 季节性调整预测未来7天用电量
    :param history_values: list of float, 过去14天的用电量（按时间顺序，最近一天在最后）
    :return: list of float, 未来7天的预测值
    """
    if len(history_values) < 14:
        # 数据不足时使用简单线性增长模拟
        return [history_values[-1] + i * 10 for i in range(1, 8)]

    # 构造特征：时间索引 (0..13) 和 季节性正弦项（周期7天）
    X = np.arange(len(history_values)).reshape(-1, 1)
    seasonal = np.sin(2 * np.pi * X / 7).reshape(-1, 1)
    X_poly = PolynomialFeatures(degree=2).fit_transform(X)  # 二次项
    X_combined = np.hstack([X_poly, seasonal])              # 合并特征

    y = np.array(history_values).reshape(-1, 1)

    model = LinearRegression()
    model.fit(X_combined, y)

    # 预测未来7天
    future_steps = np.arange(len(history_values), len(history_values) + 7).reshape(-1, 1)
    future_seasonal = np.sin(2 * np.pi * future_steps / 7).reshape(-1, 1)
    future_poly = PolynomialFeatures(degree=2).fit_transform(future_steps)
    future_combined = np.hstack([future_poly, future_seasonal])

    predictions = model.predict(future_combined).flatten().tolist()
    # 确保预测值为正且合理
    predictions = [max(0, int(round(p))) for p in predictions]
    return predictions