import { MusicIcon } from 'lucide-react';

interface AudioPreviewProps {
  fileName: string;
  presignedUrl: string;
}

export function AudioPreview({ fileName, presignedUrl }: AudioPreviewProps) {
  const fileExtension = fileName.split('.').pop()?.toLowerCase() || '';

  return (
    <div className="w-full h-48 bg-gradient-to-br from-gray-100 to-gray-200 rounded-lg mb-3 mt-2 flex flex-col items-center justify-center p-4">
      {/* Audio Icon */}
      <div className="mb-3">
        <MusicIcon className="w-12 h-12 text-green-600 opacity-70" />
      </div>

      {/* File Extension Badge */}
      <div className="text-gray-600 text-xs font-medium mb-3 uppercase tracking-wide">
        {fileExtension} Audio
      </div>

      {/* Audio Player */}
      <div className="w-full px-2">
        <audio
          controls
          className="w-full h-10"
          preload="metadata"
          style={{
            borderRadius: '8px',
            outline: 'none',
          }}
        >
          <source src={presignedUrl} type={`audio/${fileExtension}`} />
          Your browser does not support the audio element.
        </audio>
      </div>
    </div>
  );
}
