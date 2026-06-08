import numpy as np

def linear_predict(y):
    x = np.arange(len(y))
    coeffs = np.polyfit(x, y, 1)
    a, b = coeffs[0], coeffs[1]
    future_x = np.arange(14, 21)
    predictions = a * future_x + b
    return predictions

def quadratic_predict(y):
    x = np.arange(len(y))
    coeffs = np.polyfit(x, y, 2)
    a, b, c = coeffs[0], coeffs[1], coeffs[2]
    future_x = np.arange(14, 21)
    predictions = a * future_x**2 + b * future_x + c
    return predictions

def exponential_predict(y):
    alpha = 0.3
    smoothed = [y[0]]
    for val in y[1:]:
        smoothed.append(alpha * val + (1 - alpha) * smoothed[-1])
    last_smoothed = smoothed[-1]
    trend = smoothed[-1] - smoothed[-2] if len(smoothed) >= 2 else 0
    predictions = [last_smoothed + trend * (i+1) for i in range(7)]
    return np.array(predictions)

def moving_average_predict(y):
    window = 3
    baseline = np.mean(y[-window:])
    return np.full(7, baseline)

def lstm_predict(predictor, last_sequence, days=7):
    return predictor.predict_future(last_sequence, days)