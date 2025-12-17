import { useState, useRef } from 'react';
import { useSearch } from '@/hooks/useSearch';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { DocumentPreview } from '@/components/DocumentPreview';
import { AudioPreview } from '@/components/AudioPreview';
import { VideoCard } from '@/components/VideoCard';
import {
  SearchIcon,
  ImageIcon,
  FileTextIcon,
  MusicIcon,
  VideoIcon,
  SparklesIcon,
  ExternalLinkIcon,
  FilterIcon,
  CalendarIcon,
  HardDriveIcon,
  TagIcon,
  UploadIcon,
  XIcon
} from 'lucide-react';
import type { AssetType, QueryType, AssetMetadata } from '@/lib/types';

function SearchResultCard({ asset }: { asset: AssetMetadata }) {
  // For video assets, use the specialized VideoCard component with similarity display and horizontal layout
  if (asset.assetType === 'video') {
    return <VideoCard video={asset} showSimilarity={true} layout="horizontal" />;
  }

  // For other asset types, use the existing card layout
  const score = asset.similarityScore || 0;
  const scorePercent = (score * 100).toFixed(1);

  // Check if this is a PDF page (has parentAssetId and parentDocument)
  const isPDFPage = asset.assetType === 'document' && asset.parentAssetId && asset.parentDocument;

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatDate = (timestamp: number) => {
    return new Date(timestamp * 1000).toLocaleDateString();
  };

  const getTypeIcon = () => {
    switch (asset.assetType) {
      case 'image':
        return <ImageIcon className="w-4 h-4 text-purple-600" />;
      case 'document':
        return <FileTextIcon className="w-4 h-4 text-blue-600" />;
      case 'audio':
        return <MusicIcon className="w-4 h-4 text-green-600" />;
      default:
        return null;
    }
  };

  const getScoreColor = () => {
    if (score >= 0.8) return 'bg-green-100 text-green-800 border-green-200';
    if (score >= 0.6) return 'bg-blue-100 text-blue-800 border-blue-200';
    if (score >= 0.4) return 'bg-yellow-100 text-yellow-800 border-yellow-200';
    return 'bg-gray-100 text-gray-800 border-gray-200';
  };

  return (
    <Card className="hover:shadow-xl transition-all duration-300 hover:scale-[1.02] border-2 flex flex-col">
      <CardContent className="p-4 flex flex-col flex-1">
        {/* Preview based on asset type */}
        {asset.assetType === 'image' && asset.presignedUrl ? (
          <div className="relative mb-3 mt-2 rounded-lg overflow-hidden group bg-gray-100 h-48 flex items-center justify-center">
            <img
              src={asset.presignedUrl}
              alt={asset.fileName}
              className="w-full h-full object-contain transition-transform group-hover:scale-105"
              loading="lazy"
            />
            <div className="absolute inset-0 bg-black/0 group-hover:bg-black/20 transition-opacity pointer-events-none" />
          </div>
        ) : isPDFPage && asset.thumbnailPresignedUrl ? (
          // PDF Page: Show thumbnail with page number badge
          <div className="relative mb-3 mt-2 rounded-lg overflow-hidden group bg-gray-100 h-48 flex items-center justify-center">
            <img
              src={asset.thumbnailPresignedUrl}
              alt={`Page ${asset.pageNumber} of ${asset.parentDocument?.fileName}`}
              className="w-full h-full object-contain transition-transform group-hover:scale-105"
              loading="lazy"
            />
            <div className="absolute top-2 right-2 bg-blue-600 text-white px-3 py-1 rounded-full text-xs font-semibold shadow-lg">
              Page {asset.pageNumber}
            </div>
            <div className="absolute inset-0 bg-black/0 group-hover:bg-black/20 transition-opacity pointer-events-none" />
          </div>
        ) : asset.assetType === 'document' && asset.presignedUrl ? (
          <DocumentPreview fileName={asset.fileName} presignedUrl={asset.presignedUrl} />
        ) : asset.assetType === 'audio' && asset.presignedUrl ? (
          <AudioPreview fileName={asset.fileName} presignedUrl={asset.presignedUrl} />
        ) : (
          <div className="w-full h-48 bg-gradient-to-br from-gray-100 to-gray-200 rounded-lg mb-3 mt-2 flex items-center justify-center">
            <div className="w-16 h-16 opacity-30">
              {getTypeIcon()}
            </div>
          </div>
        )}

        <div className="flex-1 flex flex-col">
          {/* Score Badge and Title */}
          <div className="flex justify-between items-start mb-3">
            <div className="flex-1 min-w-0">
              {isPDFPage ? (
                <>
                  <h3 className="font-semibold truncate text-gray-900">
                    {asset.parentDocument?.fileName}
                  </h3>
                  <p className="text-sm text-blue-600 font-medium">
                    Page {asset.pageNumber} {asset.parentDocument?.pageCount && `of ${asset.parentDocument.pageCount}`}
                  </p>
                </>
              ) : (
                <h3 className="font-semibold truncate text-gray-900">{asset.fileName}</h3>
              )}
            </div>
            <div className={`ml-2 px-2 py-1 text-xs rounded-full border font-semibold flex items-center gap-1 shrink-0 ${getScoreColor()}`}>
              {scorePercent}%
            </div>
          </div>

          {/* Metadata */}
          <div className="space-y-2 mb-4 text-sm flex-1">
            <div className="flex items-center gap-2 text-gray-600">
              {getTypeIcon()}
              <span className="capitalize">{isPDFPage ? 'PDF Page' : asset.assetType}</span>
            </div>
            <div className="flex items-center gap-2 text-gray-600">
              <TagIcon className="w-4 h-4" />
              <span className="truncate">{asset.category}</span>
            </div>
            {!isPDFPage && (
              <>
                <div className="flex items-center gap-2 text-gray-600">
                  <HardDriveIcon className="w-4 h-4" />
                  <span>{formatSize(asset.fileSize)}</span>
                </div>
                <div className="flex items-center gap-2 text-gray-600">
                  <CalendarIcon className="w-4 h-4" />
                  <span>{formatDate(asset.uploadTimestamp)}</span>
                </div>
              </>
            )}
            {isPDFPage && asset.parentDocument?.presignedUrl && (
              <a
                href={asset.parentDocument.presignedUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-2 text-blue-600 hover:text-blue-800 transition-colors"
              >
                <ExternalLinkIcon className="w-4 h-4" />
                View Original PDF
              </a>
            )}
          </div>

          {/* View Button */}
          <div>
            {asset.presignedUrl && (
              <a
                href={asset.presignedUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="block"
              >
                <Button size="sm" className="w-full bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700">
                  <ExternalLinkIcon className="w-4 h-4 mr-2" />
                  {isPDFPage ? 'View This Page' : 'View Asset'}
                </Button>
              </a>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export default function SearchPage() {
  const [queryText, setQueryText] = useState('');
  const [queryType, setQueryType] = useState<QueryType>('text');
  const [targetTypes, setTargetTypes] = useState<AssetType[]>([]);
  const [queryFile, setQueryFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const searchMutation = useSearch();

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    // Validate input
    if (queryType === 'text' && !queryText.trim()) {
      return;
    }
    if (queryType !== 'text' && !queryFile) {
      return;
    }

    searchMutation.mutate({
      query: queryType === 'text' ? queryText : '',
      queryType,
      targetTypes: targetTypes.length > 0 ? targetTypes : null,
      topK: 20,
      queryFile: queryFile || undefined,
    });
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setQueryFile(file);
      // Automatically set query type based on file type
      const mimeType = file.type;
      const fileName = file.name.toLowerCase();

      if (mimeType.startsWith('image/')) {
        setQueryType('image');
      } else if (mimeType.startsWith('audio/')) {
        setQueryType('audio');
      } else if (mimeType.startsWith('video/')) {
        setQueryType('video');
      } else if (
        mimeType.includes('pdf') ||
        mimeType.includes('document') ||
        fileName.endsWith('.pdf') ||
        fileName.endsWith('.docx') ||
        fileName.endsWith('.doc') ||
        fileName.endsWith('.txt') ||
        fileName.endsWith('.md')
      ) {
        setQueryType('document');
      }
    }
  };

  const handleRemoveFile = () => {
    setQueryFile(null);
    setQueryType('text');
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const toggleTargetType = (type: AssetType) => {
    setTargetTypes((prev) =>
      prev.includes(type)
        ? prev.filter((t) => t !== type)
        : [...prev, type]
    );
  };

  const results = searchMutation.data?.results;

  // Helper function to filter and sort results
  const filterAndSortResults = (assets: AssetMetadata[]) =>
    assets
      .filter(asset => (asset.similarityScore || 0) >= 0.1)
      .sort((a, b) => (b.similarityScore || 0) - (a.similarityScore || 0));

  // Organize results by type and filter out results with score < 10%
  const resultsByType = results ? {
    image: filterAndSortResults(results.image || []),
    document: filterAndSortResults(results.document || []),
    audio: filterAndSortResults(results.audio || []),
    video: filterAndSortResults(results.video || []),
  } : null;

  const allResults: AssetMetadata[] = resultsByType
    ? [
        ...resultsByType.image,
        ...resultsByType.document,
        ...resultsByType.audio,
        ...resultsByType.video,
      ]
    : [];

  const getTypeIcon = (type: AssetType) => {
    switch (type) {
      case 'image':
        return <ImageIcon className="w-5 h-5" />;
      case 'document':
        return <FileTextIcon className="w-5 h-5" />;
      case 'audio':
        return <MusicIcon className="w-5 h-5" />;
      case 'video':
        return <VideoIcon className="w-5 h-5" />;
    }
  };

  const getTypeColor = (type: AssetType) => {
    switch (type) {
      case 'image':
        return 'from-purple-600 to-pink-600';
      case 'document':
        return 'from-blue-600 to-cyan-600';
      case 'audio':
        return 'from-green-600 to-emerald-600';
      case 'video':
        return 'from-red-600 to-orange-600';
    }
  };

  return (
    <div className="container mx-auto px-4 py-8 max-w-7xl">
      <div className="mb-8 text-center">
        <h1 className="text-4xl font-bold mb-3 bg-gradient-to-r from-green-600 to-blue-600 bg-clip-text text-transparent">
          Semantic Search
        </h1>
        <p className="text-gray-600 text-lg">
          Search across all assets using AI-powered similarity
        </p>
      </div>

      {/* Search Form */}
      <Card className="mb-8 border-2 shadow-lg">
        <CardHeader className="bg-gradient-to-r from-green-50 to-blue-50">
          <CardTitle className="flex items-center gap-2 text-xl">
            <SparklesIcon className="w-6 h-6 text-green-600" />
            Search Query
          </CardTitle>
        </CardHeader>
        <CardContent className="pt-6">
          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Search Mode Selection */}
            <div>
              <label className="block text-sm font-medium mb-3 flex items-center gap-2">
                <SparklesIcon className="w-4 h-4 text-gray-600" />
                Search Mode
              </label>
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => {
                    setQueryType('text');
                    handleRemoveFile();
                  }}
                  className={`px-4 py-3 rounded-lg border-2 flex items-center gap-2 justify-center transition-all font-medium ${
                    queryType === 'text'
                      ? 'bg-gradient-to-r from-green-600 to-blue-600 text-white border-green-600 shadow-lg'
                      : 'bg-white border-gray-300 hover:bg-gray-50 hover:border-green-300'
                  }`}
                >
                  <SearchIcon className="w-5 h-5" />
                  <span>Text Search</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (queryType === 'text') {
                      setQueryType('image'); // Set a default non-text type to show file upload UI
                    }
                    fileInputRef.current?.click();
                  }}
                  className={`px-4 py-3 rounded-lg border-2 flex items-center gap-2 justify-center transition-all font-medium ${
                    queryType !== 'text'
                      ? 'bg-gradient-to-r from-green-600 to-blue-600 text-white border-green-600 shadow-lg'
                      : 'bg-white border-gray-300 hover:bg-gray-50 hover:border-green-300'
                  }`}
                >
                  <UploadIcon className="w-5 h-5" />
                  <span>File Search</span>
                </button>
              </div>
            </div>

            {/* Text Query */}
            {queryType === 'text' && (
              <div>
                <label htmlFor="query" className="block text-sm font-medium mb-2 flex items-center gap-2">
                  <SearchIcon className="w-4 h-4 text-gray-600" />
                  What are you looking for?
                </label>
                <div className="relative">
                  <textarea
                    id="query"
                    value={queryText}
                    onChange={(e) => setQueryText(e.target.value)}
                    placeholder="Describe what you're looking for... (e.g., 'sunset over mountains', 'financial report', 'jazz music')"
                    rows={4}
                    className="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-transparent text-lg"
                    required
                  />
                </div>
              </div>
            )}

            {/* File Upload */}
            {queryType !== 'text' && (
              <div>
                <label className="block text-sm font-medium mb-2 flex items-center gap-2">
                  <UploadIcon className="w-4 h-4 text-gray-600" />
                  Upload a file to search
                </label>
                <input
                  ref={fileInputRef}
                  type="file"
                  onChange={handleFileSelect}
                  accept="image/*,audio/*,video/*,.pdf,.docx,.doc,.txt,.md"
                  className="hidden"
                />
                {!queryFile ? (
                  <div
                    onClick={() => fileInputRef.current?.click()}
                    className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center cursor-pointer hover:border-green-500 hover:bg-gray-50 transition-all"
                  >
                    <UploadIcon className="w-12 h-12 mx-auto mb-3 text-gray-400" />
                    <p className="text-sm text-gray-600 mb-1">
                      Click to upload or drag and drop
                    </p>
                    <p className="text-xs text-gray-500">
                      Images, Documents (PDF, DOCX, TXT, MD), Audio, or Video files
                    </p>
                  </div>
                ) : (
                  <div className="border-2 border-green-500 rounded-lg p-4 bg-green-50">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        {queryType === 'image' && <ImageIcon className="w-8 h-8 text-purple-600" />}
                        {queryType === 'document' && <FileTextIcon className="w-8 h-8 text-blue-600" />}
                        {queryType === 'audio' && <MusicIcon className="w-8 h-8 text-green-600" />}
                        {queryType === 'video' && <VideoIcon className="w-8 h-8 text-red-600" />}
                        <div>
                          <p className="font-medium text-gray-900">{queryFile.name}</p>
                          <p className="text-sm text-gray-600">
                            {formatFileSize(queryFile.size)} • {queryType}
                          </p>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={handleRemoveFile}
                        className="p-2 hover:bg-red-100 rounded-full transition-colors"
                      >
                        <XIcon className="w-5 h-5 text-red-600" />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Target Types */}
            <div>
              <label className="block text-sm font-medium mb-3 flex items-center gap-2">
                <FilterIcon className="w-4 h-4 text-gray-600" />
                Filter by Asset Type (optional)
              </label>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                {(['image', 'document', 'audio', 'video'] as AssetType[]).map((type) => (
                  <button
                    key={type}
                    type="button"
                    onClick={() => toggleTargetType(type)}
                    className={`px-4 py-3 rounded-lg border-2 flex items-center gap-2 justify-center transition-all font-medium ${
                      targetTypes.includes(type)
                        ? 'bg-gradient-to-r from-green-600 to-blue-600 text-white border-green-600 shadow-lg'
                        : 'bg-white border-gray-300 hover:bg-gray-50 hover:border-green-300'
                    }`}
                  >
                    {getTypeIcon(type)}
                    <span>{type.charAt(0).toUpperCase() + type.slice(1)}</span>
                  </button>
                ))}
              </div>
              {targetTypes.length > 0 && (
                <p className="mt-2 text-sm text-gray-600">
                  Searching in: {targetTypes.map(t => t.charAt(0).toUpperCase() + t.slice(1)).join(', ')}
                </p>
              )}
            </div>

            {/* Submit Button */}
            <Button
              type="submit"
              disabled={searchMutation.isPending}
              className="w-full bg-gradient-to-r from-green-600 to-blue-600 hover:from-green-700 hover:to-blue-700 text-lg py-6"
            >
              {searchMutation.isPending ? (
                <>
                  <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white mr-2" />
                  Searching...
                </>
              ) : (
                <>
                  <SearchIcon className="w-5 h-5 mr-2" />
                  Search Assets
                </>
              )}
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Search Results */}
      {searchMutation.isError && (
        <Card className="border-2 border-red-200 bg-red-50">
          <CardContent className="p-6">
            <div className="flex items-center gap-3 text-red-600">
              <div className="w-10 h-10 bg-red-100 rounded-full flex items-center justify-center">
                <span className="text-xl">⚠</span>
              </div>
              <div>
                <p className="font-semibold">Search Failed</p>
                <p className="text-sm">{(searchMutation.error as Error).message}</p>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {searchMutation.isSuccess && (
        <div>
          <div className="mb-6 flex items-center justify-between">
            <div>
              <h2 className="text-2xl font-bold flex items-center gap-2">
                <SearchIcon className="w-6 h-6 text-green-600" />
                Search Results
                <span className="ml-2 px-3 py-1 bg-green-100 text-green-800 rounded-full text-lg">
                  {allResults.length}
                </span>
              </h2>
              {targetTypes.length > 0 && (
                <p className="text-gray-600 mt-1">
                  Filtered by: {targetTypes.map(t => t.charAt(0).toUpperCase() + t.slice(1)).join(', ')}
                </p>
              )}
            </div>
          </div>

          {allResults.length === 0 && (
            <Card className="border-2 border-dashed">
              <CardContent className="pt-12 pb-12 px-12 text-center">
                <div className="w-16 h-16 bg-gray-100 rounded-full flex items-center justify-center mx-auto mb-4">
                  <SearchIcon className="w-8 h-8 text-gray-400" />
                </div>
                <h3 className="text-xl font-semibold mb-2">No Results Found</h3>
                <p className="text-gray-600 mb-4">
                  Try a different query or upload some assets first.
                </p>
                <Button variant="outline" onClick={() => setQueryText('')}>
                  Clear Search
                </Button>
              </CardContent>
            </Card>
          )}

          {allResults.length > 0 && resultsByType && (
            <div className="space-y-10">
              {/* Images Section */}
              {resultsByType.image.length > 0 && (
                <Card className="border-2 border-purple-200 bg-gradient-to-br from-purple-50/50 to-pink-50/50 shadow-lg">
                  <CardHeader className="pb-4">
                    <div className="flex items-center gap-3">
                      <div className={`p-3 rounded-xl bg-gradient-to-r ${getTypeColor('image')} text-white shadow-md`}>
                        <ImageIcon className="w-6 h-6" />
                      </div>
                      <div className="flex-1">
                        <h3 className="text-2xl font-bold text-gray-900">Images</h3>
                        <p className="text-sm text-gray-600 mt-0.5">Image search results</p>
                      </div>
                      <span className="px-4 py-2 bg-purple-600 text-white rounded-full text-base font-bold shadow-md">
                        {resultsByType.image.length}
                      </span>
                    </div>
                  </CardHeader>
                  <CardContent className="pt-0">
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                      {resultsByType.image.map((asset) => (
                        <SearchResultCard key={asset.assetId} asset={asset} />
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}

              {/* Documents Section */}
              {resultsByType.document.length > 0 && (
                <Card className="border-2 border-blue-200 bg-gradient-to-br from-blue-50/50 to-cyan-50/50 shadow-lg">
                  <CardHeader className="pb-4">
                    <div className="flex items-center gap-3">
                      <div className={`p-3 rounded-xl bg-gradient-to-r ${getTypeColor('document')} text-white shadow-md`}>
                        <FileTextIcon className="w-6 h-6" />
                      </div>
                      <div className="flex-1">
                        <h3 className="text-2xl font-bold text-gray-900">Documents</h3>
                        <p className="text-sm text-gray-600 mt-0.5">Document search results</p>
                      </div>
                      <span className="px-4 py-2 bg-blue-600 text-white rounded-full text-base font-bold shadow-md">
                        {resultsByType.document.length}
                      </span>
                    </div>
                  </CardHeader>
                  <CardContent className="pt-0">
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                      {resultsByType.document.map((asset) => (
                        <SearchResultCard key={asset.assetId} asset={asset} />
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}

              {/* Audio Section */}
              {resultsByType.audio.length > 0 && (
                <Card className="border-2 border-green-200 bg-gradient-to-br from-green-50/50 to-emerald-50/50 shadow-lg">
                  <CardHeader className="pb-4">
                    <div className="flex items-center gap-3">
                      <div className={`p-3 rounded-xl bg-gradient-to-r ${getTypeColor('audio')} text-white shadow-md`}>
                        <MusicIcon className="w-6 h-6" />
                      </div>
                      <div className="flex-1">
                        <h3 className="text-2xl font-bold text-gray-900">Audio</h3>
                        <p className="text-sm text-gray-600 mt-0.5">Audio search results</p>
                      </div>
                      <span className="px-4 py-2 bg-green-600 text-white rounded-full text-base font-bold shadow-md">
                        {resultsByType.audio.length}
                      </span>
                    </div>
                  </CardHeader>
                  <CardContent className="pt-0">
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
                      {resultsByType.audio.map((asset) => (
                        <SearchResultCard key={asset.assetId} asset={asset} />
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}

              {/* Video Section */}
              {resultsByType.video.length > 0 && (
                <Card className="border-2 border-red-200 bg-gradient-to-br from-red-50/50 to-orange-50/50 shadow-lg">
                  <CardHeader className="pb-4">
                    <div className="flex items-center gap-3">
                      <div className={`p-3 rounded-xl bg-gradient-to-r ${getTypeColor('video')} text-white shadow-md`}>
                        <VideoIcon className="w-6 h-6" />
                      </div>
                      <div className="flex-1">
                        <h3 className="text-2xl font-bold text-gray-900">Videos</h3>
                        <p className="text-sm text-gray-600 mt-0.5">Video search results</p>
                      </div>
                      <span className="px-4 py-2 bg-red-600 text-white rounded-full text-base font-bold shadow-md">
                        {resultsByType.video.length}
                      </span>
                    </div>
                  </CardHeader>
                  <CardContent className="pt-0">
                    <div className="space-y-4">
                      {resultsByType.video.map((asset) => (
                        <SearchResultCard key={asset.assetId} asset={asset} />
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
