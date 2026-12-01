import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import ProtectedRoute from './components/ProtectedRoute';
import { AuthProvider } from './context/AuthContext';
import { useAuth } from './context/useAuth';
import AdminDashboard from './pages/AdminDashboard';
import CustomerDashboard from './pages/CustomerDashboard';
import Login from './pages/Login';
import MerchantDashboard from './pages/MerchantDashboard';
import { getPortalPath } from './services/formatters';

function HomeRedirect() {
  const { isAuthenticated, user, loading } = useAuth();
  if (loading) {
    return null;
  }
  if (isAuthenticated && user) {
    return <Navigate to={getPortalPath(user.role)} replace />;
  }
  return <Navigate to="/login" replace />;
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<HomeRedirect />} />
          <Route path="/login" element={<Login />} />
          <Route
            path="/customer/dashboard"
            element={
              <ProtectedRoute allowedRole="CUSTOMER">
                <CustomerDashboard />
              </ProtectedRoute>
            }
          />
          <Route path="/customer" element={<Navigate to="/customer/dashboard" replace />} />
          <Route
            path="/merchant/dashboard"
            element={
              <ProtectedRoute allowedRole="MERCHANT">
                <MerchantDashboard />
              </ProtectedRoute>
            }
          />
          <Route path="/merchant" element={<Navigate to="/merchant/dashboard" replace />} />
          <Route
            path="/admin/dashboard"
            element={
              <ProtectedRoute allowedRole="ADMIN">
                <AdminDashboard />
              </ProtectedRoute>
            }
          />
          <Route path="/admin" element={<Navigate to="/admin/dashboard" replace />} />
          <Route path="*" element={<HomeRedirect />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
