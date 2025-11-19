import { useState, useEffect } from 'react';
import { Document, Page, pdfjs } from 'react-pdf';
import { FileTextIcon, FileIcon } from 'lucide-react';

// Configure PDF.js worker
pdfjs.GlobalWorkerOptions.workerSrc = `https://unpkg.com/pdfjs-dist@${pdfjs.version}/build/pdf.worker.min.mjs`;

interface DocumentPreviewProps {
  fileName: string;
  presignedUrl: string;
}

export function DocumentPreview({ fileName, presignedUrl }: DocumentPreviewProps) {
  const [fileContent, setFileContent] = useState<string>('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string>('');

  const fileExtension = fileName.split('.').pop()?.toLowerCase() || '';

  useEffect(() => {
    // Fetch text file content for preview
    if (['txt', 'md'].includes(fileExtension)) {
      setIsLoading(true);
      fetch(presignedUrl)
        .then(res => res.text())
        .then(text => {
          // Get first 300 characters for preview
          const preview = text.substring(0, 300);
          setFileContent(preview + (text.length > 300 ? '...' : ''));
          setIsLoading(false);
        })
        .catch(err => {
          console.error('Failed to load text file:', err);
          setError('Failed to load preview');
          setIsLoading(false);
        });
    }
  }, [presignedUrl, fileExtension]);

  // PDF preview
  if (fileExtension === 'pdf') {
    return (
      <div className="w-full h-48 bg-gradient-to-br from-gray-100 to-gray-200 rounded-lg mb-3 mt-2 flex items-center justify-center overflow-hidden">
        <Document
          file={presignedUrl}
          loading={
            <div className="flex items-center justify-center w-full h-full">
              <div className="text-gray-400 text-sm">Loading PDF...</div>
            </div>
          }
          error={
            <div className="flex flex-col items-center justify-center w-full h-full">
              <FileTextIcon className="w-16 h-16 opacity-30 text-gray-400" />
              <div className="text-gray-400 text-xs mt-2">PDF Preview</div>
            </div>
          }
        >
          <Page
            pageNumber={1}
            width={240}
            renderTextLayer={false}
            renderAnnotationLayer={false}
          />
        </Document>
      </div>
    );
  }

  // Text/Markdown file preview
  if (['txt', 'md'].includes(fileExtension)) {
    return (
      <div className="w-full h-48 bg-gradient-to-br from-gray-100 to-gray-200 rounded-lg mb-3 mt-2 flex items-center justify-center overflow-hidden p-4">
        {isLoading ? (
          <div className="text-gray-400 text-sm">Loading preview...</div>
        ) : error ? (
          <div className="flex flex-col items-center justify-center">
            <FileTextIcon className="w-16 h-16 opacity-30 text-gray-400" />
            <div className="text-gray-400 text-xs mt-2">Text File</div>
          </div>
        ) : (
          <div className="w-full h-full overflow-hidden">
            <pre className="text-xs text-gray-700 whitespace-pre-wrap break-words font-mono leading-relaxed">
              {fileContent}
            </pre>
          </div>
        )}
      </div>
    );
  }

  // DOCX and other document types - show icon
  return (
    <div className="w-full h-48 bg-gradient-to-br from-gray-100 to-gray-200 rounded-lg mb-3 mt-2 flex items-center justify-center">
      <div className="flex flex-col items-center">
        {fileExtension === 'docx' || fileExtension === 'doc' ? (
          <>
            <FileTextIcon className="w-16 h-16 opacity-30 text-blue-500" />
            <div className="text-gray-500 text-xs mt-2 font-medium">Word Document</div>
          </>
        ) : (
          <>
            <FileIcon className="w-16 h-16 opacity-30 text-gray-400" />
            <div className="text-gray-500 text-xs mt-2 font-medium">{fileExtension.toUpperCase()}</div>
          </>
        )}
      </div>
    </div>
  );
}
