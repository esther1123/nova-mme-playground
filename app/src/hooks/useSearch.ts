/**
 * React Query hooks for asset search
 */

import { useMutation } from '@tanstack/react-query';
import { apiClient } from '@/lib/api';
import type { SearchRequest } from '@/lib/types';

export function useSearch() {
  return useMutation({
    mutationFn: (request: SearchRequest) => apiClient.searchAssets(request),
  });
}
