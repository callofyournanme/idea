import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
from sklearn.preprocessing import MinMaxScaler

class LSTMModel(nn.Module):
    def __init__(self, input_size=1, hidden_size=64, num_layers=2, output_size=1):
        super(LSTMModel, self).__init__()
        self.lstm = nn.LSTM(input_size, hidden_size, num_layers, batch_first=True)
        self.fc = nn.Linear(hidden_size, output_size)
    def forward(self, x):
        out, _ = self.lstm(x)
        out = out[:, -1, :]
        out = self.fc(out)
        return out

class LSTMPredictor:
    def __init__(self, look_back=7, epochs=50, hidden_size=64):
        self.look_back = look_back
        self.epochs = epochs
        self.hidden_size = hidden_size
        self.model = None
        self.scaler = MinMaxScaler(feature_range=(-1, 1))
        self.is_trained = False
        self.loss_history = []

    def prepare_data(self, data_series):
        X, y = [], []
        for i in range(len(data_series) - self.look_back):
            X.append(data_series[i:i+self.look_back])
            y.append(data_series[i+self.look_back])
        return np.array(X), np.array(y)

    def train(self, historical_values):
        if len(historical_values) < self.look_back + 1:
            raise ValueError(f"历史数据不足，至少需要 {self.look_back + 1} 条")
        data = np.array(historical_values, dtype=np.float32).reshape(-1, 1)
        scaled_data = self.scaler.fit_transform(data)
        scaled_series = scaled_data.flatten()
        X, y = self.prepare_data(scaled_series)
        X = X.reshape(X.shape[0], X.shape[1], 1)
        X_tensor = torch.tensor(X, dtype=torch.float32)
        y_tensor = torch.tensor(y, dtype=torch.float32).view(-1, 1)

        self.model = LSTMModel(input_size=1, hidden_size=self.hidden_size, num_layers=2, output_size=1)
        criterion = nn.MSELoss()
        optimizer = optim.Adam(self.model.parameters(), lr=0.001)
        self.model.train()
        self.loss_history = []
        for epoch in range(self.epochs):
            optimizer.zero_grad()
            output = self.model(X_tensor)
            loss = criterion(output, y_tensor)
            loss.backward()
            optimizer.step()
            self.loss_history.append(loss.item())
            if (epoch+1) % 20 == 0:
                print(f"Epoch {epoch+1}/{self.epochs}, Loss: {loss.item():.6f}")
        self.is_trained = True

    def predict_future(self, last_sequence, days=7):
        if not self.is_trained:
            raise Exception("模型未训练")
        self.model.eval()
        last_seq = np.array(last_sequence, dtype=np.float32).reshape(-1, 1)
        scaled_last_seq = self.scaler.transform(last_seq).flatten()
        current_seq = scaled_last_seq[-self.look_back:].tolist()
        predictions = []
        for _ in range(days):
            input_tensor = torch.tensor(current_seq, dtype=torch.float32).view(1, self.look_back, 1)
            with torch.no_grad():
                pred_scaled = self.model(input_tensor).item()
            predictions.append(pred_scaled)
            current_seq.pop(0)
            current_seq.append(pred_scaled)
        pred_array = np.array(predictions, dtype=np.float32).reshape(-1, 1)
        pred_original = self.scaler.inverse_transform(pred_array).flatten()
        last_loss = self.loss_history[-1] if self.loss_history else None
        return pred_original, last_loss