# Starting the Server

## Quick Start

1. **Activate virtual environment:**
   ```bash
   source venv/bin/activate
   ```

2. **Install dependencies (if not already installed):**
   ```bash
   pip install -r requirements.txt
   ```

3. **Start the Flask server:**
   ```bash
   python app.py
   ```

4. **Access the application:**
   - Login page: http://localhost:8080/login
   - Main app: http://localhost:8080/

## Available Routes

### Public Routes
- `GET /login` - Login page
- `POST /api/register-user` - Register new user (requires Firebase token)

### Protected Routes (require authentication)
- `GET /` - Main application page
- `POST /api/predict` - Make predictions
- `POST /api/batch-predict` - Batch predictions
- `GET /api/model-features` - Get model features
- `GET /api/list-custom-tables` - List user's tables
- `POST /api/train-from-table` - Train models from table
- And more...

## Troubleshooting

### "Not Found" Error
- Make sure the Flask server is running
- Check you're using the correct port (8080)
- Verify the route exists in `app.py`

### Import Errors
- Make sure all dependencies are installed: `pip install -r requirements.txt`
- Activate the virtual environment: `source venv/bin/activate`

### Firebase Authentication Issues
- See `FIREBASE_SETUP.md` for Firebase configuration
- Make sure Firebase service account JSON is in place (optional for development)

### Port Already in Use
- Change the port in `app.py` line 1353: `app.run(host='127.0.0.1', port=8080, debug=True)`
- Or kill the process using port 8080: `lsof -ti:8080 | xargs kill -9`
