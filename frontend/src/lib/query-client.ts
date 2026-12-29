import { QueryClient } from '@tanstack/react-query';
import { useAuth } from '@/context/AuthContext';

const MINUTE = 60_000;

export const createQueryClient = () => new QueryClient({
  defaultOptions: {
    queries: {
      retry: false, // a failed read is shown with a "try again" button; the server is never asked again on its own
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
      refetchOnMount: true, // only when older than staleTime
      staleTime: MINUTE,
      gcTime: 5 * MINUTE,
      networkMode: 'always', // offline: fail at once with our message instead of waiting and firing all together later
    },
    mutations: { retry: false, networkMode: 'always' },
  },
});

/** First part of every key: one account's answers are never shown to another account or role. */
export const useQueryScope = (): string => {
  const { user } = useAuth();
  return user ? `${user.id}:${user.role}` : 'guest';
};
