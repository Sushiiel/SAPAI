// API Base URL
const API_URL = window.location.origin;

// Firebase Auth (loaded from login page)
let firebaseAuth = null;
let currentUser = null;

// Initialize Firebase Auth if available
if (window.firebaseAuth) {
    firebaseAuth = window.firebaseAuth;
    import("https://www.gstatic.com/firebasejs/10.7.1/firebase-auth.js").then(({ onAuthStateChanged, signOut }) => {
        onAuthStateChanged(firebaseAuth, (user) => {
            if (user && user.emailVerified) {
                currentUser = user;
                updateUserUI(user);
            } else {
                // Redirect to login if not authenticated
                if (window.location.pathname !== '/login') {
                    window.location.href = '/login';
                }
            }
        });
        window.firebaseSignOut = signOut;
    });
}

// Get auth headers for API requests
async function getAuthHeaders(includeContentType = true) {
    const token = localStorage.getItem('firebase_token');
    if (!token) {
        // Try to get fresh token
        if (currentUser) {
            const newToken = await currentUser.getIdToken();
            localStorage.setItem('firebase_token', newToken);
            const headers = {
                'Authorization': `Bearer ${newToken}`
            };
            if (includeContentType) {
                headers['Content-Type'] = 'application/json';
            }
            return headers;
        }
        throw new Error('Not authenticated');
    }
    const headers = {
        'Authorization': `Bearer ${token}`
    };
    if (includeContentType) {
        headers['Content-Type'] = 'application/json';
    }
    return headers;
}

// Authenticated fetch wrapper
async function authFetch(url, options = {}) {
    try {
        const headers = await getAuthHeaders(!options.body || typeof options.body === 'string');
        const response = await fetch(url, {
            ...options,
            headers: {
                ...headers,
                ...(options.headers || {})
            }
        });
        
        // If unauthorized, redirect to login
        if (response.status === 401) {
            localStorage.removeItem('firebase_token');
            window.location.href = '/login';
            throw new Error('Unauthorized');
        }
        
        return response;
    } catch (error) {
        if (error.message === 'Not authenticated' || error.message === 'Unauthorized') {
            window.location.href = '/login';
        }
        throw error;
    }
}

// Update user UI in header
function updateUserUI(user) {
    const header = document.querySelector('.header .container');
    if (header) {
        // Remove existing user info if present
        const existingUserInfo = document.getElementById('userInfo');
        if (existingUserInfo) {
            existingUserInfo.remove();
        }
        
        const userInfo = document.createElement('div');
        userInfo.id = 'userInfo';
        userInfo.style.cssText = 'display: flex; align-items: center; gap: 1rem; margin-left: auto;';
        userInfo.innerHTML = `
            <span style="color: var(--gray-light); font-size: 0.9rem;">
                <i class="fas fa-user"></i> ${user.email}
            </span>
            <button onclick="handleLogout()" class="btn btn-secondary" style="padding: 0.5rem 1rem; font-size: 0.9rem;">
                <i class="fas fa-sign-out-alt"></i> Logout
            </button>
        `;
        header.appendChild(userInfo);
    }
}

// Logout handler
async function handleLogout() {
    if (confirm('Are you sure you want to logout?')) {
        localStorage.removeItem('firebase_token');
        localStorage.removeItem('user_email');
        localStorage.removeItem('user_uid');
        if (window.firebaseSignOut && firebaseAuth) {
            await window.firebaseSignOut(firebaseAuth);
        }
        window.location.href = '/login';
    }
}

// Check authentication on page load
async function checkAuth() {
    const token = localStorage.getItem('firebase_token');
    if (!token) {
        if (window.location.pathname !== '/login') {
            window.location.href = '/login';
            return false;
        }
        return false;
    }
    
    // Verify token with backend
    try {
        const response = await fetch(`${API_URL}/api/verify-token`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ token })
        });
        const result = await response.json();
        if (!result.success) {
            localStorage.removeItem('firebase_token');
            if (window.location.pathname !== '/login') {
                window.location.href = '/login';
            }
            return false;
        }
        return true;
    } catch (error) {
        console.error('Auth check failed:', error);
        if (window.location.pathname !== '/login') {
            window.location.href = '/login';
        }
        return false;
    }
}

// Initialize
document.addEventListener('DOMContentLoaded', async () => {
    // Check authentication first
    if (window.location.pathname !== '/login') {
        const isAuthenticated = await checkAuth();
        if (!isAuthenticated) {
            return; // Will redirect to login
        }
    }
    
    initializeNavigation();
    loadPredictionForm();
    initializeBatchUpload();
    loadAnalytics();
    // Load custom tables once on page load
    loadCustomTables();
});

// Navigation
function initializeNavigation() {
    const navLinks = document.querySelectorAll('.nav-link');
    navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            navLinks.forEach(l => l.classList.remove('active'));
            link.classList.add('active');

            const targetId = link.getAttribute('href').substring(1);
            const targetSection = document.getElementById(targetId);
            if (targetSection) {
                targetSection.scrollIntoView({ behavior: 'smooth' });
            }
        });
    });
}

// Feature icons mapping
const featureIcons = {
    'transaction_amount': 'fa-dollar-sign',
    'amount_paid': 'fa-money-bill-wave',
    'amount_difference': 'fa-calculator',
    'underpayment_flag': 'fa-exclamation-triangle',
    'vehicle_speed': 'fa-tachometer-alt',
    'speed_anomaly_flag': 'fa-exclamation-circle',
    'anomaly_score': 'fa-chart-line'
};

// Feature labels mapping
const featureLabels = {
    'transaction_amount': 'Transaction Amount',
    'amount_paid': 'Amount Paid',
    'amount_difference': 'Amount Difference',
    'underpayment_flag': 'Underpayment Flag',
    'vehicle_speed': 'Vehicle Speed (km/h)',
    'speed_anomaly_flag': 'Speed Anomaly Flag',
    'anomaly_score': 'Anomaly Score'
};

// Load prediction form dynamically based on model features
async function loadPredictionForm() {
    try {
        const headers = await getAuthHeaders();
        const response = await fetch(`${API_URL}/api/model-features`, { headers });
        const result = await response.json();

        if (result.success) {
            generatePredictionForm(result.features, result.target_column, result.table_name);
        } else {
            // Fallback to default form
            generatePredictionForm(['transaction_amount', 'amount_paid', 'vehicle_speed'], 'fraud_label', 'V_TOLL_FRAUD_FEATURES');
        }
    } catch (error) {
        console.error('Error loading form features:', error);
        // Fallback to default form
        generatePredictionForm(['transaction_amount', 'amount_paid', 'vehicle_speed'], 'fraud_label', 'V_TOLL_FRAUD_FEATURES');
    }
}

function generatePredictionForm(features, targetColumn, tableName) {
    const formFieldsContainer = document.getElementById('dynamicFormFields');
    const modelInfo = document.getElementById('modelInfo');
    const modelTableName = document.getElementById('modelTableName');
    const modelTargetColumn = document.getElementById('modelTargetColumn');
    
    // Update model info
    if (tableName && targetColumn) {
        modelTableName.textContent = tableName;
        modelTargetColumn.textContent = targetColumn;
        modelInfo.style.display = 'block';
    }
    
    // Generate form fields
    let formHTML = '';
    
    // Filter out calculated fields that shouldn't be input
    const inputFields = features.filter(f => 
        !f.includes('_flag') && 
        f !== 'anomaly_score' &&
        !f.includes('difference') &&
        !f.includes('timestamp') &&
        !f.includes('source') &&
        !f.includes('id')
    );
    
    // Add input fields
    inputFields.forEach(feature => {
        const icon = featureIcons[feature] || 'fa-circle';
        const label = featureLabels[feature] || feature.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
        const step = feature.includes('amount') || feature.includes('speed') ? '0.01' : '1';
        
        formHTML += `
            <div class="form-group">
                <label for="${feature}">
                    <i class="fas ${icon}"></i>
                    ${label}
                </label>
                <input type="number" id="${feature}" name="${feature}" step="${step}" required>
            </div>
        `;
    });
    
    // Check if we need auto-calculated fields
    const hasAmountFields = features.some(f => f.includes('amount'));
    const hasSpeedFields = features.some(f => f.includes('speed'));
    
    if (hasAmountFields || hasSpeedFields) {
        const autoCalcSection = document.getElementById('autoCalculatedSection');
        autoCalcSection.style.display = 'block';
        
        // Add event listeners for auto-calculation
        setTimeout(() => {
            inputFields.forEach(feature => {
                const input = document.getElementById(feature);
                if (input) {
                    input.addEventListener('input', updateAutoCalculated);
                }
            });
        }, 100);
    }
    
    formFieldsContainer.innerHTML = formHTML;
    
    // Initialize form submission
    const form = document.getElementById('predictionForm');
    if (form) {
        form.removeEventListener('submit', handlePrediction);
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            await handlePrediction();
        });
    }
}

function updateAutoCalculated() {
    const autoCalcText = document.getElementById('autoCalculatedText');
    if (!autoCalcText) return;
    
    const features = [];
    const inputs = document.querySelectorAll('#dynamicFormFields input');
    inputs.forEach(input => {
        if (input.value) {
            features.push(`${input.name}: ${input.value}`);
        }
    });
    
    if (features.length > 0) {
        autoCalcText.textContent = `Entered: ${features.join(' | ')}`;
    }
}

async function handlePrediction() {
    // Get all form inputs dynamically
    const formInputs = document.querySelectorAll('#dynamicFormFields input');
    const data = {};
    
    formInputs.forEach(input => {
        const value = parseFloat(input.value);
        if (!isNaN(value)) {
            data[input.name] = value;
        }
    });
    
    // Calculate derived fields if they exist in the model
    // Check if we have amount fields
    if (data.transaction_amount !== undefined && data.amount_paid !== undefined) {
        data.amount_difference = data.transaction_amount - data.amount_paid;
        data.underpayment_flag = data.amount_difference > 5 ? 1 : 0;
    }
    
    // Check if we have speed field
    if (data.vehicle_speed !== undefined) {
        data.speed_anomaly_flag = (data.vehicle_speed > 120 || data.vehicle_speed < 40) ? 1 : 0;
    }

    // Show loading
    const submitBtn = document.querySelector('.btn-primary');
    const originalText = submitBtn.innerHTML;
    submitBtn.innerHTML = '<div class="loading"></div> Analyzing...';
    submitBtn.disabled = true;

    try {
        const response = await fetch(`${API_URL}/api/predict`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(data)
        });

        const result = await response.json();

        if (result.success) {
            displayResults(result);
        } else {
            alert('Error: ' + result.error);
        }
    } catch (error) {
        console.error('Error:', error);
        alert('Failed to get prediction. Please try again.');
    } finally {
        submitBtn.innerHTML = originalText;
        submitBtn.disabled = false;
    }
}

function displayResults(result) {
    const resultsPanel = document.getElementById('resultsPanel');
    resultsPanel.style.display = 'block';
    resultsPanel.scrollIntoView({ behavior: 'smooth' });

    // Risk Alert
    const riskAlert = document.getElementById('riskAlert');
    const riskLevel = result.risk_level.toLowerCase();
    const isFraud = result.predictions.ensemble.prediction === 1;

    riskAlert.className = `risk-alert ${riskLevel}`;
    riskAlert.innerHTML = `
        <i class="fas fa-${isFraud ? 'exclamation-triangle' : 'check-circle'}"></i>
        <span>${isFraud ? '⚠️ FRAUD DETECTED' : '✅ TRANSACTION NORMAL'} - Risk Level: ${result.risk_level}</span>
    `;

    // Ensemble Result
    const ensemblePrediction = document.getElementById('ensemblePrediction');
    const ensembleProbability = document.getElementById('ensembleProbability');

    ensemblePrediction.className = `ensemble-value ${isFraud ? 'fraud' : 'normal'}`;
    ensemblePrediction.textContent = isFraud ? '🚨 FRAUD' : '✅ NORMAL';
    ensembleProbability.textContent = `Confidence: ${(result.predictions.ensemble.probability * 100).toFixed(2)}%`;

    // Individual Model Predictions
    const modelPredictions = document.getElementById('modelPredictions');
    const models = ['xgboost', 'random_forest', 'gradient_boosting', 'neural_network'];
    const modelNames = {
        'xgboost': 'XGBoost',
        'random_forest': 'Random Forest',
        'gradient_boosting': 'Gradient Boosting',
        'neural_network': 'Neural Network'
    };

    modelPredictions.innerHTML = models.map(model => {
        const pred = result.predictions[model];
        const isFraud = pred.prediction === 1;
        return `
            <div class="prediction-item">
                <div class="prediction-model">${modelNames[model]}</div>
                <div class="prediction-result ${isFraud ? 'fraud' : 'normal'}">
                    ${isFraud ? 'FRAUD' : 'NORMAL'}
                </div>
                <div class="prediction-confidence">
                    ${(pred.probability * 100).toFixed(1)}% confidence
                </div>
            </div>
        `;
    }).join('');

    // Anomaly Score
    const anomalyScore = document.getElementById('anomalyScore');
    const anomalyValue = result.anomaly_score;
    const isAnomaly = anomalyValue < 0;

    anomalyScore.innerHTML = `
        <div class="anomaly-value" style="color: ${isAnomaly ? '#ef4444' : '#10b981'}">
            ${anomalyValue.toFixed(4)}
        </div>
        <div class="anomaly-label">
            ${isAnomaly ? '⚠️ Anomaly Detected' : '✅ Normal Pattern'}
        </div>
    `;
}

// Batch Upload
function initializeBatchUpload() {
    const uploadArea = document.getElementById('uploadArea');
    const fileInput = document.getElementById('csvFile');

    uploadArea.addEventListener('click', () => fileInput.click());

    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.style.borderColor = 'var(--primary)';
    });

    uploadArea.addEventListener('dragleave', () => {
        uploadArea.style.borderColor = 'rgba(99, 102, 241, 0.5)';
    });

    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.style.borderColor = 'rgba(99, 102, 241, 0.5)';
        const file = e.dataTransfer.files[0];
        if (file && file.name.endsWith('.csv')) {
            handleBatchUpload(file);
        }
    });

    fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            handleBatchUpload(file);
        }
    });
}

async function handleBatchUpload(file) {
    const reader = new FileReader();
    reader.onload = async (e) => {
        const csv = e.target.result;
        const transactions = parseCSV(csv);

        if (transactions.length === 0) {
            alert('No valid transactions found in CSV');
            return;
        }

        try {
            const response = await authFetch(`${API_URL}/api/batch-predict`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ transactions })
            });

            const result = await response.json();

            if (result.success) {
                displayBatchResults(result);
            } else {
                alert('Error: ' + result.error);
            }
        } catch (error) {
            console.error('Error:', error);
            alert('Failed to process batch. Please try again.');
        }
    };
    reader.readAsText(file);
}

function parseCSV(csv) {
    const lines = csv.split('\n').filter(line => line.trim());
    const headers = lines[0].split(',').map(h => h.trim().toLowerCase());

    return lines.slice(1).map((line, index) => {
        const values = line.split(',');
        const transaction = {
            id: index + 1,
            transaction_amount: parseFloat(values[0]) || 0,
            amount_paid: parseFloat(values[1]) || 0,
            vehicle_speed: parseFloat(values[2]) || 0
        };

        transaction.amount_difference = transaction.transaction_amount - transaction.amount_paid;
        transaction.underpayment_flag = transaction.amount_difference > 5 ? 1 : 0;
        transaction.speed_anomaly_flag = (transaction.vehicle_speed > 120 || transaction.vehicle_speed < 40) ? 1 : 0;

        return transaction;
    });
}

function displayBatchResults(result) {
    const batchResults = document.getElementById('batchResults');
    const batchSummary = document.getElementById('batchSummary');
    const batchTable = document.getElementById('batchTable');

    batchResults.style.display = 'block';

    // Summary
    const fraudCount = result.fraud_detected;
    const normalCount = result.total_processed - fraudCount;
    const fraudRate = (fraudCount / result.total_processed * 100).toFixed(1);

    batchSummary.innerHTML = `
        <div class="batch-stat">
            <div class="batch-stat-value">${result.total_processed}</div>
            <div class="batch-stat-label">Total Processed</div>
        </div>
        <div class="batch-stat">
            <div class="batch-stat-value" style="color: var(--danger)">${fraudCount}</div>
            <div class="batch-stat-label">Fraud Detected</div>
        </div>
        <div class="batch-stat">
            <div class="batch-stat-value" style="color: var(--success)">${normalCount}</div>
            <div class="batch-stat-label">Normal Transactions</div>
        </div>
        <div class="batch-stat">
            <div class="batch-stat-value" style="color: var(--warning)">${fraudRate}%</div>
            <div class="batch-stat-label">Fraud Rate</div>
        </div>
    `;

    // Table
    batchTable.innerHTML = `
        <table style="width: 100%; margin-top: 2rem; border-collapse: collapse;">
            <thead>
                <tr style="background: var(--dark); text-align: left;">
                    <th style="padding: 1rem;">ID</th>
                    <th style="padding: 1rem;">Prediction</th>
                    <th style="padding: 1rem;">Probability</th>
                    <th style="padding: 1rem;">Status</th>
                </tr>
            </thead>
            <tbody>
                ${result.results.map(r => `
                    <tr style="border-bottom: 1px solid rgba(255,255,255,0.1);">
                        <td style="padding: 1rem;">#${r.transaction_id}</td>
                        <td style="padding: 1rem; color: ${r.is_fraud ? 'var(--danger)' : 'var(--success)'}; font-weight: 600;">
                            ${r.is_fraud ? '🚨 FRAUD' : '✅ NORMAL'}
                        </td>
                        <td style="padding: 1rem;">${(r.probability * 100).toFixed(2)}%</td>
                        <td style="padding: 1rem;">
                            <span style="background: ${r.is_fraud ? 'rgba(239, 68, 68, 0.2)' : 'rgba(16, 185, 129, 0.2)'}; 
                                         color: ${r.is_fraud ? 'var(--danger)' : 'var(--success)'}; 
                                         padding: 0.5rem 1rem; border-radius: 1rem; font-size: 0.85rem;">
                                ${r.is_fraud ? 'FLAGGED' : 'CLEARED'}
                            </span>
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;

    batchResults.scrollIntoView({ behavior: 'smooth' });
}

// Analytics
async function loadAnalytics() {
    try {
        const response = await fetch(`${API_URL}/api/model-stats`);
        const result = await response.json();

        if (result.success) {
            createModelComparisonChart(result.model_comparison);
            createFeatureImportanceChart(result.feature_importance);
        }
    } catch (error) {
        console.error('Error loading analytics:', error);
    }
}

function createModelComparisonChart(data) {
    const ctx = document.getElementById('modelComparisonChart');
    if (!ctx) return;

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: data.map(d => d.Model),
            datasets: [
                {
                    label: 'Accuracy',
                    data: data.map(d => d.Accuracy * 100),
                    backgroundColor: 'rgba(99, 102, 241, 0.8)',
                    borderColor: 'rgba(99, 102, 241, 1)',
                    borderWidth: 2
                },
                {
                    label: 'ROC-AUC',
                    data: data.map(d => d['ROC-AUC'] * 100),
                    backgroundColor: 'rgba(139, 92, 246, 0.8)',
                    borderColor: 'rgba(139, 92, 246, 1)',
                    borderWidth: 2
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    labels: { color: '#cbd5e1' }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    max: 100,
                    ticks: { color: '#cbd5e1' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' }
                },
                x: {
                    ticks: { color: '#cbd5e1' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' }
                }
            }
        }
    });
}

function createFeatureImportanceChart(data, isExplainableAI = false) {
    const ctx = document.getElementById('featureImportanceChart');
    if (!ctx) return;

    // Sort by importance
    const sortedData = [...data].sort((a, b) => b.Importance - a.Importance);

    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: sortedData.map(d => d.Feature),
            datasets: [{
                label: isExplainableAI ? 'SHAP Feature Importance (Explainable AI)' : 'Feature Importance',
                data: sortedData.map(d => d.Importance),
                backgroundColor: sortedData.map((d, i) => {
                    const hue = (i * 137.5) % 360; // Golden angle for color distribution
                    return `hsla(${hue}, 70%, 60%, 0.8)`;
                }),
                borderColor: sortedData.map((d, i) => {
                    const hue = (i * 137.5) % 360;
                    return `hsla(${hue}, 70%, 50%, 1)`;
                }),
                borderWidth: 2
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    labels: { color: '#cbd5e1' }
                },
                title: {
                    display: isExplainableAI,
                    text: 'SHAP-based Explainable AI Feature Importance',
                    color: '#cbd5e1'
                }
            },
            scales: {
                x: {
                    beginAtZero: true,
                    ticks: { color: '#cbd5e1' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' },
                    title: {
                        display: true,
                        text: 'Importance Score',
                        color: '#cbd5e1'
                    }
                },
                y: {
                    ticks: { color: '#cbd5e1' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' },
                    title: {
                        display: true,
                        text: 'Features',
                        color: '#cbd5e1'
                    }
                }
            }
        }
    });
}

// Delete table function
async function deleteTable(tableName) {
    if (!confirm(`Are you sure you want to delete table "${tableName}"? This action cannot be undone.`)) {
        return;
    }

    try {
        const headers = await getAuthHeaders();
        const response = await authFetch(`${API_URL}/api/delete-table/${encodeURIComponent(tableName)}`, {
            method: 'DELETE',
            headers: headers
        });

        const result = await response.json();

        if (result.success) {
            alert(`Table "${tableName}" deleted successfully!`);
            loadCustomTables(); // Reload table list
        } else {
            alert(`Error deleting table: ${result.error}`);
        }
    } catch (error) {
        console.error('Error deleting table:', error);
        alert(`Error deleting table: ${error.message}`);
    }
}

// Make deleteTable available globally
window.deleteTable = deleteTable;

// Dataset Management
document.addEventListener('DOMContentLoaded', () => {
    initializeDatasetManagement();
    loadDatasetStats();
});

function initializeDatasetManagement() {
    const datasetFile = document.getElementById('datasetFile');
    const retrainBtn = document.getElementById('retrainBtn');

    if (datasetFile) {
        datasetFile.addEventListener('change', handleDatasetUpload);
    }

    if (retrainBtn) {
        retrainBtn.addEventListener('click', handleModelRetraining);
    }
}

async function handleDatasetUpload(e) {
    const file = e.target.files[0];
    if (!file) return;

    // First validate
    const formData = new FormData();
    formData.append('file', file);

    try {
        // Show loading
        const validationResults = document.getElementById('validationResults');
        const validationContent = document.getElementById('validationContent');
        validationResults.style.display = 'block';
        validationContent.innerHTML = '<div class="loading"></div> Validating dataset...';

        // Validate
        const validateResponse = await fetch(`${API_URL}/api/validate-dataset`, {
            method: 'POST',
            body: formData
        });

        const validateResult = await validateResponse.json();

        if (!validateResult.success) {
            validationContent.innerHTML = `
                <div class="validation-error">
                    <i class="fas fa-times-circle"></i>
                    Error: ${validateResult.error}
                </div>
            `;
            return;
        }

        // Display validation results
        let validationHTML = '';

        if (validateResult.is_valid) {
            validationHTML += `
                <div class="validation-success">
                    <i class="fas fa-check-circle"></i>
                    ✅ Dataset is valid! Ready to upload.
                </div>
            `;
        }

        if (validateResult.errors && validateResult.errors.length > 0) {
            validateResult.errors.forEach(error => {
                validationHTML += `
                    <div class="validation-error">
                        <i class="fas fa-times-circle"></i>
                        ${error}
                    </div>
                `;
            });
        }

        if (validateResult.warnings && validateResult.warnings.length > 0) {
            validateResult.warnings.forEach(warning => {
                validationHTML += `
                    <div class="validation-warning">
                        <i class="fas fa-exclamation-triangle"></i>
                        ${warning}
                    </div>
                `;
            });
        }

        validationHTML += `
            <div style="margin-top: 1rem; padding: 1rem; background: var(--dark); border-radius: 0.5rem;">
                <strong>Dataset Info:</strong><br>
                Rows: ${validateResult.row_count}<br>
                Columns: ${validateResult.column_count}<br>
                Columns: ${validateResult.columns.join(', ')}
            </div>
        `;

        if (validateResult.is_valid) {
            validationHTML += `
                <button class="btn btn-primary" onclick="uploadToHANA()" style="width: 100%; margin-top: 1rem;">
                    <i class="fas fa-cloud-upload-alt"></i>
                    Upload to HANA Database
                </button>
            `;

            // Store file for later upload
            window.pendingDatasetFile = file;
        }

        validationContent.innerHTML = validationHTML;

    } catch (error) {
        console.error('Validation error:', error);
        const validationContent = document.getElementById('validationContent');
        validationContent.innerHTML = `
            <div class="validation-error">
                <i class="fas fa-times-circle"></i>
                Failed to validate dataset: ${error.message}
            </div>
        `;
    }
}

async function uploadToHANA() {
    if (!window.pendingDatasetFile) {
        alert('No file selected');
        return;
    }

    const formData = new FormData();
    formData.append('file', window.pendingDatasetFile);

    try {
        const uploadResults = document.getElementById('uploadResults');
        const uploadResultsContent = document.getElementById('uploadResultsContent');

        uploadResults.style.display = 'block';
        uploadResultsContent.innerHTML = '<div class="loading"></div> Uploading to HANA database...';
        uploadResults.scrollIntoView({ behavior: 'smooth' });

        const response = await fetch(`${API_URL}/api/upload-dataset`, {
            method: 'POST',
            body: formData
        });

        const result = await response.json();

        if (result.success) {
            uploadResultsContent.innerHTML = `
                <div class="upload-results-success">
                    <h4 style="margin-bottom: 1rem;">
                        <i class="fas fa-check-circle"></i>
                        Upload Successful!
                    </h4>
                    <p>${result.message}</p>
                    
                    <div class="results-grid">
                        <div class="result-item">
                            <div class="result-label">Records Uploaded</div>
                            <div class="result-value">${result.records_uploaded}</div>
                        </div>
                        <div class="result-item">
                            <div class="result-label">Total Records</div>
                            <div class="result-value">${result.dataset_stats.total_records || 'N/A'}</div>
                        </div>
                        <div class="result-item">
                            <div class="result-label">Fraud Cases</div>
                            <div class="result-value">${result.dataset_stats.fraud_count || 'N/A'}</div>
                        </div>
                        <div class="result-item">
                            <div class="result-label">Fraud Rate</div>
                            <div class="result-value">${result.dataset_stats.fraud_rate ? result.dataset_stats.fraud_rate.toFixed(2) + '%' : 'N/A'}</div>
                        </div>
                    </div>
                    
                    <button class="btn btn-primary" onclick="handleModelRetraining()" style="width: 100%; margin-top: 1.5rem;">
                        <i class="fas fa-sync-alt"></i>
                        Retrain Models with New Data
                    </button>
                </div>
            `;

            // Reload dataset stats
            loadDatasetStats();

            // Clear file input
            document.getElementById('datasetFile').value = '';
            window.pendingDatasetFile = null;

        } else {
            uploadResultsContent.innerHTML = `
                <div class="upload-results-error">
                    <h4 style="margin-bottom: 1rem;">
                        <i class="fas fa-times-circle"></i>
                        Upload Failed
                    </h4>
                    <p>${result.message}</p>
                    ${result.errors && result.errors.length > 0 ? `
                        <div style="margin-top: 1rem;">
                            <strong>Errors:</strong>
                            ${result.errors.map(err => `<div>• ${err}</div>`).join('')}
                        </div>
                    ` : ''}
                </div>
            `;
        }

    } catch (error) {
        console.error('Upload error:', error);
        const uploadResultsContent = document.getElementById('uploadResultsContent');
        uploadResultsContent.innerHTML = `
            <div class="upload-results-error">
                <h4><i class="fas fa-times-circle"></i> Upload Failed</h4>
                <p>Error: ${error.message}</p>
            </div>
        `;
    }
}

async function loadDatasetStats() {
    try {
        const response = await fetch(`${API_URL}/api/dataset-stats`);
        const result = await response.json();

        if (result.success && result.stats) {
            const stats = result.stats;
            document.getElementById('totalRecords').textContent = stats.total_records || '0';
            document.getElementById('fraudCount').textContent = stats.fraud_count || '0';
            document.getElementById('fraudRate').textContent = stats.fraud_rate ? stats.fraud_rate.toFixed(2) + '%' : '0%';
        }
    } catch (error) {
        console.error('Error loading dataset stats:', error);
    }
}

async function handleModelRetraining() {
    const retrainBtn = document.getElementById('retrainBtn');
    const trainingStatus = document.getElementById('trainingStatus');
    const progressFill = document.getElementById('progressFill');
    const trainingMessage = document.getElementById('trainingMessage');

    try {
        // Start retraining
        const response = await fetch(`${API_URL}/api/retrain-models`, {
            method: 'POST'
        });

        const result = await response.json();

        if (!result.success) {
            alert(result.error || 'Failed to start training');
            return;
        }

        // Show training status
        trainingStatus.style.display = 'block';
        retrainBtn.disabled = true;
        retrainBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Training in Progress...';

        // Poll for status
        const statusInterval = setInterval(async () => {
            try {
                const statusResponse = await fetch(`${API_URL}/api/training-status`);
                const statusResult = await statusResponse.json();

                if (statusResult.success && statusResult.status) {
                    const status = statusResult.status;

                    // Update progress
                    progressFill.style.width = status.progress + '%';
                    progressFill.textContent = status.progress + '%';
                    trainingMessage.textContent = status.message;

                    // Check if training is complete
                    if (!status.is_training) {
                        clearInterval(statusInterval);

                        if (status.progress === 100) {
                            // Success
                            trainingMessage.innerHTML = `
                                <div style="color: var(--success); font-weight: 600;">
                                    <i class="fas fa-check-circle"></i>
                                    ${status.message}
                                </div>
                            `;

                            // Update last trained time
                            if (status.last_trained) {
                                const lastTrained = new Date(status.last_trained);
                                document.getElementById('lastTrained').textContent =
                                    `Last trained: ${lastTrained.toLocaleString()}`;
                            }

                            // Re-enable button after 3 seconds
                            setTimeout(() => {
                                trainingStatus.style.display = 'none';
                                retrainBtn.disabled = false;
                                retrainBtn.innerHTML = '<i class="fas fa-sync-alt"></i> Retrain All Models';

                                // Reload page to get new models
                                alert('Models retrained successfully! Page will reload to load new models.');
                                location.reload();
                            }, 3000);

                        } else {
                            // Error
                            trainingMessage.innerHTML = `
                                <div style="color: var(--danger); font-weight: 600;">
                                    <i class="fas fa-times-circle"></i>
                                    ${status.message}
                                </div>
                            `;

                            retrainBtn.disabled = false;
                            retrainBtn.innerHTML = '<i class="fas fa-sync-alt"></i> Retrain All Models';
                        }
                    }
                }
            } catch (error) {
                console.error('Error checking training status:', error);
            }
        }, 2000); // Poll every 2 seconds

    } catch (error) {
        console.error('Error starting retraining:', error);
        alert('Failed to start model retraining: ' + error.message);
        retrainBtn.disabled = false;
        retrainBtn.innerHTML = '<i class="fas fa-sync-alt"></i> Retrain All Models';
    }
}

// Custom Dataset Upload
document.addEventListener('DOMContentLoaded', () => {
    initializeCustomDatasetUpload();
    // loadCustomTables() is now called from main initialization to avoid duplicates
});

function initializeCustomDatasetUpload() {
    const customDatasetFile = document.getElementById('customDatasetFile');

    if (customDatasetFile) {
        customDatasetFile.addEventListener('change', handleCustomDatasetUpload);
    }
}

async function handleCustomDatasetUpload(e) {
    const file = e.target.files[0];
    if (!file) return;

    const customSchemaAnalysis = document.getElementById('customSchemaAnalysis');
    const customSchemaContent = document.getElementById('customSchemaContent');

    // Check file size (100MB limit)
    const maxSize = 100 * 1024 * 1024; // 100MB
    if (file.size > maxSize) {
        customSchemaAnalysis.style.display = 'block';
        customSchemaContent.innerHTML = `
            <div class="validation-error">
                <i class="fas fa-times-circle"></i>
                File too large! Maximum size is 100MB. Your file is ${(file.size / (1024 * 1024)).toFixed(2)}MB.
                <br><br>
                Please split your file or use the backend upload method.
            </div>
        `;
        // Reset file input
        e.target.value = '';
        return;
    }

    // Use Fetch API for better handling and debugging
    console.log('Starting custom dataset upload analysis...');
    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await authFetch(`${API_URL}/api/analyze-custom-dataset`, {
            method: 'POST',
            body: formData
        });

        console.log('Response status:', response.status);
        const result = await response.json();
        console.log('Response data:', result);

        if (!result.success) {
            customSchemaContent.innerHTML = `
                <div class="validation-error">
                    <i class="fas fa-times-circle"></i>
                    Error: ${result.error}
                </div>
            `;
            return;
        }

        // Display schema analysis
        const schema = result.schema_info;
        let schemaHTML = `
            <div class="validation-success">
                <i class="fas fa-check-circle"></i>
                ✅ Dataset analyzed successfully!
            </div>
            
            <div style="margin-top: 1rem; padding: 1rem; background: var(--dark); border-radius: 0.5rem;">
                <strong>Dataset Summary:</strong><br>
                Rows: ${schema.row_count}<br>
                Columns: ${schema.column_count}
            </div>
            
            <div style="margin-top: 1rem;">
                <strong>Columns & Data Types:</strong>
                <div class="schema-columns-grid">
        `;

        schema.columns.forEach(col => {
            schemaHTML += `
                <div class="schema-column-item">
                    <div class="schema-column-name">${col.original_name}</div>
                    <div class="schema-column-type">SQL: ${col.sql_type}</div>
                    <div class="schema-column-info">
                        Unique: ${col.unique_count} | Nulls: ${col.null_count}
                    </div>
                </div>
            `;
        });

        schemaHTML += `
                </div>
            </div>
            
            <div style="margin-top: 1.5rem;">
                <label style="display: block; margin-bottom: 0.5rem; font-weight: 600;">
                    <i class="fas fa-table"></i> Table Name:
                </label>
                <input 
                    type="text" 
                    id="customTableName" 
                    value="${result.suggested_table_name}"
                    style="width: 100%; padding: 0.75rem; background: var(--dark); border: 1px solid rgba(255,255,255,0.1); 
                           border-radius: 0.5rem; color: var(--white); font-size: 1rem;"
                    placeholder="Enter table name"
                >
                <small style="color: var(--gray-light); display: block; margin-top: 0.5rem;">
                    Table will be created in HANA database with this name
                </small>
            </div>
            
            <button class="btn btn-primary" onclick="createCustomTable()" style="width: 100%; margin-top: 1.5rem;">
                <i class="fas fa-database"></i>
                Create Table & Upload Data
            </button>
        `;

        customSchemaContent.innerHTML = schemaHTML;

        // Store file for later upload
        window.pendingCustomDatasetFile = file;

        // Show the analysis section
        const customSchemaAnalysis = document.getElementById('customSchemaAnalysis');
        if (customSchemaAnalysis) customSchemaAnalysis.style.display = 'block';

    } catch (error) {
        console.error('Error analyzing dataset:', error);
        customSchemaContent.innerHTML = `
            <div class="validation-error">
                <i class="fas fa-times-circle"></i>
                Upload failed: ${error.message}
            </div>
        `;
    }
}

async function createCustomTable() {
    if (!window.pendingCustomDatasetFile) {
        alert('No file selected');
        return;
    }

    const tableName = document.getElementById('customTableName').value.trim();

    if (!tableName) {
        alert('Please enter a table name');
        return;
    }

    const formData = new FormData();
    formData.append('file', window.pendingCustomDatasetFile);
    formData.append('table_name', tableName);

    try {
        const customUploadResults = document.getElementById('customUploadResults');
        const customUploadResultsContent = document.getElementById('customUploadResultsContent');

        customUploadResults.style.display = 'block';
        customUploadResultsContent.innerHTML = '<div class="loading"></div> Creating table and uploading data...';
        customUploadResults.scrollIntoView({ behavior: 'smooth' });

        const headers = await getAuthHeaders(false); // Don't include Content-Type for FormData
        const response = await fetch(`${API_URL}/api/create-custom-table`, {
            method: 'POST',
            headers: headers,
            body: formData
        });

        const result = await response.json();

        if (result.success) {
            customUploadResultsContent.innerHTML = `
                <div class="upload-results-success" style="border-left: 5px solid var(--success);">
                    <h4 style="margin-bottom: 1rem; color: var(--success); font-size: 1.2rem;">
                        <i class="fas fa-check-circle"></i>
                        SUCCESS: Table Created in HANA DB!
                    </h4>
                    <p style="font-size: 1.1rem; margin-bottom: 1rem;">${result.message}</p>
                    
                    <div style="background: rgba(16, 185, 129, 0.1); padding: 1rem; border-radius: 0.5rem; margin-bottom: 1.5rem;">
                        <i class="fas fa-database"></i> 
                        <strong>Data successfully stored in SAP HANA Cloud.</strong>
                    </div>

                    <div class="results-grid">
                        <div class="result-item">
                            <div class="result-label">Table Name</div>
                            <div class="result-value" style="font-family: monospace;">${result.table_name}</div>
                        </div>
                        <div class="result-item">
                            <div class="result-label">Records Inserted</div>
                            <div class="result-value">${result.records_inserted}</div>
                        </div>
                        <div class="result-item">
                            <div class="result-label">Columns</div>
                            <div class="result-value">${result.schema_info.column_count}</div>
                        </div>
                        <div class="result-item">
                            <div class="result-label">Status</div>
                            <div class="result-value" style="color: var(--success);">✅ Persisted</div>
                        </div>
                    </div>
                    
                    <div style="margin-top: 1.5rem; padding: 1rem; background: var(--dark); border-radius: 0.5rem;">
                        <strong>Next Steps:</strong>
                        <ul style="margin-top: 0.5rem; color: var(--gray-light); padding-left: 1.2rem;">
                            <li>Your table <code>${result.table_name}</code> is now live in the database.</li>
                            <li>You can query it using the table name above.</li>
                            <li>It has been added to the "Your Custom Tables" list below.</li>
                        </ul>
                    </div>
                    
                    <button class="btn btn-secondary" onclick="loadCustomTables()" style="width: 100%; margin-top: 1rem;">
                        <i class="fas fa-sync-alt"></i>
                        Refresh Tables List
                    </button>
                </div>
            `;

            // Reload custom tables list
            loadCustomTables();

            // Clear file input
            document.getElementById('customDatasetFile').value = '';
            window.pendingCustomDatasetFile = null;

            // Clear schema analysis
            document.getElementById('customSchemaAnalysis').style.display = 'none';

        } else {
            customUploadResultsContent.innerHTML = `
                <div class="upload-results-error">
                    <h4 style="margin-bottom: 1rem;">
                        <i class="fas fa-times-circle"></i>
                        Table Creation Failed
                    </h4>
                    <p>${result.message}</p>
                </div>
            `;
        }

    } catch (error) {
        console.error('Upload error:', error);
        const customUploadResultsContent = document.getElementById('customUploadResultsContent');
        customUploadResultsContent.innerHTML = `
            <div class="upload-results-error">
                <h4><i class="fas fa-times-circle"></i> Upload Failed</h4>
                <p>Error: ${error.message}</p>
            </div>
        `;
    }
}

// Global variables for training workflow
let selectedTableName = null;
let selectedTargetColumn = null;
let isSelectingTable = false; // Flag to prevent duplicate modal opens

async function loadCustomTables() {
    try {
        const customTablesList = document.getElementById('customTablesList');
        customTablesList.innerHTML = '<div class="loading"></div> Loading tables...';

        const response = await authFetch(`${API_URL}/api/list-custom-tables`);
        const result = await response.json();

        if (result.success && result.tables && result.tables.length > 0) {
            let tablesHTML = '';

            result.tables.forEach(table => {
                // Escape table name to prevent XSS and ensure proper onclick handling
                const safeTableName = table.table_name.replace(/'/g, "\\'");
                tablesHTML += `
                    <div class="table-item" data-table-name="${safeTableName}" style="position: relative;">
                        <div class="table-item-header">
                            <div class="table-item-name" onclick="selectTableForTraining('${safeTableName}')" style="cursor: pointer;">
                                <i class="fas fa-table"></i> ${table.table_name}
                            </div>
                            <div style="display: flex; gap: 0.5rem; align-items: center;">
                                <div style="color: var(--primary); font-size: 0.9rem; cursor: pointer;" onclick="selectTableForTraining('${safeTableName}')">
                                    <i class="fas fa-mouse-pointer"></i> Train
                                </div>
                                <button onclick="deleteTable('${safeTableName}')" class="btn btn-danger" style="padding: 0.25rem 0.5rem; font-size: 0.8rem;" title="Delete table">
                                    <i class="fas fa-trash"></i>
                                </button>
                            </div>
                        </div>
                        <div class="table-item-meta">
                            <span><i class="fas fa-database"></i> ${table.row_count || 0} rows</span>
                            <span><i class="fas fa-clock"></i> ${table.created_at ? new Date(table.created_at).toLocaleDateString() : 'N/A'}</span>
                        </div>
                    </div>
                `;
            });

            customTablesList.innerHTML = tablesHTML;
        } else {
            customTablesList.innerHTML = `
                <div style="text-align: center; padding: 2rem; color: var(--gray-light);">
                    <i class="fas fa-inbox" style="font-size: 3rem; margin-bottom: 1rem; opacity: 0.3;"></i>
                    <p>No tables found in DBADMIN schema</p>
                    <p style="font-size: 0.9rem;">Upload a CSV file to create your first table!</p>
                </div>
            `;
        }

    } catch (error) {
        console.error('Error loading tables:', error);
        const customTablesList = document.getElementById('customTablesList');
        customTablesList.innerHTML = `
            <div class="validation-error">
                <i class="fas fa-times-circle"></i>
                Failed to load tables: ${error.message}
            </div>
        `;
    }
}

async function selectTableForTraining(tableName) {
    // Prevent multiple calls - check if already processing or modal is already open
    if (isSelectingTable) {
        console.log('Already processing table selection, ignoring duplicate call');
        return;
    }
    
    const modal = document.getElementById('targetColumnModal');
    if (modal && modal.style.display === 'flex') {
        console.log('Modal already open, ignoring duplicate call');
        return;
    }
    
    isSelectingTable = true;
    selectedTableName = tableName;
    
    try {
        // Fetch columns for this table
        const response = await authFetch(`${API_URL}/api/get-table-columns/${tableName}`);
        const result = await response.json();

        if (!result.success) {
            alert('Error: ' + result.error);
            isSelectingTable = false; // Reset flag on error
            return;
        }

        // Show modal with columns
        const columnList = document.getElementById('targetColumnList');
        const startTrainingBtn = document.getElementById('startTrainingBtn');
        
        // Reset modal state
        if (startTrainingBtn) {
            startTrainingBtn.disabled = true;
            startTrainingBtn.innerHTML = '<i class="fas fa-play"></i> Start Training';
        }
        selectedTargetColumn = null;
        
        // Hide selected column info
        const selectedColumnInfo = document.getElementById('selectedColumnInfo');
        if (selectedColumnInfo) {
            selectedColumnInfo.style.display = 'none';
        }
        
        if (result.columns && result.columns.length > 0) {
            let columnsHTML = '';
            
            result.columns.forEach(col => {
                // Skip metadata columns
                if (['UPLOAD_TIMESTAMP', 'DATA_SOURCE', 'ROW_ID'].includes(col.name)) {
                    return;
                }
                
                columnsHTML += `
                    <div class="column-item" onclick="selectTargetColumn('${col.name}')" data-column="${col.name}">
                        <div class="column-item-name">${col.name}</div>
                        <div class="column-item-type">Type: ${col.type}</div>
                    </div>
                `;
            });
            
            columnList.innerHTML = columnsHTML || '<p style="color: var(--gray-light);">No suitable columns found</p>';
        } else {
            columnList.innerHTML = '<p style="color: var(--gray-light);">No columns found</p>';
        }
        
        if (modal) {
            modal.style.display = 'flex';
        }
        isSelectingTable = false; // Reset flag after modal is shown
    } catch (error) {
        console.error('Error fetching columns:', error);
        alert('Failed to load columns: ' + error.message);
        isSelectingTable = false; // Reset flag on error
    }
}

function selectTargetColumn(columnName) {
    // Only allow selection if no column is already selected, or allow changing selection
    if (selectedTargetColumn && selectedTargetColumn !== columnName) {
        // User is changing selection - confirm
        if (!confirm(`You have already selected "${selectedTargetColumn}". Do you want to change to "${columnName}"?`)) {
            return;
        }
    }
    
    selectedTargetColumn = columnName;
    
    // Update UI to show selected column
    document.querySelectorAll('.column-item').forEach(item => {
        item.classList.remove('selected');
        if (item.getAttribute('data-column') === columnName) {
            item.classList.add('selected');
        }
    });
    
    // Show selected column info and enable start button
    const selectedColumnInfo = document.getElementById('selectedColumnInfo');
    const selectedColumnName = document.getElementById('selectedColumnName');
    const startTrainingBtn = document.getElementById('startTrainingBtn');
    
    if (selectedColumnInfo && selectedColumnName) {
        selectedColumnInfo.style.display = 'block';
        selectedColumnName.textContent = columnName;
    }
    
    if (startTrainingBtn) {
        startTrainingBtn.disabled = false;
        startTrainingBtn.innerHTML = `<i class="fas fa-play"></i> Start Training with "${columnName}"`;
    }
}

function closeTargetColumnModal() {
    const modal = document.getElementById('targetColumnModal');
    modal.style.display = 'none';
    selectedTableName = null;
    selectedTargetColumn = null;
    isSelectingTable = false; // Reset flag when modal is closed
    
    // Clear selections
    document.querySelectorAll('.column-item').forEach(item => {
        item.classList.remove('selected');
    });
    
    // Hide selected column info and disable start button
    const selectedColumnInfo = document.getElementById('selectedColumnInfo');
    const startTrainingBtn = document.getElementById('startTrainingBtn');
    
    if (selectedColumnInfo) {
        selectedColumnInfo.style.display = 'none';
    }
    
    if (startTrainingBtn) {
        startTrainingBtn.disabled = true;
        startTrainingBtn.innerHTML = '<i class="fas fa-play"></i> Start Training';
    }
}

async function startTrainingFromTable() {
    if (!selectedTableName || !selectedTargetColumn) {
        alert('Please select a target column');
        return;
    }

    // Store values before closing modal (since closeTargetColumnModal clears them)
    const tableName = selectedTableName;
    const targetColumn = selectedTargetColumn;

    try {
        // Close modal
        closeTargetColumnModal();

        // Show training status
        const trainingStatus = document.getElementById('trainingStatus');
        const progressFill = document.getElementById('progressFill');
        const trainingMessage = document.getElementById('trainingMessage');
        
        trainingStatus.style.display = 'block';
        progressFill.style.width = '0%';
        trainingMessage.textContent = 'Starting training...';

        // Start training
        const response = await authFetch(`${API_URL}/api/train-from-table`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                table_name: tableName,
                target_column: targetColumn
            })
        });

        const result = await response.json();

        if (!result.success) {
            alert(result.error || 'Failed to start training');
            trainingStatus.style.display = 'none';
            return;
        }

        // Poll for training status
        const statusInterval = setInterval(async () => {
            try {
                const statusResponse = await fetch(`${API_URL}/api/training-status`);
                const statusResult = await statusResponse.json();

                if (statusResult.success && statusResult.status) {
                    const status = statusResult.status;

                    // Update progress
                    progressFill.style.width = status.progress + '%';
                    progressFill.textContent = status.progress + '%';
                    trainingMessage.textContent = status.message;

                    // Check if training is complete
                    if (!status.is_training) {
                        clearInterval(statusInterval);

                        if (status.progress === 100) {
                            // Success
                            trainingMessage.innerHTML = `
                                <div style="color: var(--success); font-weight: 600;">
                                    <i class="fas fa-check-circle"></i>
                                    ${status.message}
                                </div>
                            `;

                            // Reload form and page after 3 seconds to load new models
                            setTimeout(() => {
                                alert('Models trained successfully! Page will reload to load new models.');
                                // Reload prediction form first
                                loadPredictionForm();
                                setTimeout(() => {
                                    location.reload();
                                }, 500);
                            }, 3000);

                        } else {
                            // Error
                            trainingMessage.innerHTML = `
                                <div style="color: var(--danger); font-weight: 600;">
                                    <i class="fas fa-times-circle"></i>
                                    ${status.message}
                                </div>
                            `;
                        }
                    }
                }
            } catch (error) {
                console.error('Error checking training status:', error);
            }
        }, 2000); // Poll every 2 seconds

    } catch (error) {
        console.error('Error starting training:', error);
        alert('Failed to start training: ' + error.message);
        document.getElementById('trainingStatus').style.display = 'none';
    }
}

// Close modal when clicking outside
window.onclick = function(event) {
    const modal = document.getElementById('targetColumnModal');
    if (event.target === modal) {
        closeTargetColumnModal();
    }
}
