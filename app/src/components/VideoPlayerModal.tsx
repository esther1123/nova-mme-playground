/**
 * VideoPlayerModal Component
 * Modal for playing video segments or full videos
 */
import { useEffect, useRef } from 'react';
import { Button } from '@/components/ui/button';
import { XIcon, ClockIcon } from 'lucide-react';

interface VideoPlayerModalProps {
  isOpen: boolean;
  onClose: () => void;
  videoUrl: string;
  title: string;
  segmentInfo?: {
    startTime: number;
    endTime: number;
    index: number;
  };
}

export function VideoPlayerModal({
  isOpen,
  onClose,
  videoUrl,
  title,
  segmentInfo
}: VideoPlayerModalProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const overlayRef = useRef<HTMLDivElement>(null);

  // Handle escape key
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };

    if (isOpen) {
      document.addEventListener('keydown', handleEscape);
      document.body.style.overflow = 'hidden'; // Prevent background scrolling
    }

    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = 'unset';
    };
  }, [isOpen, onClose]);

  // Handle click outside
  const handleOverlayClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (e.target === overlayRef.current) {
      onClose();
    }
  };

  const formatTime = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  if (!isOpen) return null;

  return (
    <div
      ref={overlayRef}
      className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 animate-in fade-in duration-200"
      onClick={handleOverlayClick}
    >
      <div className="relative bg-white rounded-lg shadow-2xl max-w-4xl w-full max-h-[90vh] flex flex-col animate-in zoom-in-95 duration-200">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b">
          <div className="flex-1 min-w-0">
            <h2 className="text-lg font-semibold text-gray-900 truncate">{title}</h2>
            {segmentInfo && (
              <div className="flex items-center gap-2 mt-1 text-sm text-gray-500">
                <ClockIcon className="w-4 h-4" />
                <span>
                  Segment {segmentInfo.index + 1}: {formatTime(segmentInfo.startTime)} - {formatTime(segmentInfo.endTime)}
                </span>
              </div>
            )}
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={onClose}
            className="ml-2 flex-shrink-0"
          >
            <XIcon className="w-5 h-5" />
          </Button>
        </div>

        {/* Video Player */}
        <div className="flex-1 bg-black flex items-center justify-center overflow-hidden">
          <video
            ref={videoRef}
            src={videoUrl}
            controls
            autoPlay
            className="max-w-full max-h-full"
            onError={(e) => {
              console.error('Video playback error:', e);
            }}
          >
            Your browser does not support video playback.
          </video>
        </div>

        {/* Footer */}
        <div className="p-4 border-t bg-gray-50">
          <div className="flex items-center justify-between text-sm text-gray-600">
            <span>Use spacebar to play/pause, arrow keys to seek</span>
            <Button variant="outline" size="sm" onClick={onClose}>
              Close
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
