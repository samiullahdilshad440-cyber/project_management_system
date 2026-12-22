import { createContext, useContext, useEffect, useState } from 'react';
import api, { apiUrl } from '../api';

const AuthContext = createContext(null);
// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/auth/me')
      .then((r) => setUser(r.data))
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  const login = async (email, password) =>
    setUser((await api.post('/auth/login', { email, password })).data);

  const register = async (name, email, password) =>
    setUser((await api.post('/auth/register', { name, email, password })).data);

  // The server checks the Google email against the saved teacher list:
  // a match signs in as a teacher, anyone else as a student.
  const loginWithGoogle = () => {
    window.location.href = apiUrl('/auth/google');
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } finally {
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, loginWithGoogle, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
