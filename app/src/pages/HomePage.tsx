import { Link } from 'react-router-dom';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import {
  ImageIcon,
  UploadIcon,
  SearchIcon,
  FileTextIcon,
  MusicIcon,
  VideoIcon,
  SparklesIcon,
  LayersIcon
} from 'lucide-react';
import ArchitectureServiceAmazonBedrock from 'aws-react-icons/lib/icons/ArchitectureServiceAmazonBedrock';
import ArchitectureServiceAWSLambda from 'aws-react-icons/lib/icons/ArchitectureServiceAWSLambda';
import ArchitectureServiceAmazonSimpleStorageService from 'aws-react-icons/lib/icons/ArchitectureServiceAmazonSimpleStorageService';
import ArchitectureServiceAmazonDynamoDB from 'aws-react-icons/lib/icons/ArchitectureServiceAmazonDynamoDB';

export default function HomePage() {
  return (
    <div className="container mx-auto px-4 py-8">
      <div className="max-w-6xl mx-auto">
        {/* Hero Section */}
        <div className="text-center mb-16">
          <div className="inline-flex items-center gap-2 px-4 py-2 bg-blue-50 text-blue-700 rounded-full text-sm font-medium mb-6">
            <SparklesIcon className="w-4 h-4" />
            <span>Powered by Amazon Nova Embedding</span>
          </div>
          <h1 className="text-5xl font-bold mb-6 bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
            Nova Multimodal Embedding Playground
          </h1>
          <p className="text-xl text-gray-600 mb-8 max-w-3xl mx-auto">
            Semantic search across documents, images, audio, and video using advanced AI embeddings.
            Search by meaning, not just keywords.
          </p>
        </div>

        {/* Feature Cards */}
        <div className="grid md:grid-cols-3 gap-8 mb-16">
          <Card className="hover:shadow-xl transition-shadow duration-300 border-2 hover:border-blue-200">
            <CardHeader>
              <div className="w-12 h-12 bg-gradient-to-br from-blue-500 to-blue-600 rounded-lg flex items-center justify-center mb-4">
                <ImageIcon className="w-6 h-6 text-white" />
              </div>
              <CardTitle className="text-xl">Asset Gallery</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-gray-600 mb-6 min-h-[60px]">
                Browse and manage your multimodal assets organized by type with beautiful previews
              </p>
              <Link to="/gallery">
                <Button className="w-full bg-gradient-to-r from-blue-600 to-blue-700 hover:from-blue-700 hover:to-blue-800">
                  <ImageIcon className="w-4 h-4 mr-2" />
                  View Gallery
                </Button>
              </Link>
            </CardContent>
          </Card>

          <Card className="hover:shadow-xl transition-shadow duration-300 border-2 hover:border-purple-200">
            <CardHeader>
              <div className="w-12 h-12 bg-gradient-to-br from-purple-500 to-purple-600 rounded-lg flex items-center justify-center mb-4">
                <UploadIcon className="w-6 h-6 text-white" />
              </div>
              <CardTitle className="text-xl">Upload Assets</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-gray-600 mb-6 min-h-[60px]">
                Upload documents, images, audio, or video files with automatic embedding generation
              </p>
              <Link to="/upload">
                <Button className="w-full bg-gradient-to-r from-purple-600 to-purple-700 hover:from-purple-700 hover:to-purple-800">
                  <UploadIcon className="w-4 h-4 mr-2" />
                  Upload Files
                </Button>
              </Link>
            </CardContent>
          </Card>

          <Card className="hover:shadow-xl transition-shadow duration-300 border-2 hover:border-green-200">
            <CardHeader>
              <div className="w-12 h-12 bg-gradient-to-br from-green-500 to-green-600 rounded-lg flex items-center justify-center mb-4">
                <SearchIcon className="w-6 h-6 text-white" />
              </div>
              <CardTitle className="text-xl">Semantic Search</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-gray-600 mb-6 min-h-[60px]">
                Search across all assets using text or media queries with AI-powered similarity
              </p>
              <Link to="/search">
                <Button className="w-full bg-gradient-to-r from-green-600 to-green-700 hover:from-green-700 hover:to-green-800">
                  <SearchIcon className="w-4 h-4 mr-2" />
                  Search Assets
                </Button>
              </Link>
            </CardContent>
          </Card>
        </div>

        {/* Features Grid */}
        <div className="grid md:grid-cols-2 gap-6 mb-12">
          <Card className="bg-gradient-to-br from-blue-50 to-white">
            <CardHeader>
              <CardTitle className="flex items-center gap-3">
                <div className="w-10 h-10 bg-blue-600 rounded-lg flex items-center justify-center">
                  <LayersIcon className="w-5 h-5 text-white" />
                </div>
                Multimodal Support
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-4">
                <div className="flex items-center gap-3 p-3 bg-white rounded-lg shadow-sm">
                  <FileTextIcon className="w-5 h-5 text-blue-600" />
                  <span className="font-medium">Documents</span>
                </div>
                <div className="flex items-center gap-3 p-3 bg-white rounded-lg shadow-sm">
                  <ImageIcon className="w-5 h-5 text-purple-600" />
                  <span className="font-medium">Images</span>
                </div>
                <div className="flex items-center gap-3 p-3 bg-white rounded-lg shadow-sm">
                  <MusicIcon className="w-5 h-5 text-green-600" />
                  <span className="font-medium">Audio</span>
                </div>
                <div className="flex items-center gap-3 p-3 bg-white rounded-lg shadow-sm">
                  <VideoIcon className="w-5 h-5 text-red-600" />
                  <span className="font-medium">Video</span>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card className="bg-gradient-to-br from-purple-50 to-white">
            <CardHeader>
              <CardTitle className="flex items-center gap-3">
                <div className="w-10 h-10 bg-purple-600 rounded-lg flex items-center justify-center">
                  <SparklesIcon className="w-5 h-5 text-white" />
                </div>
                Key Features
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="space-y-3">
                <li className="flex items-start gap-3">
                  <div className="w-6 h-6 bg-green-100 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
                    <span className="text-green-600 text-sm">✓</span>
                  </div>
                  <span><strong>Semantic Search:</strong> Find assets by meaning, not keywords</span>
                </li>
                <li className="flex items-start gap-3">
                  <div className="w-6 h-6 bg-green-100 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
                    <span className="text-green-600 text-sm">✓</span>
                  </div>
                  <span><strong>Cross-Modal:</strong> Search images with text, or vice versa</span>
                </li>
                <li className="flex items-start gap-3">
                  <div className="w-6 h-6 bg-green-100 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
                    <span className="text-green-600 text-sm">✓</span>
                  </div>
                  <span><strong>3072-dimensional</strong> vector embeddings</span>
                </li>
              </ul>
            </CardContent>
          </Card>
        </div>

        {/* Tech Stack Banner */}
        <Card className="bg-gradient-to-r from-slate-900 to-slate-800 text-white mt-8">
          <CardContent className="pt-8 pb-8">
            <div className="flex items-center justify-center gap-8 flex-wrap">
              <div className="flex items-center gap-3">
                <ArchitectureServiceAmazonBedrock size={28} className="text-white" />
                <span className="font-semibold">Amazon Bedrock</span>
              </div>
              <div className="flex items-center gap-3">
                <ArchitectureServiceAWSLambda size={28} className="text-white" />
                <span className="font-semibold">AWS Lambda</span>
              </div>
              <div className="flex items-center gap-3">
                <ArchitectureServiceAmazonSimpleStorageService size={28} className="text-white" />
                <span className="font-semibold">Amazon S3</span>
              </div>
              <div className="flex items-center gap-3">
                <ArchitectureServiceAmazonDynamoDB size={28} className="text-white" />
                <span className="font-semibold">DynamoDB</span>
              </div>
              <div className="flex items-center gap-3">
                <SparklesIcon className="w-7 h-7 text-cyan-400" />
                <span className="font-semibold">React + Vite</span>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
