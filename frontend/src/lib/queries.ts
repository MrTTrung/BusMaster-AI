import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback } from 'react';
import { useAuth } from '@/context/AuthContext';
import { useQueryScope } from '@/lib/query-client';
import { mobilityService } from '@/services/mobility';
import { socialService, type OperatorDetail, type OperatorProfile } from '@/services/social';
import { vehicleService } from '@/services/vehicles';
import type { Vehicle } from '@/types';

/*
 * Shared, cached reads (TanStack Query). Only lists that several screens ask for
 * again and that change rarely. Bookings, seats, trips, schedules and money are
 * not here on purpose: they must be read fresh. The services and the API client
 * stay the only way to the server.
 */

const MINUTE = 60_000;

/** Choices of the feed filter: routes, vehicle types, companies. */
export const useFeedFilters = () => {
  const scope = useQueryScope();
  const { status, isAuthenticated } = useAuth();
  return useQuery({
    queryKey: [scope, 'feed-filters', isAuthenticated],
    queryFn: () => socialService.filters(isAuthenticated),
    enabled: status !== 'loading',
    staleTime: 5 * MINUTE,
  });
};

const OPERATORS = 'operators';

export const useOperators = (signedIn: boolean, enabled = true) => {
  const scope = useQueryScope();
  return useQuery({
    queryKey: [scope, OPERATORS, 'list', signedIn],
    queryFn: () => socialService.operators(signedIn),
    enabled,
  });
};

/** One company with its fleet; two parts of its page share this answer. */
export const useOperatorDetail = (slug: string, enabled = true) => {
  const scope = useQueryScope();
  const { status, isAuthenticated } = useAuth();
  return useQuery<OperatorDetail>({
    queryKey: [scope, OPERATORS, slug, isAuthenticated],
    queryFn: () => socialService.operatorDetail(slug, isAuthenticated),
    enabled: enabled && status !== 'loading',
  });
};

/** The company of the site or of the account. */
const useOwnOperator = (enabled: boolean) => {
  const scope = useQueryScope();
  const { status, isAuthenticated } = useAuth();
  return useQuery<OperatorProfile>({
    queryKey: [scope, OPERATORS, null, isAuthenticated],
    queryFn: () => socialService.operator(isAuthenticated),
    enabled: enabled && status !== 'loading',
  });
};

export const useOperatorCard = (slug?: string) => {
  const own = useOwnOperator(!slug);
  const other = useOperatorDetail(slug ?? '', Boolean(slug));
  const query = slug ? other : own;
  const scope = useQueryScope();
  const { isAuthenticated } = useAuth();
  const client = useQueryClient();
  /** After following: this card shows the server's answer, every other copy is read again when next opened. */
  const followed = (change: Pick<OperatorProfile, 'isFollowing' | 'followerCount'>) => {
    void client.invalidateQueries({ queryKey: [scope, OPERATORS], refetchType: 'none' });
    client.setQueryData<OperatorProfile>([scope, OPERATORS, slug ?? null, isAuthenticated], (op) => op && { ...op, ...change });
  };
  return { ...query, data: query.data as OperatorProfile | undefined, followed };
};

/** Approved stops of the public search form. */
export const usePublicStops = () => {
  const scope = useQueryScope();
  return useQuery({ queryKey: [scope, 'public-stops'], queryFn: () => mobilityService.publicStops() });
};

const NO_VEHICLES: Vehicle[] = [];
const VEHICLE_OPTIONS = 'vehicle-options';

/** Vehicles to choose from in a form or filter (id and plate). Not for status or availability. */
export const useVehicleOptions = (): Vehicle[] => {
  const scope = useQueryScope();
  const { data } = useQuery({
    queryKey: [scope, VEHICLE_OPTIONS],
    queryFn: async () => (await vehicleService.getVehicles({ limit: 500 })).items,
  });
  return data ?? NO_VEHICLES;
};

/** Call after adding or changing a vehicle, also when the answer was an error: it may have been saved. */
export const useVehiclesChanged = () => {
  const scope = useQueryScope();
  const client = useQueryClient();
  return useCallback(() => { void client.invalidateQueries({ queryKey: [scope, VEHICLE_OPTIONS] }); }, [client, scope]);
};
