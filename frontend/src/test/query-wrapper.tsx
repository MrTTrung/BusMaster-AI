import React, { useState } from 'react';
import { QueryClientProvider } from '@tanstack/react-query';
import { createQueryClient } from '@/lib/query-client';

/** `render(ui, { wrapper: QueryWrapper })`: the app's own query settings with an empty cache for each test. */
export const QueryWrapper: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [client] = useState(createQueryClient);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
};
