import React from 'react';
import { RouterProvider } from 'react-router-dom';
import { QueryProvider } from '@/app/query-provider';
import { router } from '@/routes';
import { ToastProvider } from '@/components/ui/toast';
import { TooltipProvider } from '@/components/ui/tooltip';

export const App: React.FC = () => {
  return (
    <QueryProvider>
      <TooltipProvider delayDuration={300}>
        <ToastProvider>
          <RouterProvider router={router} />
        </ToastProvider>
      </TooltipProvider>
    </QueryProvider>
  );
};

export default App;
