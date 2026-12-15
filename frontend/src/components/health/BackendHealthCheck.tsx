import React, { useEffect, useState } from 'react';
import { Activity, CheckCircle, XCircle, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { apiClient } from '@/lib/api-client';

interface HealthStatus {
  status: string;
  service?: string;
  database?: string;
  timestamp?: string;
}

export const BackendHealthCheck: React.FC = () => {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const checkHealth = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getApiHealth<HealthStatus>();
      setHealth(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    checkHealth();
  }, []);

  const isConnected = health?.status === 'ok';
  const dbConnected = health?.database === 'connected';

  return (
    <Card className="w-full max-w-md">
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium flex items-center gap-2">
          <Activity className="h-4 w-4" />
          Backend Health
        </CardTitle>
        <Button
          variant="ghost"
          size="sm"
          onClick={checkHealth}
          aria-label="Kiểm tra lại kết nối backend"
          disabled={loading}
        >
          <RefreshCw aria-hidden="true" className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
        </Button>
      </CardHeader>
      <CardContent>
        {loading && !health && (
          <p className="text-sm text-muted-foreground">Checking...</p>
        )}
        {error && (
          <div className="flex items-center gap-2 text-sm text-destructive">
            <XCircle className="h-4 w-4" />
            <span>{error}</span>
          </div>
        )}
        {health && !error && (
          <div className="space-y-2">
            <div className="flex items-center gap-2 text-sm">
              {isConnected ? (
                <CheckCircle className="h-4 w-4 text-green-500" />
              ) : (
                <XCircle className="h-4 w-4 text-red-500" />
              )}
              <span>API: {health.status}</span>
            </div>
            {health.database && (
              <div className="flex items-center gap-2 text-sm">
                {dbConnected ? (
                  <CheckCircle className="h-4 w-4 text-green-500" />
                ) : (
                  <XCircle className="h-4 w-4 text-yellow-500" />
                )}
                <span>DB: {health.database}</span>
              </div>
            )}
            {health.timestamp && (
              <p className="text-xs text-muted-foreground">
                {new Date(health.timestamp).toLocaleString()}
              </p>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
};
