/**
 * VideoCard Component
 * Displays a video with timeline segmentation support
 * Shared between Gallery and Search pages
 */
import { useState } from 'react';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { VideoIcon, DownloadIcon, PlayIcon, TagIcon, HardDriveIcon, CalendarIcon } from 'lucide-react';
import type { AssetMetadata } from '@/lib/types';
import { Timeline } from './Timeline';
import { VideoPlayerModal } from './VideoPlayerModal';

interface VideoCardProps {
  video: AssetMetadata;
  showSimilarity?: boolean; // Show similarity scores (for Search page)
  layout?: 'grid' | 'horizontal'; // Layout style: grid (default) or horizontal (search results)
}

export function VideoCard({ video, showSimilarity = false, layout = 'grid' }: VideoCardProps) {
  const [selectedSegmentIndex, setSelectedSegmentIndex] = useState<number>(0);
  const [isPlayerOpen, setIsPlayerOpen] = useState(false);

  // Determine if this is a short video or long video with segments
  const isLongVideo = video.details?.isLongVideo || false;
  const hasSegments = video.segments && video.segments.length > 0;
  const duration = video.details?.duration || 0;

  // Helper functions for formatting
  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatDate = (timestamp: number) => {
    return new Date(timestamp * 1000).toLocaleDateString();
  };

  // Get the currently selected segment (or null for short videos)
  const selectedSegment = hasSegments ? video.segments![selectedSegmentIndex] : null;

  // For search results with segments, find the segment with highest similarity on initial load
  const [initialLoadDone, setInitialLoadDone] = useState(false);
  if (showSimilarity && hasSegments && !initialLoadDone) {
    const maxSimilaritySegment = video.segments!.reduce((max, seg, idx) =>
      (seg.similarity || 0) > (video.segments![max].similarity || 0) ? idx : max
    , 0);
    if (maxSimilaritySegment !== selectedSegmentIndex) {
      setSelectedSegmentIndex(maxSimilaritySegment);
    }
    setInitialLoadDone(true);
  }

  const handleSegmentClick = (index: number) => {
    setSelectedSegmentIndex(index);
  };

  const handleThumbnailClick = () => {
    // Open player - will show selected segment for long videos or full video for short videos
    setIsPlayerOpen(true);
  };

  const handleDownloadOriginal = () => {
    // Use downloadUrl if available, otherwise fall back to presignedUrl
    const downloadUrl = (video as any).downloadUrl || video.presignedUrl;
    if (!downloadUrl) return;

    // Create a temporary anchor element and trigger download
    const link = document.createElement('a');
    link.href = downloadUrl;
    link.download = video.fileName;
    link.style.display = 'none';
    document.body.appendChild(link);
    link.click();

    // Cleanup after a short delay
    setTimeout(() => {
      document.body.removeChild(link);
    }, 100);
  };

  // Determine which thumbnail to display
  const displayThumbnailUrl = selectedSegment?.thumbnailPresignedUrl || video.thumbnailPresignedUrl;
  const displayVideoUrl = selectedSegment?.presignedUrl || video.presignedUrl;

  // Format duration as MM:SS
  const formatDuration = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  // Extract S3 URI from presignedUrl (simplified)
  const getS3Uri = (): string => {
    if (!video.presignedUrl) return '';
    try {
      const url = new URL(video.presignedUrl);
      const pathParts = url.pathname.split('/');
      // Extract bucket and key from URL
      const bucket = url.hostname.split('.')[0];
      const key = decodeURIComponent(pathParts.slice(1).join('/'));
      return `s3://${bucket}/${key}`;
    } catch {
      return '';
    }
  };

  // Horizontal layout for search results
  if (layout === 'horizontal') {
    return (
      <>
        <div className="border-2 rounded-lg p-4 bg-white hover:shadow-lg transition-shadow">
          {/* Top section: Thumbnail + Video Info */}
          <div className="flex gap-4 mb-4">
            {/* Left: Small thumbnail - always show original video thumbnail */}
            <div
              className="relative w-32 h-20 rounded overflow-hidden bg-gray-100 flex-shrink-0 cursor-pointer group"
              onClick={video.presignedUrl ? handleThumbnailClick : undefined}
              title={video.presignedUrl ? 'Play video' : 'Video not available'}
            >
              {video.thumbnailPresignedUrl ? (
                <>
                  <img
                    src={video.thumbnailPresignedUrl}
                    alt={video.fileName}
                    className="w-full h-full object-cover"
                    loading="lazy"
                  />
                  {video.presignedUrl && (
                    <div className="absolute inset-0 bg-black/0 group-hover:bg-black/40 transition-all flex items-center justify-center">
                      <div className="bg-white/90 rounded-full p-2 opacity-0 group-hover:opacity-100 transition-opacity">
                        <PlayIcon className="w-4 h-4 text-gray-900" />
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <div className="w-full h-full flex items-center justify-center">
                  <VideoIcon className="w-8 h-8 text-gray-400" />
                </div>
              )}
            </div>

            {/* Middle: Video metadata */}
            <div className="flex-1 min-w-0">
              <h3 className="font-semibold text-lg text-gray-900 mb-1 truncate">
                {video.fileName}
              </h3>
              <div className="text-sm text-gray-600 space-y-0.5">
                {getS3Uri() && (
                  <div className="truncate" title={getS3Uri()}>
                    <span className="font-medium">S3 URI:</span> {getS3Uri()}
                  </div>
                )}
                <div>
                  <span className="font-medium">
                    {hasSegments ? `${video.segments!.length} clips` : '1 clip'} • MP4
                  </span>
                </div>
                <div>
                  <span className="font-medium">Duration:</span> {formatDuration(duration)}
                </div>
                {isLongVideo && (
                  <div className="inline-block px-2 py-0.5 bg-orange-100 text-orange-800 text-xs rounded">
                    Long Video
                  </div>
                )}
              </div>
            </div>

            {/* Right: Segment Info (for search results with segments) */}
            {showSimilarity && hasSegments && selectedSegment && (
              <div className="flex-shrink-0 ml-4 bg-gray-50 border-2 border-gray-300 rounded-lg px-3 py-2 text-xs space-y-1 shadow-md w-48">
                <div>
                  <span className="font-semibold text-gray-900">
                    Segment {selectedSegment.segmentIndex + 1} of {video.segments!.length}
                  </span>
                </div>
                <div className="text-gray-700">
                  <span className="font-medium">Time:</span> {formatDuration(selectedSegment.startTime)} - {formatDuration(selectedSegment.endTime)}
                </div>
                {/* <div>
                  <span className="font-medium text-gray-700">Match:</span>{' '}
                  <span className={`font-semibold ${
                    (selectedSegment.similarity || 0) >= 0.6 ? 'text-green-600' :
                    (selectedSegment.similarity || 0) >= 0.3 ? 'text-yellow-600' :
                    'text-gray-600'
                  }`}>
                    {(selectedSegment.similarity! * 100).toFixed(1)}%
                  </span>
                </div> */}
              </div>
            )}
          </div>

          {/* Timeline section with positioned thumbnail */}
          {hasSegments && (
            <div className="mb-4">
              <Timeline
                segments={video.segments!}
                selectedIndex={selectedSegmentIndex}
                onSegmentClick={handleSegmentClick}
                showSimilarity={showSimilarity}
                totalDuration={duration}
              />

              {/* Positioned thumbnail below selected segment */}
              {showSimilarity && selectedSegment && (() => {
                // Calculate the position of the selected segment
                const segmentWidths = video.segments!.map(seg => {
                  const segDuration = seg.endTime - seg.startTime;
                  return (segDuration / duration) * 100;
                });

                // Calculate cumulative position up to the middle of selected segment
                let leftPosition = 0;
                for (let i = 0; i < selectedSegmentIndex; i++) {
                  leftPosition += segmentWidths[i];
                }
                leftPosition += segmentWidths[selectedSegmentIndex] / 2;

                // Thumbnail dimensions (as percentage of container width)
                const thumbnailWidthPercent = 20; // 20% of container width
                const halfThumbnail = thumbnailWidthPercent / 2;

                // Adjust position to keep thumbnail within bounds
                let adjustedLeft = leftPosition;
                let useTransform = true;

                // If left edge would be outside (thumbnail extends too far left)
                if (leftPosition - halfThumbnail < 0) {
                  adjustedLeft = 0;
                  useTransform = false; // Align to left edge
                }
                // If right edge would be outside (thumbnail extends too far right)
                else if (leftPosition + halfThumbnail > 100) {
                  adjustedLeft = 100 - thumbnailWidthPercent;
                  useTransform = false; // Align to right edge
                }

                return (
                  <div className="relative mt-3 h-36">
                    {/* Thumbnail positioned below selected segment */}
                    <div
                      className="absolute"
                      style={{
                        left: useTransform ? `${adjustedLeft}%` : `${adjustedLeft}%`,
                        transform: useTransform ? 'translateX(-50%)' : 'none',
                        width: `${thumbnailWidthPercent}%`,
                        minWidth: '200px'
                      }}
                    >
                      <div
                        className="relative w-full bg-gray-100 rounded-lg overflow-hidden cursor-pointer group shadow-xl border-2 border-gray-300"
                        style={{ aspectRatio: '16/9' }}
                        onClick={() => handleThumbnailClick()}
                        title="Click to play this segment"
                      >
                        {selectedSegment.thumbnailPresignedUrl ? (
                          <>
                            <img
                              src={selectedSegment.thumbnailPresignedUrl}
                              alt={`Segment ${selectedSegment.segmentIndex + 1}`}
                              className="w-full h-full object-cover group-hover:scale-105 transition-transform"
                              loading="lazy"
                            />
                            {/* Similarity score badge */}
                            {/* <div className="absolute top-2 right-2 bg-blue-600 text-white px-2 py-1 rounded text-xs font-bold">
                              {(selectedSegment.similarity! * 100).toFixed(0)}%
                            </div> */}
                            {/* Play overlay */}
                            <div className="absolute inset-0 bg-black/0 group-hover:bg-black/40 transition-all flex items-center justify-center">
                              <div className="bg-white/90 rounded-full p-2 opacity-0 group-hover:opacity-100 transition-opacity">
                                <PlayIcon className="w-5 h-5 text-gray-900" />
                              </div>
                            </div>
                            {/* Time range overlay */}
                            <div className="absolute bottom-2 left-2 bg-black/70 text-white px-2 py-1 rounded text-xs font-semibold">
                              {formatDuration(selectedSegment.startTime)} - {formatDuration(selectedSegment.endTime)}
                            </div>
                          </>
                        ) : (
                          <div className="w-full h-full flex items-center justify-center">
                            <VideoIcon className="w-8 h-8 text-gray-400" />
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })()}
            </div>
          )}
        </div>

        {/* Video Player Modal */}
        {isPlayerOpen && displayVideoUrl && (
          <VideoPlayerModal
            isOpen={isPlayerOpen}
            onClose={() => setIsPlayerOpen(false)}
            videoUrl={displayVideoUrl}
            title={selectedSegment ? `${video.fileName} - Segment ${selectedSegment.segmentIndex + 1}` : video.fileName}
            segmentInfo={selectedSegment ? {
              startTime: selectedSegment.startTime,
              endTime: selectedSegment.endTime,
              index: selectedSegment.segmentIndex
            } : undefined}
          />
        )}
      </>
    );
  }

  // Default grid layout
  return (
    <>
      <Card className="hover:shadow-xl transition-all duration-300 hover:scale-[1.02] border-2 flex flex-col">
        <CardContent className="p-4 flex flex-col flex-1">
          {/* Video Thumbnail with Play Overlay */}
          <div
            className="relative mb-3 mt-2 rounded-lg overflow-hidden group bg-gray-100 h-48 flex items-center justify-center cursor-pointer"
            onClick={displayVideoUrl ? handleThumbnailClick : undefined}
            title={displayVideoUrl ? (selectedSegment ? `Play segment ${selectedSegment.segmentIndex + 1}` : 'Play video') : 'Video not available'}
          >
            {displayThumbnailUrl ? (
              <>
                <img
                  src={displayThumbnailUrl}
                  alt={video.fileName}
                  className="w-full h-full object-contain transition-transform group-hover:scale-105"
                  loading="lazy"
                />
                {displayVideoUrl && (
                  <div className="absolute inset-0 bg-black/0 group-hover:bg-black/30 transition-all flex items-center justify-center">
                    <div className="bg-white/90 rounded-full p-3 group-hover:scale-110 transition-transform">
                      <PlayIcon className="w-8 h-8 text-gray-900" />
                    </div>
                  </div>
                )}
              </>
            ) : (
              <div className="w-16 h-16 opacity-30">
                <VideoIcon className="w-full h-full text-gray-400" />
              </div>
            )}
            {showSimilarity && video.similarityScore !== undefined && (
              <div className="absolute top-2 right-2 bg-purple-600 text-white px-2 py-1 rounded text-xs font-semibold">
                {(video.similarityScore * 100).toFixed(0)}%
              </div>
            )}
          </div>

          {/* Video Information */}
          <div className="flex-1 flex flex-col">
            <h3 className="font-semibold truncate mb-3 text-gray-900">{video.fileName}</h3>

            {/* Timeline (for segmented videos) */}
            {hasSegments && (
              <div className="mb-3">
                <Timeline
                  segments={video.segments!}
                  selectedIndex={selectedSegmentIndex}
                  onSegmentClick={handleSegmentClick}
                  showSimilarity={showSimilarity}
                  totalDuration={duration}
                />
              </div>
            )}

            {/* Asset Information - consistent with other asset types */}
            <div className="space-y-2 mb-4 text-sm flex-1">
              <div className="flex items-center gap-2 text-gray-600">
                <VideoIcon className="w-4 h-4 text-red-600" />
                <span>
                  {isLongVideo ? `Long video (${duration.toFixed(0)}s)` : `Video (${duration.toFixed(0)}s)`}
                </span>
              </div>
              <div className="flex items-center gap-2 text-gray-600">
                <TagIcon className="w-4 h-4" />
                <span className="truncate">{video.category}</span>
              </div>
              <div className="flex items-center gap-2 text-gray-600">
                <HardDriveIcon className="w-4 h-4" />
                <span>{formatSize(video.fileSize)}</span>
              </div>
              <div className="flex items-center gap-2 text-gray-600">
                <CalendarIcon className="w-4 h-4" />
                <span>{formatDate(video.uploadTimestamp)}</span>
              </div>
              {hasSegments && (
                <div className="text-xs text-gray-500 pl-6">
                  {video.segments!.length} segments
                </div>
              )}
              {selectedSegment && (
                <div className="text-xs text-gray-500 pl-6">
                  Selected: {selectedSegment.startTime.toFixed(1)}s - {selectedSegment.endTime.toFixed(1)}s
                  {showSimilarity && selectedSegment.similarity !== undefined && (
                    <span className="ml-2 text-purple-600 font-semibold">
                      ({(selectedSegment.similarity * 100).toFixed(0)}% match)
                    </span>
                  )}
                </div>
              )}
            </div>

            {/* Actions */}
            {video.presignedUrl && (
              <Button
                size="sm"
                onClick={handleDownloadOriginal}
                className="w-full bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700"
              >
                <DownloadIcon className="w-4 h-4 mr-2" />
                Download Video
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Video Player Modal */}
      {isPlayerOpen && displayVideoUrl && (
        <VideoPlayerModal
          isOpen={isPlayerOpen}
          onClose={() => setIsPlayerOpen(false)}
          videoUrl={displayVideoUrl}
          title={selectedSegment ? `${video.fileName} - Segment ${selectedSegment.segmentIndex + 1}` : video.fileName}
          segmentInfo={selectedSegment ? {
            startTime: selectedSegment.startTime,
            endTime: selectedSegment.endTime,
            index: selectedSegment.segmentIndex
          } : undefined}
        />
      )}
    </>
  );
}
