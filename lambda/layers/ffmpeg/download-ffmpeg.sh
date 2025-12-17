#!/bin/bash
# Download FFmpeg static binaries for AWS Lambda (arm64)

set -e

FFMPEG_VERSION="6.1"
ARCH="arm64"

# Download ffmpeg-static build for Lambda
# Using johnvansickle's static builds
DOWNLOAD_URL="https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-${ARCH}-static.tar.xz"

echo "Downloading FFmpeg ${FFMPEG_VERSION} for ${ARCH}..."
curl -L -o ffmpeg.tar.xz "${DOWNLOAD_URL}"

echo "Extracting..."
tar -xf ffmpeg.tar.xz

# Find the extracted directory
EXTRACTED_DIR=$(tar -tf ffmpeg.tar.xz | head -1 | cut -f1 -d"/")

echo "Copying binaries..."
cp "${EXTRACTED_DIR}/ffmpeg" bin/
cp "${EXTRACTED_DIR}/ffprobe" bin/

# Make executable
chmod +x bin/ffmpeg bin/ffprobe

# Clean up
rm -rf ffmpeg.tar.xz "${EXTRACTED_DIR}"

echo "FFmpeg binaries ready in bin/"
ls -lh bin/
