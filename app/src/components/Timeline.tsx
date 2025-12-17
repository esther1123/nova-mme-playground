/**
 * Timeline Component
 * Displays video segments as a timeline with optional similarity-based coloring
 */
import { useState } from 'react';
import type { VideoSegment } from '@/lib/types';

interface TimelineProps {
  segments: VideoSegment[];
  selectedIndex: number;
  onSegmentClick: (index: number) => void;
  showSimilarity?: boolean; // Whether to color by similarity
  totalDuration: number; // Total video duration in seconds
}

export function Timeline({
  segments,
  selectedIndex,
  onSegmentClick,
  showSimilarity = false,
  totalDuration
}: TimelineProps) {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

  // Calculate segment width percentages based on duration
  const segmentWidths = segments.map(seg => {
    const duration = seg.endTime - seg.startTime;
    return (duration / totalDuration) * 100;
  });

  // Color mapping for similarity (gray < yellow < green to match other assets)
  const getSimilarityColor = (similarity: number): string => {
    if (similarity >= 0.6) return 'bg-green-500';
    if (similarity >= 0.3) return 'bg-yellow-500';
    return 'bg-gray-400';
  };

  // Default color for gallery view (no similarity)
  const getDefaultColor = (index: number): string => {
    const colors = [
      'bg-blue-400',
      'bg-purple-400',
      'bg-pink-400',
      'bg-indigo-400',
      'bg-cyan-400'
    ];
    return colors[index % colors.length];
  };

  const getSegmentColor = (segment: VideoSegment, index: number): string => {
    if (showSimilarity && segment.similarity !== undefined) {
      return getSimilarityColor(segment.similarity);
    }
    return getDefaultColor(index);
  };

  const formatTime = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  return (
    <div className="w-full">
      {/* Timeline Bar */}
      <div className="flex w-full h-6 rounded-full overflow-hidden border-2 border-gray-300 shadow-sm">
        {segments.map((segment, index) => {
          const isSelected = index === selectedIndex;
          const isHovered = index === hoveredIndex;
          const colorClass = getSegmentColor(segment, index);

          return (
            <div
              key={segment.assetId}
              className={`
                relative cursor-pointer transition-all duration-200
                ${colorClass}
                ${isSelected ? 'ring-4 ring-white ring-inset' : ''}
                ${isHovered ? 'brightness-110' : ''}
                ${!isSelected && !isHovered ? 'opacity-80' : ''}
                ${index < segments.length - 1 ? 'border-r-2 border-white' : ''}
              `}
              style={{ width: `${segmentWidths[index]}%` }}
              onClick={() => onSegmentClick(index)}
              onMouseEnter={() => setHoveredIndex(index)}
              onMouseLeave={() => setHoveredIndex(null)}
              title={`Segment ${index + 1}: ${formatTime(segment.startTime)} - ${formatTime(segment.endTime)}${
                showSimilarity && segment.similarity !== undefined
                  ? ` (${(segment.similarity * 100).toFixed(0)}% match)`
                  : ''
              }`}
            >
              {/* Segment number indicator (only for larger segments) */}
              {segmentWidths[index] > 8 && (
                <div className="absolute inset-0 flex items-center justify-center">
                  <span className="text-xs font-bold text-white drop-shadow">
                    {index + 1}
                  </span>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Legend */}
      <div className="flex items-center justify-between mt-2 text-xs text-gray-500">
        <span>{formatTime(0)}</span>
        <div className="flex items-center gap-4">
          {showSimilarity && (
            <div className="flex items-center gap-2">
              <span>Similarity:</span>
              <div className="flex gap-1">
                <div className="w-3 h-3 rounded bg-green-500" title="High (60%+)" />
                <div className="w-3 h-3 rounded bg-yellow-500" title="Medium (30-60%)" />
                <div className="w-3 h-3 rounded bg-gray-400" title="Low (<30%)" />
              </div>
            </div>
          )}
        </div>
        <span>{formatTime(totalDuration)}</span>
      </div>
    </div>
  );
}
