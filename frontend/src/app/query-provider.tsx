import React, { useEffect, useState } from 'react';
import { QueryClientProvider } from '@tanstack/react-query';
import { createQueryClient, useQueryScope } from '@/lib/query-client';

/** Inside AuthProvider: signing out or changing account drops the cached answers of the account before. */
export const QueryProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [client] = useState(createQueryClient);
  const scope = useQueryScope();
  useEffect(() => {
    client.removeQueries({ predicate: (query) => query.queryKey[0] !== scope });
  }, [client, scope]);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
};
