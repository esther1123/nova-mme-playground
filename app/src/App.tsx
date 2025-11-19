import { useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Authenticator } from '@aws-amplify/ui-react';
import '@aws-amplify/ui-react/styles.css';

import { loadProductionConfig, getConfig } from './lib/config';
import { configureAuth } from './lib/auth';
import AppLayout from './components/layout/AppLayout';
import HomePage from './pages/HomePage';
import GalleryPage from './pages/GalleryPage';
import UploadPage from './pages/UploadPage';
import SearchPage from './pages/SearchPage';

// Create React Query client
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5, // 5 minutes
      retry: 1,
    },
  },
});

function App() {
  const [configLoaded, setConfigLoaded] = useState(false);

  useEffect(() => {
    async function initializeApp() {
      // Load production config if in prod mode
      await loadProductionConfig();

      // Configure Amplify Auth
      configureAuth();

      setConfigLoaded(true);

      // Log config for debugging (remove in production)
      const config = getConfig();
      console.log('App initialized with config:', {
        apiUrl: config.VITE_API_URL,
        region: config.VITE_REGION,
        userPoolId: config.VITE_USER_POOL_ID ? 'Set' : 'Missing',
      });
    }

    initializeApp();
  }, []);

  if (!configLoaded) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
          <p className="text-gray-600">Loading application...</p>
        </div>
      </div>
    );
  }

  return (
    <QueryClientProvider client={queryClient}>
      <Authenticator>
        {() => (
          <BrowserRouter>
            <Routes>
              <Route path="/" element={<AppLayout />}>
                <Route index element={<HomePage />} />
                <Route path="gallery" element={<GalleryPage />} />
                <Route path="upload" element={<UploadPage />} />
                <Route path="search" element={<SearchPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </BrowserRouter>
        )}
      </Authenticator>
    </QueryClientProvider>
  );
}

export default App;
