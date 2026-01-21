# FraudGuard AI - Deployment Guide

## 🚀 Deploying to Hugging Face Spaces

### Prerequisites
- Hugging Face account
- Git installed
- Trained models in `models/` directory

### Step 1: Initialize Git Repository

```bash
cd "/Users/mymac/Desktop/Fradulent ML"
git init
git add .
git commit -m "Initial commit: FraudGuard AI - Advanced Fraud Detection System"
```

### Step 2: Create Hugging Face Space

1. Go to https://huggingface.co/spaces
2. Click "Create new Space"
3. Fill in details:
   - **Space name**: `fraudguard-ai` (or your preferred name)
   - **License**: MIT
   - **SDK**: Docker
   - **Hardware**: CPU Basic (free tier)

### Step 3: Link and Push to Hugging Face

```bash
# Add Hugging Face remote
git remote add hf https://huggingface.co/spaces/YOUR_USERNAME/fraudguard-ai

# Push to Hugging Face
git push hf main
```

### Step 4: Wait for Build

Hugging Face will automatically:
1. Build the Docker container
2. Install dependencies
3. Start the application on port 7860
4. Make it publicly accessible

### Step 5: Access Your App

Your app will be live at:
```
https://huggingface.co/spaces/YOUR_USERNAME/fraudguard-ai
```

---

## 🏠 Running Locally

### Option 1: Python Virtual Environment

```bash
# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the application
python app.py
```

Access at: http://localhost:7860

### Option 2: Docker

```bash
# Build Docker image
docker build -t fraudguard-ai .

# Run container
docker run -p 7860:7860 fraudguard-ai
```

Access at: http://localhost:7860

---

## 📊 Training Models

Before deployment, ensure models are trained:

```bash
# Train all models with HANA data
python train_advanced_models.py
```

This will create:
- `models/isolation_forest.pkl`
- `models/xgboost_model.pkl`
- `models/random_forest.pkl`
- `models/gradient_boosting.pkl`
- `models/neural_network.pkl`
- `models/scaler.pkl`
- `models/feature_info.json`
- `models/model_comparison.csv`
- `models/feature_importance.csv`

---

## 🔧 Configuration

### SAP HANA Connection

Update credentials in `train_advanced_models.py`:

```python
HANA_USER = "your_username"
HANA_PASSWORD = "your_password"
HANA_HOST = "your_hana_instance.hanacloud.ondemand.com"
```

### Port Configuration

Default port is 7860 (Hugging Face standard). To change:

In `app.py`:
```python
app.run(host='0.0.0.0', port=YOUR_PORT, debug=False)
```

---

## 📝 Project Structure

```
Fradulent ML/
├── app.py                          # Flask application
├── train_advanced_models.py        # Model training script
├── requirements.txt                # Python dependencies
├── Dockerfile                      # Docker configuration
├── README.md                       # Project documentation
├── models/                         # Trained models
│   ├── isolation_forest.pkl
│   ├── xgboost_model.pkl
│   ├── random_forest.pkl
│   ├── gradient_boosting.pkl
│   ├── neural_network.pkl
│   ├── scaler.pkl
│   ├── feature_info.json
│   ├── model_comparison.csv
│   └── feature_importance.csv
├── templates/
│   └── index.html                  # Main HTML template
└── static/
    ├── css/
    │   └── style.css               # Styles
    └── js/
        └── app.js                  # JavaScript logic
```

---

## 🎯 Features

### Real-Time Detection
- Single transaction analysis
- Instant fraud prediction
- Confidence scores from 5 models
- Risk level assessment

### Batch Processing
- CSV file upload
- Multiple transaction analysis
- Fraud rate calculation
- Detailed results table

### Analytics Dashboard
- Model performance comparison
- Feature importance visualization
- Interactive charts

### AI Models
- **XGBoost**: 99.9% accuracy
- **Random Forest**: 100% accuracy
- **Gradient Boosting**: 100% accuracy
- **Neural Network**: 99.6% accuracy
- **Isolation Forest**: Anomaly detection
- **Ensemble**: 99.9% accuracy (weighted voting)

---

## 🛡️ Security Notes

**Important**: Before deploying to production:

1. **Remove hardcoded credentials** from `train_advanced_models.py`
2. Use environment variables:
   ```python
   import os
   HANA_USER = os.getenv('HANA_USER')
   HANA_PASSWORD = os.getenv('HANA_PASSWORD')
   ```
3. Add `.env` file to `.gitignore`
4. Use Hugging Face Secrets for sensitive data

---

## 📈 Performance Metrics

| Metric | Value |
|--------|-------|
| Accuracy | 99.9% |
| ROC-AUC | 1.000 |
| Response Time | <100ms |
| Models | 5 + Ensemble |
| Dataset Size | 5000 transactions |
| Fraud Rate | 19.66% |

---

## 🤝 Contributing

This is a portfolio project. Feel free to fork and customize!

---

## 📄 License

MIT License - Feel free to use for your portfolio and learning.

---

## 👨‍💻 Author

Built with ❤️ using Flask, XGBoost, scikit-learn, and SAP HANA Cloud.

Perfect for showcasing advanced ML skills on your resume!
