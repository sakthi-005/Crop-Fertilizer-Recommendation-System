import os
import sqlite3
import pickle
from pathlib import Path
from typing import Tuple, Optional

from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / 'agro.db'
MODELS_DIR = BASE_DIR / 'models'
DATA_DIR = BASE_DIR / 'data'

CROP_MODEL_PATH = MODELS_DIR / 'crop_model.pkl'
FERT_MODEL_PATH = MODELS_DIR / 'fertilizer_model.pkl'

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key')


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()


@app.before_first_request
def setup():
    init_db()
    MODELS_DIR.mkdir(exist_ok=True)
    # Attempt to ensure models exist
    ensure_models()


# ------------------- ML: TRAIN / LOAD -------------------

def train_or_load_crop_model() -> Pipeline:
    if CROP_MODEL_PATH.exists():
        with open(CROP_MODEL_PATH, 'rb') as f:
            return pickle.load(f)

    csv_path = DATA_DIR / 'Crop_recommendation.csv'
    df = pd.read_csv(csv_path)
    feature_cols = ['N', 'P', 'K', 'temperature', 'humidity', 'ph', 'rainfall']
    X = df[feature_cols]
    y = df['label']

    pipeline = Pipeline(
        steps=[
            ('scaler', StandardScaler()),
            ('clf', RandomForestClassifier(n_estimators=250, random_state=42)),
        ]
    )

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    pipeline.fit(X_train, y_train)

    with open(CROP_MODEL_PATH, 'wb') as f:
        pickle.dump(pipeline, f)

    return pipeline


def train_or_load_fertilizer_model() -> Pipeline:
    if FERT_MODEL_PATH.exists():
        with open(FERT_MODEL_PATH, 'rb') as f:
            return pickle.load(f)

    csv_path = DATA_DIR / 'Fertilizer Prediction.csv'
    df = pd.read_csv(csv_path)
    # Normalize column names (strip spaces, fix typos)
    df = df.rename(columns={
        'Temparature': 'Temperature',
        'Humidity ': 'Humidity',
        'Moisture': 'Moisture',
        'Soil Type': 'SoilType',
        'Crop Type': 'CropType',
        'Nitrogen': 'Nitrogen',
        'Potassium': 'Potassium',
        'Phosphorous': 'Phosphorous',
        'Fertilizer Name': 'FertilizerName',
    })

    feature_cols_num = ['Temperature', 'Humidity', 'Moisture', 'Nitrogen', 'Potassium', 'Phosphorous']
    feature_cols_cat = ['SoilType', 'CropType']
    X = df[feature_cols_num + feature_cols_cat]
    y = df['FertilizerName']

    preprocessor = ColumnTransformer(
        transformers=[
            ('num', StandardScaler(), feature_cols_num),
            ('cat', OneHotEncoder(handle_unknown='ignore'), feature_cols_cat),
        ]
    )

    pipeline = Pipeline(
        steps=[
            ('pre', preprocessor),
            ('clf', RandomForestClassifier(n_estimators=200, random_state=42)),
        ]
    )

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    pipeline.fit(X_train, y_train)

    with open(FERT_MODEL_PATH, 'wb') as f:
        pickle.dump(pipeline, f)

    return pipeline


_crop_model: Optional[Pipeline] = None
_fert_model: Optional[Pipeline] = None


def ensure_models():
    global _crop_model, _fert_model
    try:
        _crop_model = train_or_load_crop_model()
    except Exception as e:
        _crop_model = None
        app.logger.exception("Failed to prepare crop model: %s", e)
    try:
        _fert_model = train_or_load_fertilizer_model()
    except Exception as e:
        _fert_model = None
        app.logger.exception("Failed to prepare fertilizer model: %s", e)


# ------------------- AUTH -------------------

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        if not username or not password:
            flash('Username and password are required', 'danger')
            return redirect(url_for('register'))
        pw_hash = generate_password_hash(password)
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)', (username, pw_hash))
            conn.commit()
            conn.close()
        except sqlite3.IntegrityError:
            flash('Username already exists', 'warning')
            return redirect(url_for('register'))
        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('login.html', mode='register')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute('SELECT id, username, password_hash FROM users WHERE username = ?', (username,))
        row = cur.fetchone()
        conn.close()
        if row and check_password_hash(row['password_hash'], password):
            session['user_id'] = row['id']
            session['username'] = row['username']
            flash('Logged in successfully', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid credentials', 'danger')
            return redirect(url_for('login'))
    return render_template('login.html', mode='login')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out', 'info')
    return redirect(url_for('login'))


def login_required(view_func):
    from functools import wraps

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to continue', 'warning')
            return redirect(url_for('login'))
        return view_func(*args, **kwargs)

    return wrapped


# ------------------- ROUTES -------------------

@app.route('/')
@login_required
def index():
    return render_template('index.html')


@app.route('/crop')
@login_required
def crop():
    return render_template('crop.html')


@app.route('/fertilizer')
@login_required
def fertilizer():
    return render_template('fertilizer.html')


@app.route('/predict_crop', methods=['POST'])
@login_required
def predict_crop():
    if _crop_model is None:
        flash('Crop model is unavailable', 'danger')
        return redirect(url_for('crop'))
    try:
        values = [
            float(request.form['N']),
            float(request.form['P']),
            float(request.form['K']),
            float(request.form['temperature']),
            float(request.form['humidity']),
            float(request.form['ph']),
            float(request.form['rainfall']),
        ]
        feature_cols = ['N', 'P', 'K', 'temperature', 'humidity', 'ph', 'rainfall']
        X = pd.DataFrame([values], columns=feature_cols)
        pred = _crop_model.predict(X)[0]
        return render_template('result.html', kind='crop', prediction=str(pred))
    except Exception as e:
        app.logger.exception('Crop prediction failed: %s', e)
        flash('Failed to predict crop', 'danger')
        return redirect(url_for('crop'))


@app.route('/predict_fertilizer', methods=['POST'])
@login_required
def predict_fertilizer():
    if _fert_model is None:
        flash('Fertilizer model is unavailable', 'danger')
        return redirect(url_for('fertilizer'))
    try:
        soil = request.form['soil_type']
        crop_name = request.form['crop_name']
        values_num = [
            float(request.form['temperature']),
            float(request.form['humidity']),
            float(request.form['moisture']),
            float(request.form['nitrogen']),
            float(request.form['potassium']),
            float(request.form['phosphorous']),
        ]
        feature_cols_num = ['Temperature', 'Humidity', 'Moisture', 'Nitrogen', 'Potassium', 'Phosphorous']
        feature_cols_cat = ['SoilType', 'CropType']
        X = pd.DataFrame([
            dict(zip(feature_cols_num, values_num)) | {'SoilType': soil, 'CropType': crop_name}
        ])
        pred = _fert_model.predict(X)[0]
        return render_template('result.html', kind='fertilizer', prediction=str(pred))
    except Exception as e:
        app.logger.exception('Fertilizer prediction failed: %s', e)
        flash('Failed to predict fertilizer', 'danger')
        return redirect(url_for('fertilizer'))


# --------------- UTIL ---------------

@app.context_processor
def inject_globals():
    return {
        'username': session.get('username')
    }


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=True)
