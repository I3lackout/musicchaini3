import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import AuthComponent from './components/AuthComponent';
import Library from './components/Library';
import axios from 'axios';
import './shared.css';

// Import authentication utility functions and ProtectedRoute component
import { handleSignup, handleLogin, handleLogout, ProtectedRoute } from './authUtils';

const IndexPage = () => (
  <div>
    {/* Your index page content goes here */}
  </div>
);

const LogoutComponent = () => {
  const [error, setError] = useState('');

  const handleLogoutClick = async () => {
    try {
      await handleLogout(); // Call handleLogout function from authUtils
      // Redirect to home page after logout
      return <Navigate to="/" />;
    } catch (error) {
      setError('Error logging out. Please try again.'); // Handle error
    }
  };

  return (
    <div>
      <h2>Logout</h2>
      <button onClick={handleLogoutClick}>Logout</button>
      {error && <p>{error}</p>}
    </div>
  );
};

const App = () => {
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  useEffect(() => {
    // Check if the user is logged in
    const checkLoginStatus = async () => {
      try {
        await axios.get('/user'); // Check if user is logged in
        setIsLoggedIn(true); // User is logged in
      } catch (error) {
        setIsLoggedIn(false); // User is not logged in
      }
    };

    checkLoginStatus();
  }, []);

  return (
    <Router>
      <div className="App">
        <Routes>
          <Route path="/" element={<IndexPage />} />
          <Route path="/signup" element={<AuthComponent mode="signup" handleAuth={handleSignup} />} />
          <Route path="/login" element={<AuthComponent mode="login" handleAuth={handleLogin} />} />
          <Route path="/logout" element={<LogoutComponent />} />
          {/* Use ProtectedRoute for routes that require authentication */}
          <ProtectedRoute path="/library" element={<Library />} isLoggedIn={isLoggedIn} />
          {/* Add other routes as needed */}
        </Routes>
      </div>
    </Router>
  );
};

export default App;
