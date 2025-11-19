import { Link, Outlet, useNavigate } from 'react-router-dom';
import { signOut } from 'aws-amplify/auth';
import { Button } from '@/components/ui/button';

export default function AppLayout() {
  const navigate = useNavigate();

  const handleSignOut = async () => {
    try {
      await signOut();
      navigate('/');
    } catch (error) {
      console.error('Error signing out:', error);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b shadow-sm">
        <div className="container mx-auto px-4">
          <div className="flex items-center justify-between h-16">
            {/* Logo */}
            <Link to="/" className="text-xl font-bold text-blue-600">
              Nova MME
            </Link>

            {/* Navigation */}
            <nav className="flex items-center gap-6">
              <Link
                to="/gallery"
                className="text-gray-700 hover:text-blue-600 font-medium"
              >
                Gallery
              </Link>
              <Link
                to="/upload"
                className="text-gray-700 hover:text-blue-600 font-medium"
              >
                Upload
              </Link>
              <Link
                to="/search"
                className="text-gray-700 hover:text-blue-600 font-medium"
              >
                Search
              </Link>
              <Button onClick={handleSignOut} variant="outline" size="sm">
                Sign Out
              </Button>
            </nav>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="min-h-[calc(100vh-4rem)]">
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="bg-white border-t py-6 mt-12">
        <div className="container mx-auto px-4 text-center text-gray-600 text-sm">
          <p>Nova Multimodal Embedding Playground</p>
          <p className="mt-1">
            Powered by Amazon Bedrock • Built with React + AWS CDK
          </p>
        </div>
      </footer>
    </div>
  );
}
