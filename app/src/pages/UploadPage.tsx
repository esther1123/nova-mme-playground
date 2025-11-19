import { useState } from 'react';
import { useUpload } from '@/hooks/useUpload';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import {
  UploadIcon,
  FileTextIcon,
  ImageIcon,
  MusicIcon,
  VideoIcon,
  XIcon,
  CheckCircleIcon,
  AlertCircleIcon
} from 'lucide-react';
import type { AssetType } from '@/lib/types';
import { apiClient } from '@/lib/api';

// File size limit for using legacy base64 upload (API Gateway limit is 10MB)
const SMALL_FILE_SIZE_LIMIT = 5 * 1024 * 1024; // 5MB threshold for safety

export default function UploadPage() {
  const [selectedType, setSelectedType] = useState<AssetType>('image');
  const [category, setCategory] = useState('');
  const [files, setFiles] = useState<File[]>([]);
  const [uploadStatus, setUploadStatus] = useState<string>('');
  const [isDragging, setIsDragging] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [isUploading, setIsUploading] = useState(false);

  const uploadMutation = useUpload();

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      setFiles(Array.from(e.target.files));
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);

    if (e.dataTransfer.files) {
      setFiles(Array.from(e.dataTransfer.files));
    }
  };

  const removeFile = (index: number) => {
    setFiles(files.filter((_, i) => i !== index));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (files.length === 0) {
      setUploadStatus('Please select files to upload');
      return;
    }

    if (!category.trim()) {
      setUploadStatus('Please enter a category');
      return;
    }

    setIsUploading(true);
    setUploadProgress(0);
    setUploadStatus('Uploading...');

    try {
      // Separate small and large files
      const smallFiles = files.filter(f => f.size <= SMALL_FILE_SIZE_LIMIT);
      const largeFiles = files.filter(f => f.size > SMALL_FILE_SIZE_LIMIT);

      let successCount = 0;

      // Upload small files using legacy base64 method
      if (smallFiles.length > 0) {
        setUploadStatus(`Uploading ${smallFiles.length} small file(s)...`);

        const fileDataPromises = smallFiles.map(async (file) => {
          return new Promise<{ filename: string; content: string }>((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => {
              const base64 = (reader.result as string).split(',')[1];
              resolve({
                filename: file.name,
                content: base64,
              });
            };
            reader.onerror = reject;
            reader.readAsDataURL(file);
          });
        });

        const fileData = await Promise.all(fileDataPromises);

        await uploadMutation.mutateAsync({
          files: fileData,
          assetType: selectedType,
          category: category.trim(),
        });

        successCount += smallFiles.length;
        setUploadProgress(50);
      }

      // Upload large files using presigned URL method
      if (largeFiles.length > 0) {
        setUploadStatus(`Uploading ${largeFiles.length} large file(s)...`);

        for (let i = 0; i < largeFiles.length; i++) {
          const file = largeFiles[i];
          const baseProgress = smallFiles.length > 0 ? 50 : 0;
          const progressPerFile = (100 - baseProgress) / largeFiles.length;

          await apiClient.uploadLargeFile(
            file,
            selectedType,
            category.trim(),
            (fileProgress) => {
              const totalProgress = baseProgress + (progressPerFile * (i + fileProgress / 100));
              setUploadProgress(totalProgress);
            }
          );

          successCount++;
        }
      }

      setUploadProgress(100);
      setUploadStatus(`Successfully uploaded ${successCount} file(s)!`);
      setFiles([]);
      setCategory('');

      // Reset file input
      const fileInput = document.getElementById('file-input') as HTMLInputElement;
      if (fileInput) fileInput.value = '';
    } catch (error) {
      setUploadStatus(`Upload failed: ${(error as Error).message}`);
    } finally {
      setIsUploading(false);
    }
  };

  const getTypeIcon = (type: AssetType) => {
    const icons = {
      image: ImageIcon,
      document: FileTextIcon,
      audio: MusicIcon,
      video: VideoIcon,
    };
    return icons[type];
  };

  return (
    <div className="container mx-auto px-4 py-8 max-w-4xl">
      <div className="mb-8 text-center">
        <h1 className="text-4xl font-bold mb-3 bg-gradient-to-r from-purple-600 to-blue-600 bg-clip-text text-transparent">
          Upload Assets
        </h1>
        <p className="text-gray-600 text-lg">
          Upload and embed your multimodal content with AI
        </p>
      </div>

      <div className="grid md:grid-cols-3 gap-6">
        <div className="md:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <UploadIcon className="w-5 h-5" />
                Upload Form
              </CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit} className="space-y-6">
                {/* Asset Type Selection */}
                <div>
                  <label className="block text-sm font-medium mb-3">
                    Asset Type *
                  </label>
                  <div className="grid grid-cols-2 gap-3">
                    {(['image', 'document', 'audio', 'video'] as AssetType[]).map((type) => {
                      const Icon = getTypeIcon(type);
                      return (
                        <button
                          key={type}
                          type="button"
                          onClick={() => setSelectedType(type)}
                          className={`px-4 py-3 rounded-lg border-2 flex items-center gap-2 justify-center transition-all ${
                            selectedType === type
                              ? 'bg-gradient-to-r from-purple-600 to-blue-600 text-white border-purple-600 shadow-lg scale-105'
                              : 'bg-white border-gray-300 hover:bg-gray-50 hover:border-purple-300'
                          }`}
                        >
                          <Icon className="w-5 h-5" />
                          <span className="font-medium">
                            {type.charAt(0).toUpperCase() + type.slice(1)}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Category Input */}
                <div>
                  <label htmlFor="category" className="block text-sm font-medium mb-2">
                    Category *
                  </label>
                  <input
                    id="category"
                    type="text"
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    placeholder="e.g., product-photos, reports, podcasts"
                    className="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                    required
                  />
                </div>

                {/* Drag & Drop Zone */}
                <div>
                  <label className="block text-sm font-medium mb-2">
                    Select or Drop Files *
                  </label>
                  <div
                    onDragOver={handleDragOver}
                    onDragLeave={handleDragLeave}
                    onDrop={handleDrop}
                    className={`relative border-2 border-dashed rounded-lg p-8 text-center transition-all ${
                      isDragging
                        ? 'border-purple-500 bg-purple-50'
                        : 'border-gray-300 hover:border-purple-400 bg-gray-50'
                    }`}
                  >
                    <input
                      id="file-input"
                      type="file"
                      onChange={handleFileChange}
                      multiple
                      className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                    />
                    <UploadIcon className="w-12 h-12 mx-auto mb-4 text-gray-400" />
                    <p className="text-lg font-medium text-gray-700 mb-2">
                      {isDragging ? 'Drop files here' : 'Drag & drop files here'}
                    </p>
                    <p className="text-sm text-gray-500 mb-4">or click to browse</p>
                    <Button type="button" variant="outline" className="pointer-events-none">
                      <UploadIcon className="w-4 h-4 mr-2" />
                      Choose Files
                    </Button>
                  </div>

                  {/* File List */}
                  {files.length > 0 && (
                    <div className="mt-4 space-y-2">
                      <p className="text-sm font-medium text-gray-700">
                        Selected files ({files.length}):
                      </p>
                      {files.map((file, idx) => (
                        <div
                          key={idx}
                          className="flex items-center justify-between p-3 bg-white border border-gray-200 rounded-lg"
                        >
                          <div className="flex items-center gap-3 flex-1 min-w-0">
                            <FileTextIcon className="w-5 h-5 text-purple-600 flex-shrink-0" />
                            <div className="flex-1 min-w-0">
                              <p className="text-sm font-medium text-gray-900 truncate">
                                {file.name}
                              </p>
                              <p className="text-xs text-gray-500">
                                {(file.size / 1024 / 1024).toFixed(2)} MB
                              </p>
                            </div>
                          </div>
                          <button
                            type="button"
                            onClick={() => removeFile(idx)}
                            className="p-1 hover:bg-red-50 rounded-full transition-colors"
                          >
                            <XIcon className="w-5 h-5 text-red-500" />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Upload Progress */}
                {isUploading && uploadProgress > 0 && (
                  <div className="space-y-2">
                    <div className="flex justify-between text-sm text-gray-600">
                      <span>Uploading...</span>
                      <span>{Math.round(uploadProgress)}%</span>
                    </div>
                    <Progress value={uploadProgress} className="h-2" />
                  </div>
                )}

                {/* Submit Button */}
                <Button
                  type="submit"
                  disabled={isUploading || uploadMutation.isPending}
                  className="w-full bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-700 hover:to-blue-700 text-lg py-6"
                >
                  {isUploading || uploadMutation.isPending ? (
                    <>
                      <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white mr-2" />
                      Uploading...
                    </>
                  ) : (
                    <>
                      <UploadIcon className="w-5 h-5 mr-2" />
                      Upload {files.length > 0 ? `${files.length} File(s)` : 'Files'}
                    </>
                  )}
                </Button>

                {/* Status Message */}
                {uploadStatus && (
                  <div
                    className={`p-4 rounded-lg flex items-start gap-3 ${
                      uploadStatus.includes('Success')
                        ? 'bg-green-50 text-green-800 border border-green-200'
                        : uploadStatus.includes('failed')
                        ? 'bg-red-50 text-red-800 border border-red-200'
                        : 'bg-blue-50 text-blue-800 border border-blue-200'
                    }`}
                  >
                    {uploadStatus.includes('Success') ? (
                      <CheckCircleIcon className="w-5 h-5 flex-shrink-0 mt-0.5" />
                    ) : (
                      <AlertCircleIcon className="w-5 h-5 flex-shrink-0 mt-0.5" />
                    )}
                    <span>{uploadStatus}</span>
                  </div>
                )}
              </form>
            </CardContent>
          </Card>
        </div>

        {/* Sidebar Info */}
        <div className="space-y-6">
          <Card className="bg-gradient-to-br from-purple-50 to-blue-50">
            <CardHeader>
              <CardTitle className="text-lg">File Size Limits</CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="space-y-3">
                <li className="flex items-center gap-3">
                  <div className="w-8 h-8 bg-purple-600 rounded-lg flex items-center justify-center">
                    <ImageIcon className="w-4 h-4 text-white" />
                  </div>
                  <div>
                    <p className="font-medium">Images</p>
                    <p className="text-sm text-gray-600">Max 64 MB</p>
                  </div>
                </li>
                <li className="flex items-center gap-3">
                  <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
                    <FileTextIcon className="w-4 h-4 text-white" />
                  </div>
                  <div>
                    <p className="font-medium">Documents</p>
                    <p className="text-sm text-gray-600">Max 50,000 characters</p>
                  </div>
                </li>
                <li className="flex items-center gap-3">
                  <div className="w-8 h-8 bg-green-600 rounded-lg flex items-center justify-center">
                    <MusicIcon className="w-4 h-4 text-white" />
                  </div>
                  <div>
                    <p className="font-medium">Audio</p>
                    <p className="text-sm text-gray-600">Max 30 seconds</p>
                  </div>
                </li>
                <li className="flex items-center gap-3">
                  <div className="w-8 h-8 bg-red-600 rounded-lg flex items-center justify-center">
                    <VideoIcon className="w-4 h-4 text-white" />
                  </div>
                  <div>
                    <p className="font-medium">Video</p>
                    <p className="text-sm text-gray-600">Max 30 seconds</p>
                  </div>
                </li>
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg">How it works</CardTitle>
            </CardHeader>
            <CardContent>
              <ol className="space-y-3 text-sm">
                <li className="flex gap-3">
                  <span className="flex-shrink-0 w-6 h-6 bg-purple-600 text-white rounded-full flex items-center justify-center text-xs font-bold">
                    1
                  </span>
                  <span>Select asset type and category</span>
                </li>
                <li className="flex gap-3">
                  <span className="flex-shrink-0 w-6 h-6 bg-purple-600 text-white rounded-full flex items-center justify-center text-xs font-bold">
                    2
                  </span>
                  <span>Upload your files</span>
                </li>
                <li className="flex gap-3">
                  <span className="flex-shrink-0 w-6 h-6 bg-purple-600 text-white rounded-full flex items-center justify-center text-xs font-bold">
                    3
                  </span>
                  <span>AI generates embeddings automatically</span>
                </li>
                <li className="flex gap-3">
                  <span className="flex-shrink-0 w-6 h-6 bg-purple-600 text-white rounded-full flex items-center justify-center text-xs font-bold">
                    4
                  </span>
                  <span>Search your assets semantically</span>
                </li>
              </ol>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
