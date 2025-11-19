interface VideoPreviewProps {
  fileName: string;
  presignedUrl: string;
}

export function VideoPreview({ fileName, presignedUrl }: VideoPreviewProps) {
  const fileExtension = fileName.split('.').pop()?.toLowerCase() || '';

  return (
    <div className="w-full h-48 bg-gradient-to-br from-gray-100 to-gray-200 rounded-lg mb-3 mt-2 flex flex-col items-center justify-center p-4 overflow-hidden">
      {/* Video Player */}
      <div className="w-full h-full flex items-center justify-center">
        <video
          controls
          className="max-w-full max-h-full rounded-lg"
          playsInline
          src={presignedUrl}
          style={{
            outline: 'none',
            backgroundColor: '#000',
          }}
        >
          Your browser does not support the video element.
        </video>
      </div>

      {/* File Extension Badge - Positioned at bottom */}
      <div className="mt-2 text-gray-600 text-xs font-medium uppercase tracking-wide">
        {fileExtension} Video
      </div>
    </div>
  );
}
