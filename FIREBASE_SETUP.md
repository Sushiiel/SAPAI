# Firebase Authentication Setup

This application uses Firebase Authentication for user management. Here's what you need to set up:

## Frontend Setup (Already Done)

The Firebase configuration is already embedded in:
- `templates/login.html` - Login/signup page
- `templates/index.html` - Main application page

## Backend Setup (Required)

To enable Firebase token verification on the backend, you need to:

### Option 1: Service Account File (Recommended for Production)

1. Go to Firebase Console → Project Settings → Service Accounts
2. Click "Generate New Private Key"
3. Save the JSON file as `firebase-service-account.json` in the project root
4. The `auth_manager.py` will automatically detect and use it

### Option 2: Environment Variable (For Cloud Deployments)

Set the `FIREBASE_SERVICE_ACCOUNT` environment variable with the JSON content:

```bash
export FIREBASE_SERVICE_ACCOUNT='{"type":"service_account","project_id":"..."}'
```

### Option 3: Development Mode (Limited Functionality)

If neither option is available, the app will continue to run but token verification will be limited. For production, you MUST set up one of the above options.

## Features Implemented

✅ Email/Password Authentication
✅ Email Verification
✅ Per-User HANA Schema Creation
✅ Protected API Routes
✅ Token-based Authentication
✅ Logout Functionality
✅ User Info Display in Header

## User Flow

1. **Sign Up**: User creates account → Email verification sent
2. **Email Verification**: User clicks link in email → Account verified
3. **Login**: User logs in → Backend creates/uses their HANA schema
4. **Data Isolation**: Each user's data is stored in their own schema
5. **Logout**: User logs out → Token cleared → Redirected to login

## Schema Naming

User schemas are created based on Firebase UID:
- UID is sanitized to create a valid HANA schema name
- Format: `U_<sanitized_uid>` (uppercase, max 30 chars)
- Each user gets their own isolated schema

## Security Notes

- All API routes (except `/login` and `/api/register-user`) require authentication
- Tokens are verified on every request
- Invalid/expired tokens redirect to login page
- User data is isolated by schema
