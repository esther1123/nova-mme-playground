/**
 * React Query hooks for asset listing
 */

import { useInfiniteQuery } from '@tanstack/react-query';
import { apiClient } from '@/lib/api';
import type { AssetType } from '@/lib/types';

export function useAssets(assetType: AssetType, limit = 10) {
  return useInfiniteQuery({
    queryKey: ['assets', assetType, limit],
    queryFn: ({ pageParam }) =>
      apiClient.listAssets(assetType, pageParam, limit),
    getNextPageParam: (lastPage) => lastPage.lastKey || undefined,
    initialPageParam: undefined as string | undefined,
    staleTime: 1000 * 60 * 5, // 5 minutes
  });
}
