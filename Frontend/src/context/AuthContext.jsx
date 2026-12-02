import React, { useEffect, useState } from 'react';
import { authApi } from '../services/api';
import { AuthContext } from './useAuth';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem('wallet_token'));
  const [loading, setLoading] = useState(() => Boolean(localStorage.getItem('wallet_token')));

  useEffect(() => {
    let active = true;

    async function verifySession() {
      const savedToken = localStorage.getItem('wallet_token');
      if (!savedToken) {
        if (active) {
          setLoading(false);
        }
        return;
      }

      try {
        const res = await authApi.getMe();
        if (active) {
          setUser(res.data.user);
        }
      } catch {
        localStorage.removeItem('wallet_token');
        if (active) {
          setToken(null);
          setUser(null);
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    verifySession();

    const handleUnauthorized = () => {
      if (active) {
        setToken(null);
        setUser(null);
      }
    };
    window.addEventListener('auth:unauthorized', handleUnauthorized);

    return () => {
      active = false;
      window.removeEventListener('auth:unauthorized', handleUnauthorized);
    };
  }, []);

  async function register(payload) {
    const res = await authApi.register(payload);
    return res.data;
  }

  async function login({ portal, identifier, password }) {
    const res = await authApi.login({ portal, identifier, password });
    const { token: newToken, user: loggedUser } = res.data;
    localStorage.setItem('wallet_token', newToken);
    setToken(newToken);
    setUser(loggedUser);
    return loggedUser;
  }

  async function logout() {
    try {
      await authApi.logout();
    } catch {
      // Clear local session even if token already expired
    } finally {
      localStorage.removeItem('wallet_token');
      setToken(null);
      setUser(null);
    }
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        isAuthenticated: Boolean(user && token),
        register,
        login,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
