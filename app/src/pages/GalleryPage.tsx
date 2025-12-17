import { useState } from 'react';
import { useAssets } from '@/hooks/useAssets';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { DocumentPreview } from '@/components/DocumentPreview';
import { AudioPreview } from '@/components/AudioPreview';
import { VideoCard } from '@/components/VideoCard';
import {
  ImageIcon,
  FileTextIcon,
  MusicIcon,
  VideoIcon,
  ExternalLinkIcon,
  CalendarIcon,
  HardDriveIcon,
  TagIcon,
  UploadIcon,
  LoaderIcon
} from 'lucide-react';
import type { AssetType, AssetMetadata } from '@/lib/types';

const assetTypes: AssetType[] = ['image', 'document', 'audio', 'video'];

function AssetCard({ asset }: { asset: AssetMetadata }) {
  // For video assets, use the specialized VideoCard component
  if (asset.assetType === 'video') {
    return <VideoCard video={asset} showSimilarity={false} />;
  }

  // Check if this is a PDF with thumbnail (first page thumbnail)
  const isPDF = asset.assetType === 'document' && asset.thumbnailPresignedUrl;

  // For other asset types, use the existing card layout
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

  return (
    <Card className="hover:shadow-xl transition-all duration-300 hover:scale-[1.02] border-2 flex flex-col">
      <CardContent className="p-4 flex flex-col flex-1">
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
        ) : isPDF ? (
          // PDF: Show first page thumbnail
          <div className="relative mb-3 mt-2 rounded-lg overflow-hidden group bg-gray-100 h-48 flex items-center justify-center">
            <img
              src={asset.thumbnailPresignedUrl}
              alt={`${asset.fileName} - Page 1`}
              className="w-full h-full object-contain transition-transform group-hover:scale-105"
              loading="lazy"
            />
            {asset.details?.pageCount && asset.details.pageCount > 1 && (
              <div className="absolute top-2 right-2 bg-blue-600 text-white px-2 py-1 rounded text-xs font-semibold shadow-lg">
                {asset.details.pageCount} pages
              </div>
            )}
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
          <h3 className="font-semibold truncate mb-3 text-gray-900">{asset.fileName}</h3>

          <div className="space-y-2 mb-4 text-sm flex-1">
            <div className="flex items-center gap-2 text-gray-600">
              {getTypeIcon()}
              <span className="capitalize">{asset.assetType}</span>
            </div>
            <div className="flex items-center gap-2 text-gray-600">
              <TagIcon className="w-4 h-4" />
              <span className="truncate">{asset.category}</span>
            </div>
            <div className="flex items-center gap-2 text-gray-600">
              <HardDriveIcon className="w-4 h-4" />
              <span>{formatSize(asset.fileSize)}</span>
            </div>
            <div className="flex items-center gap-2 text-gray-600">
              <CalendarIcon className="w-4 h-4" />
              <span>{formatDate(asset.uploadTimestamp)}</span>
            </div>
          </div>

          {asset.presignedUrl && (
            <a
              href={asset.presignedUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="block"
            >
              <Button size="sm" className="w-full bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700">
                <ExternalLinkIcon className="w-4 h-4 mr-2" />
                View Asset
              </Button>
            </a>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

export default function GalleryPage() {
  const [selectedType, setSelectedType] = useState<AssetType>('image');

  const {
    data,
    isLoading,
    isError,
    error,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
  } = useAssets(selectedType);

  // Get counts for each asset type
  const imageQuery = useAssets('image', 1);
  const documentQuery = useAssets('document', 1);
  const audioQuery = useAssets('audio', 1);
  const videoQuery = useAssets('video', 1);

  const assetCounts: Record<AssetType, number> = {
    image: imageQuery.data?.pages[0]?.totalCount ?? 0,
    document: documentQuery.data?.pages[0]?.totalCount ?? 0,
    audio: audioQuery.data?.pages[0]?.totalCount ?? 0,
    video: videoQuery.data?.pages[0]?.totalCount ?? 0,
  };

  const allAssets = data?.pages.flatMap((page) => page.assets) || [];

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

  return (
    <div className="container mx-auto px-4 py-8 max-w-7xl">
      <div className="mb-8 text-center">
        <h1 className="text-4xl font-bold mb-3 bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
          Asset Gallery
        </h1>
        <p className="text-gray-600 text-lg">
          Browse and manage your multimodal assets
        </p>
      </div>

      {/* Type Tabs */}
      <div className="flex flex-wrap gap-3 mb-8 justify-center">
        {assetTypes.map((type) => (
          <button
            key={type}
            onClick={() => setSelectedType(type)}
            className={`px-6 py-3 rounded-lg font-medium transition-all flex items-center gap-2 border-2 ${
              selectedType === type
                ? 'bg-gradient-to-r from-blue-600 to-purple-600 text-white border-blue-600 shadow-lg scale-105'
                : 'bg-white border-gray-300 hover:bg-gray-50 hover:border-blue-300'
            }`}
          >
            {getTypeIcon(type)}
            <span>{type.charAt(0).toUpperCase() + type.slice(1)}s</span>
            {assetCounts[type] > 0 && (
              <span className={`ml-1 px-2 py-0.5 rounded-full text-xs ${
                selectedType === type
                  ? 'bg-white/20'
                  : 'bg-gray-100'
              }`}>
                {assetCounts[type]}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Assets Grid */}
      {isLoading && (
        <div className="text-center py-20">
          <LoaderIcon className="w-12 h-12 animate-spin text-blue-600 mx-auto mb-4" />
          <p className="text-gray-600 text-lg">Loading assets...</p>
        </div>
      )}

      {isError && (
        <div className="text-center py-12">
          <Card className="max-w-md mx-auto border-2 border-red-200 bg-red-50">
            <CardContent className="p-8">
              <div className="w-12 h-12 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
                <span className="text-2xl">⚠️</span>
              </div>
              <p className="text-red-600 font-semibold mb-2 text-lg">Failed to load assets</p>
              <p className="text-sm text-gray-600">{error?.message}</p>
            </CardContent>
          </Card>
        </div>
      )}

      {!isLoading && !isError && allAssets.length === 0 && (
        <div className="text-center py-12">
          <Card className="max-w-lg mx-auto border-2 border-dashed">
            <CardContent className="pt-12 pb-12 px-12">
              <div className="w-20 h-20 bg-gradient-to-br from-blue-100 to-purple-100 rounded-full flex items-center justify-center mx-auto mb-6">
                {getTypeIcon(selectedType) && (
                  <div className="text-blue-600">
                    {selectedType === 'image' && <ImageIcon className="w-10 h-10" />}
                    {selectedType === 'document' && <FileTextIcon className="w-10 h-10" />}
                    {selectedType === 'audio' && <MusicIcon className="w-10 h-10" />}
                    {selectedType === 'video' && <VideoIcon className="w-10 h-10" />}
                  </div>
                )}
              </div>
              <h3 className="text-xl font-semibold mb-3">No {selectedType}s found</h3>
              <p className="text-gray-600 mb-6">
                Upload some assets to get started!
              </p>
              <a href="/upload">
                <Button className="bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700">
                  <UploadIcon className="w-4 h-4 mr-2" />
                  Upload Assets
                </Button>
              </a>
            </CardContent>
          </Card>
        </div>
      )}

      {!isLoading && !isError && allAssets.length > 0 && (
        <>
          <div className="mb-4 flex items-center justify-between">
            <p className="text-gray-600">
              Showing <span className="font-semibold text-gray-900">{allAssets.length}</span> {selectedType}(s)
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6 mb-8">
            {allAssets.map((asset) => (
              <AssetCard key={asset.assetId} asset={asset} />
            ))}
          </div>

          {/* Load More Button */}
          {hasNextPage && (
            <div className="text-center">
              <Button
                onClick={() => fetchNextPage()}
                disabled={isFetchingNextPage}
                size="lg"
                variant="outline"
                className="border-2"
              >
                {isFetchingNextPage ? (
                  <>
                    <LoaderIcon className="w-4 h-4 mr-2 animate-spin" />
                    Loading...
                  </>
                ) : (
                  'Load More'
                )}
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
