/**
 * src/hooks/useAuth.js - Re-exports session helpers from src/lib/api.js.
 *
 * getToken() returns the in-memory access JWT (not the httpOnly refresh cookie).
 * isAuthenticated() is true while the access token or session flag is valid.
 */
export {
  getToken,
  setToken,
  clearToken,
  getUser,
  setUser,
  getFirm,
  setFirm,
  isAuthenticated,
} from '../lib/api';

import { getUser } from '../lib/api';

export function getEmail() {
  const user = getUser();
  return user?.email || null;
}
