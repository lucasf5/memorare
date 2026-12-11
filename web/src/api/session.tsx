import { useQueryClient } from '@tanstack/react-query';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api, tokenStore } from './client';

interface SessionValue {
  signedIn: boolean;
  signIn: (mode: 'login' | 'register', email: string, password: string) => Promise<void>;
  signOut: () => void;
}

/** Fired on any 401 so the session can end itself. */
export const UNAUTHORIZED_EVENT = 'memorare:unauthorized';

const SessionContext = createContext<SessionValue | null>(null);

/** Keeps the access token and clears cached data when the learner signs out. */
export function SessionProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [signedIn, setSignedIn] = useState(() => tokenStore.get() !== null);

  const signIn = useCallback<SessionValue['signIn']>(async (mode, email, password) => {
    const { access_token } = mode === 'login' ? await api.login(email, password) : await api.register(email, password);
    tokenStore.set(access_token);
    setSignedIn(true);
  }, []);

  const signOut = useCallback(() => {
    tokenStore.set(null);
    queryClient.clear();
    setSignedIn(false);
  }, [queryClient]);

  useEffect(() => {
    window.addEventListener(UNAUTHORIZED_EVENT, signOut);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, signOut);
  }, [signOut]);

  const value = useMemo(() => ({ signedIn, signIn, signOut }), [signedIn, signIn, signOut]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error('useSession must be used inside SessionProvider');
  return value;
}
