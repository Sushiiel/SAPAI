---
title: SAP HANA Cloud AI Platform
emoji: 🤖
colorFrom: black
colorTo: white
sdk: docker
pinned: false
license: mit
---

# SAP HANA Cloud AI Platform

A modern, multi-tenant AI/ML platform built on SAP HANA Cloud with Firebase authentication.

## Features

- 🔐 Firebase Authentication with email verification
- 🗄️ Multi-tenant architecture (per-user HANA schemas)
- 🤖 Multiple AI Models (XGBoost, Random Forest, Gradient Boosting, Neural Networks)
- 📊 SHAP-based Explainable AI
- 📈 Real-time predictions
- 📁 Dataset management
- 🎨 Modern black/white UI

## Setup

1. Configure environment variables in Hugging Face Space settings:
   - `HANA_USER` - SAP HANA database user
   - `HANA_PASSWORD` - SAP HANA database password
   - `HANA_HOST` - SAP HANA database host
   - `FIREBASE_SERVICE_ACCOUNT` - Firebase service account JSON (as string)
   - `SECRET_KEY` - Flask secret key

2. The application will automatically start on port 7860.

## Usage

Visit your Hugging Face Space URL to access the application.
