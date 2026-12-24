import React, { useEffect, useState } from 'react';
import { FlaskConical } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { siteService } from '@/services/site';

/* SM-K: shown on every screen of a demo organization (admin, driver, customer)
 * and on the public site when the public company is a demo one (staging).
 * The backend refuses every booking in a demo organization; the banner only
 * makes sure nobody mistakes demo data for real data. */

export const DemoBanner: React.FC<{ checkPublicSite?: boolean }> = ({ checkPublicSite = false }) => {
  const { user } = useAuth();
  const [siteDemo, setSiteDemo] = useState(false);
  useEffect(() => {
    if (!checkPublicSite) return;
    let alive = true;
    void siteService.isDemo().then((v) => { if (alive) setSiteDemo(v); });
    return () => { alive = false; };
  }, [checkPublicSite]);
  if (!user?.organizationIsDemo && !siteDemo) return null;
  return (
    <div role="status" className="bg-amber-400 text-amber-950 px-4 py-2 text-center text-sm font-medium">
      <FlaskConical className="mr-1.5 inline h-4 w-4 align-[-2px]" aria-hidden="true" />
      <strong>DEMO</strong> · Dữ liệu minh hoạ, không phải dữ liệu thật. Không thể đặt vé hay giao dịch.
    </div>
  );
};
