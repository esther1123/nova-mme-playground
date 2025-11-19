/**
 * React Query hooks for asset upload
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/lib/api';
import type { UploadRequest } from '@/lib/types';

export function useUpload() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (request: UploadRequest) => apiClient.uploadAssets(request),
    onSuccess: () => {
      // Invalidate asset queries to refetch
      queryClient.invalidateQueries({ queryKey: ['assets'] });
    },
  });
}
