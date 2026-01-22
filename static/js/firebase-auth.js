// Initialize Firebase with your config
const firebaseConfig = {
  apiKey: "AIzaSyCtX4k-SgUhLHbKI9nEyQdzT5QGYtVIbYQ",
  authDomain: "sap-project-33b0c.firebaseapp.com",
  projectId: "sap-project-33b0c",
  storageBucket: "sap-project-33b0c.firebasestorage.app",
  messagingSenderId: "1089101074668",
  appId: "1:1089101074668:web:0370af338a933e9f0595c9",
  measurementId: "G-S47GQYM7KY"
};

// Initialize Firebase
const app = firebase.initializeApp(firebaseConfig);
const analytics = firebase.analytics();
const auth = firebase.auth();

document.addEventListener('DOMContentLoaded', function() {
  // Check if we're on the login or signup page
  const loginForm = document.getElementById('login-form');
  const signupForm = document.getElementById('signup-form');
  const logoutBtn = document.getElementById('logout-btn');

  // Handle login
  if (loginForm) {
    loginForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const email = document.getElementById('email').value;
      const password = document.getElementById('password').value;
      
      try {
        const userCredential = await auth.signInWithEmailAndPassword(email, password);
        const idToken = await userCredential.user.getIdToken();
        
        // Send token to backend
        const response = await fetch('/api/verify-token', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${idToken}`
          }
        });
        
        if (response.ok) {
          window.location.href = '/';
        } else {
          alert('Login failed. Please try again.');
        }
      } catch (error) {
        console.error('Login error:', error);
        alert(error.message);
      }
    });
  }

  // Handle signup
  if (signupForm) {
    signupForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const email = document.getElementById('email').value;
      const password = document.getElementById('password').value;
      const confirmPassword = document.getElementById('confirm-password').value;
      
      if (password !== confirmPassword) {
        alert('Passwords do not match');
        return;
      }
      
      try {
        const userCredential = await auth.createUserWithEmailAndPassword(email, password);
        // Send email verification
        await userCredential.user.sendEmailVerification();
        alert('Verification email sent! Please check your inbox.');
        window.location.href = '/login';
      } catch (error) {
        console.error('Signup error:', error);
        alert(error.message);
      }
    });
  }

  // Handle logout
  if (logoutBtn) {
    logoutBtn.addEventListener('click', async () => {
      try {
        await auth.signOut();
        // Clear any session data
        await fetch('/api/logout', { method: 'POST' });
        window.location.href = '/login';
      } catch (error) {
        console.error('Logout error:', error);
      }
    });
  }

  // Check auth state
  auth.onAuthStateChanged(async (user) => {
    if (user) {
      // User is signed in
      console.log('User is signed in:', user.email);
      // Update UI for logged-in user
      const userElements = document.querySelectorAll('.user-email');
      userElements.forEach(el => {
        el.textContent = user.email;
        el.style.display = 'inline';
      });
      
      const authButtons = document.querySelectorAll('.auth-buttons');
      authButtons.forEach(btn => btn.style.display = 'none');
      
      const protectedElements = document.querySelectorAll('.protected');
      protectedElements.forEach(el => el.style.display = 'block');
    } else {
      // User is signed out
      console.log('User is signed out');
      // Update UI for logged-out user
      const protectedElements = document.querySelectorAll('.protected');
      protectedElements.forEach(el => el.style.display = 'none');
      
      const authButtons = document.querySelectorAll('.auth-buttons');
      authButtons.forEach(btn => btn.style.display = 'block');
    }
  });
});
