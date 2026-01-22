# SAP HANA Cloud AI Platform

A modern, multi-tenant AI/ML platform built on SAP HANA Cloud with Firebase authentication. Train custom models, make predictions, and manage datasets with explainable AI features.

## Features

- 🔐 **Firebase Authentication** - Secure user authentication with email verification
- 🗄️ **Multi-tenant Architecture** - Each user gets their own HANA schema for data isolation
- 🤖 **Multiple AI Models** - XGBoost, Random Forest, Gradient Boosting, Neural Networks, Isolation Forest
- 📊 **Explainable AI** - SHAP-based feature importance visualization
- 📈 **Real-time Predictions** - Make predictions with ensemble models
- 📁 **Dataset Management** - Upload CSV files, create tables, train models
- 🗑️ **Table Management** - Create, view, and delete tables
- 🎨 **Modern UI** - Clean black/white theme with smooth animations

## Tech Stack

- **Backend**: Flask, Python
- **Database**: SAP HANA Cloud
- **Authentication**: Firebase Admin SDK
- **ML Libraries**: scikit-learn, XGBoost, SHAP, LIME
- **Frontend**: HTML, CSS, JavaScript, Chart.js

## Setup

### Prerequisites

- Python 3.8+
- SAP HANA Cloud instance
- Firebase project with service account

### Installation

1. Clone the repository:
```bash
git clone https://github.com/Sushiiel/SAPAI.git
cd SAPAI
```

2. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure Firebase:
   - Place your Firebase service account JSON file in the project root
   - Update the path in `auth_manager.py` if needed

5. Configure HANA Database:
   - Update `HANA_CONFIG` in `app.py` with your credentials
   - Or use environment variables

6. Run the application:
```bash
python app.py
```

The application will be available at `http://localhost:8080`

## Deployment

### Hugging Face Spaces

This project is ready for Hugging Face Spaces deployment. The `app_hf.py` file is configured for Hugging Face Spaces.

### Environment Variables

For production, set these environment variables:
- `HANA_USER` - HANA database user
- `HANA_PASSWORD` - HANA database password
- `HANA_HOST` - HANA database host
- `FIREBASE_SERVICE_ACCOUNT` - Firebase service account JSON (or use file)
- `SECRET_KEY` - Flask secret key

## Usage

1. **Sign Up**: Create an account with email verification
2. **Upload Dataset**: Upload CSV files to create tables
3. **Train Models**: Select a table and target column to train models
4. **Make Predictions**: Use the trained models for real-time predictions
5. **View Analytics**: Check model performance and feature importance

## Project Structure

```
.
├── app.py                 # Main Flask application
├── app_hf.py             # Hugging Face Spaces entry point
├── auth_manager.py       # Firebase authentication
├── user_schema_manager.py # User schema management
├── dynamic_schema_manager.py # Dynamic table creation
├── dataset_manager.py    # Dataset validation and management
├── templates/            # HTML templates
│   ├── index.html       # Main application page
│   └── login.html      # Login/signup page
├── static/              # Static files
│   ├── css/            # Stylesheets
│   ├── js/             # JavaScript files
│   └── logo.png        # Logo/favicon
└── requirements.txt     # Python dependencies
```

## License

MIT License

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
