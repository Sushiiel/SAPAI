// API Base URL
const API_URL = window.location.origin;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initializeNavigation();
    initializePredictionForm();
    initializeBatchUpload();
    loadAnalytics();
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

// Prediction Form
function initializePredictionForm() {
    const form = document.getElementById('predictionForm');
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        await handlePrediction();
    });

    // Auto-calculate fields
    const transactionAmount = document.getElementById('transaction_amount');
    const amountPaid = document.getElementById('amount_paid');
    const vehicleSpeed = document.getElementById('vehicle_speed');

    [transactionAmount, amountPaid, vehicleSpeed].forEach(input => {
        input.addEventListener('input', updateAutoCalculated);
    });
}

function updateAutoCalculated() {
    const transactionAmount = parseFloat(document.getElementById('transaction_amount').value) || 0;
    const amountPaid = parseFloat(document.getElementById('amount_paid').value) || 0;
    const vehicleSpeed = parseFloat(document.getElementById('vehicle_speed').value) || 0;

    const difference = transactionAmount - amountPaid;
    const underpaymentFlag = difference > 5 ? 1 : 0;
    const speedAnomalyFlag = (vehicleSpeed > 120 || vehicleSpeed < 40) ? 1 : 0;

    // Update info box
    const infoBox = document.querySelector('.info-box span');
    infoBox.innerHTML = `
        Amount Difference: $${difference.toFixed(2)} | 
        Underpayment: ${underpaymentFlag ? 'Yes' : 'No'} | 
        Speed Anomaly: ${speedAnomalyFlag ? 'Yes' : 'No'}
    `;
}

async function handlePrediction() {
    const transactionAmount = parseFloat(document.getElementById('transaction_amount').value);
    const amountPaid = parseFloat(document.getElementById('amount_paid').value);
    const vehicleSpeed = parseFloat(document.getElementById('vehicle_speed').value);

    const amountDifference = transactionAmount - amountPaid;
    const underpaymentFlag = amountDifference > 5 ? 1 : 0;
    const speedAnomalyFlag = (vehicleSpeed > 120 || vehicleSpeed < 40) ? 1 : 0;

    const data = {
        transaction_amount: transactionAmount,
        amount_paid: amountPaid,
        amount_difference: amountDifference,
        underpayment_flag: underpaymentFlag,
        vehicle_speed: vehicleSpeed,
        speed_anomaly_flag: speedAnomalyFlag
    };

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
            const response = await fetch(`${API_URL}/api/batch-predict`, {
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

function createFeatureImportanceChart(data) {
    const ctx = document.getElementById('featureImportanceChart');
    if (!ctx) return;

    new Chart(ctx, {
        type: 'horizontalBar',
        data: {
            labels: data.map(d => d.Feature),
            datasets: [{
                label: 'Importance',
                data: data.map(d => d.Importance),
                backgroundColor: 'rgba(16, 185, 129, 0.8)',
                borderColor: 'rgba(16, 185, 129, 1)',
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
                }
            },
            scales: {
                x: {
                    beginAtZero: true,
                    ticks: { color: '#cbd5e1' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' }
                },
                y: {
                    ticks: { color: '#cbd5e1' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' }
                }
            }
        }
    });
}
