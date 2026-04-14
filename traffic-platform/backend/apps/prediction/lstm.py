"""LSTM traffic flow prediction model with time-of-day features."""
import numpy as np
import torch
import torch.nn as nn
from pathlib import Path

SAVED_DIR = Path(__file__).resolve().parent.parent.parent / 'ml_models' / 'saved'
SEQ_LEN = 24   # use last 24 hours to predict next 12
PRED_LEN = 12
FEATURES = 3   # volume, speed, congestion_index
# Input features: volume, speed, congestion_index + sin/cos hour encoding = 5
INPUT_SIZE = 5


def _hour_encode(hours: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Encode hours as sin/cos to capture cyclical pattern. hours shape: (N,)"""
    sin_h = np.sin(2 * np.pi * hours / 24)
    cos_h = np.cos(2 * np.pi * hours / 24)
    return sin_h, cos_h


def _add_time_features(data: np.ndarray, hours: np.ndarray) -> np.ndarray:
    """Add sin/cos hour encoding to each row.
    data shape: (N, 3), hours shape: (N,) — actual hour for each data point.
    Returns shape: (N, 5)
    """
    sin_h, cos_h = _hour_encode(hours.astype(np.float32))
    return np.hstack([data, sin_h.reshape(-1, 1), cos_h.reshape(-1, 1)]).astype(np.float32)


class LSTMModel(nn.Module):
    def __init__(self, input_size=INPUT_SIZE, hidden_size=128, num_layers=2, output_size=FEATURES):
        """Predict one step at a time (output_size=FEATURES=3)."""
        super().__init__()
        self.lstm = nn.LSTM(input_size, hidden_size, num_layers, batch_first=True, dropout=0.2)
        self.fc = nn.Sequential(
            nn.Linear(hidden_size, 64),
            nn.ReLU(),
            nn.Linear(64, output_size),
        )

    def forward(self, x):
        out, _ = self.lstm(x)
        return self.fc(out[:, -1, :])


def train_model(road_id: int, data: np.ndarray, hours: np.ndarray | None = None,
                epochs: int = 100) -> None:
    """Train LSTM with time-of-day features.
    data shape: (N, 3) ordered by time, each row = 1 hour.
    hours shape: (N,) actual hour-of-day (0-23) for each row.
    If hours is None, falls back to i%24 (legacy, less accurate).
    """
    if len(data) < SEQ_LEN + PRED_LEN + 10:
        return

    # Normalize traffic features only (not time features)
    mean = data.mean(axis=0)
    std = data.std(axis=0) + 1e-8
    norm = (data - mean) / std

    # If hours not provided, generate from index (legacy fallback)
    if hours is None:
        hours = np.array([i % 24 for i in range(len(data))], dtype=np.float32)

    # Build sequences with time encoding using actual hours
    X, y = [], []
    for i in range(len(norm) - SEQ_LEN):
        seq_hours = hours[i:i + SEQ_LEN]
        seq = _add_time_features(norm[i:i + SEQ_LEN], seq_hours)
        X.append(seq)
        y.append(norm[i + SEQ_LEN])  # predict next 1 step
    X = np.array(X, dtype=np.float32)
    y = np.array(y, dtype=np.float32)

    split = int(len(X) * 0.9)
    X_train = torch.from_numpy(X[:split])
    y_train = torch.from_numpy(y[:split])
    X_val = torch.from_numpy(X[split:])
    y_val = torch.from_numpy(y[split:])

    model = LSTMModel()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-5)
    scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=30, gamma=0.5)
    loss_fn = nn.MSELoss()

    batch_size = 64
    best_val_loss = float('inf')
    best_state = None

    for epoch in range(epochs):
        model.train()
        perm = torch.randperm(len(X_train))
        X_train, y_train = X_train[perm], y_train[perm]
        for i in range(0, len(X_train), batch_size):
            xb, yb = X_train[i:i+batch_size], y_train[i:i+batch_size]
            optimizer.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
        scheduler.step()
        if len(X_val) > 0:
            model.eval()
            with torch.no_grad():
                vl = loss_fn(model(X_val), y_val).item()
            if vl < best_val_loss:
                best_val_loss = vl
                best_state = {k: v.clone() for k, v in model.state_dict().items()}

    if best_state:
        model.load_state_dict(best_state)
    SAVED_DIR.mkdir(parents=True, exist_ok=True)
    torch.save({'state_dict': model.state_dict(), 'mean': mean, 'std': std}, SAVED_DIR / f'lstm_{road_id}.pt')


def predict(road_id: int, recent_data: np.ndarray, recent_hours: np.ndarray | None = None) -> list:
    """Rolling forecast: predict one step at a time, feeding prediction back.
    recent_data shape: (SEQ_LEN, 3) — one row per hour for the last 24 hours.
    recent_hours shape: (SEQ_LEN,) — actual hour-of-day for each row.
    """
    from datetime import datetime
    model_path = SAVED_DIR / f'lstm_{road_id}.pt'

    if not model_path.exists() or len(recent_data) < SEQ_LEN:
        return _fallback_predict(recent_data)

    ckpt = torch.load(model_path, map_location='cpu', weights_only=False)
    mean, std = ckpt['mean'], ckpt['std']
    model = LSTMModel()
    model.load_state_dict(ckpt['state_dict'])
    model.eval()

    window = recent_data[-SEQ_LEN:].copy().astype(np.float32)
    norm_window = (window - mean) / (std + 1e-8)

    # Determine actual hours for the input window
    if recent_hours is not None and len(recent_hours) >= SEQ_LEN:
        window_hours = recent_hours[-SEQ_LEN:].copy()
        last_hour = int(window_hours[-1])
    else:
        # Fallback: assume each row = 1 hour ending at current hour
        current_hour = datetime.now().hour
        window_hours = np.array([(current_hour - SEQ_LEN + 1 + i) % 24
                                  for i in range(SEQ_LEN)], dtype=np.float32)
        last_hour = current_hour

    results = []
    with torch.no_grad():
        for step in range(PRED_LEN):
            # Add time features using actual hours for the window
            seq_with_time = _add_time_features(norm_window, window_hours)
            x = torch.from_numpy(seq_with_time).unsqueeze(0)
            pred_norm = model(x).numpy()[0]  # shape (3,)
            pred_real = pred_norm * std + mean

            results.append({
                'volume': round(float(np.clip(pred_real[0], 0, 9999)), 1),
                'speed': round(float(np.clip(pred_real[1], 5, 200)), 1),
                'congestion_index': round(float(np.clip(pred_real[2], 0, 1)), 3),
            })

            # Slide window: drop oldest, append new prediction
            norm_window = np.vstack([norm_window[1:], pred_norm.reshape(1, FEATURES)])
            # Slide hours: drop oldest, append next hour
            next_hour = (last_hour + step + 1) % 24
            window_hours = np.append(window_hours[1:], next_hour).astype(np.float32)

    return results


def _fallback_predict(recent_data: np.ndarray) -> list:
    """Realistic fallback: use time-of-day pattern with noise."""
    import random
    from datetime import datetime, timedelta

    last = recent_data[-1] if len(recent_data) > 0 else np.array([500.0, 40.0, 0.5])
    now = datetime.now()
    results = []
    for i in range(PRED_LEN):
        future_hour = (now + timedelta(hours=i + 1)).hour
        # Time-of-day factor
        if 7 <= future_hour <= 9 or 17 <= future_hour <= 19:
            vol_factor = random.uniform(1.5, 2.0)
            speed_factor = random.uniform(0.4, 0.6)
            ci_factor = random.uniform(0.65, 0.9)
        elif 0 <= future_hour <= 5:
            vol_factor = random.uniform(0.1, 0.25)
            speed_factor = random.uniform(1.1, 1.3)
            ci_factor = random.uniform(0.05, 0.2)
        elif 10 <= future_hour <= 16:
            vol_factor = random.uniform(0.8, 1.2)
            speed_factor = random.uniform(0.7, 0.9)
            ci_factor = random.uniform(0.3, 0.55)
        else:
            vol_factor = random.uniform(0.5, 0.8)
            speed_factor = random.uniform(0.9, 1.1)
            ci_factor = random.uniform(0.2, 0.4)

        base_vol = float(last[0])
        results.append({
            'volume': round(float(np.clip(base_vol * vol_factor + random.gauss(0, base_vol * 0.08), 30, 5000)), 1),
            'speed': round(float(np.clip(float(last[1]) * speed_factor + random.gauss(0, 3), 5, 120)), 1),
            'congestion_index': round(float(np.clip(ci_factor + random.gauss(0, 0.05), 0, 1)), 3),
        })
    return results
