# Use AWS Lambda Python base image (arm64)
FROM public.ecr.aws/lambda/python:3.11-arm64

# Install system dependencies including FFmpeg
RUN yum install -y \
    tar \
    xz \
    wget \
    && yum clean all

# Download and install FFmpeg static build for ARM64
RUN mkdir -p /opt/bin && \
    wget https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-arm64-static.tar.xz -O /tmp/ffmpeg.tar.xz && \
    cd /tmp && \
    tar -xf ffmpeg.tar.xz && \
    mv ffmpeg-*-arm64-static/ffmpeg /opt/bin/ffmpeg && \
    mv ffmpeg-*-arm64-static/ffprobe /opt/bin/ffprobe && \
    chmod +x /opt/bin/ffmpeg /opt/bin/ffprobe && \
    rm -rf /tmp/ffmpeg*

# Verify FFmpeg installation
RUN /opt/bin/ffmpeg -version && /opt/bin/ffprobe -version

# Copy and install Python dependencies
COPY video-segmentation/requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r requirements.txt

# Copy shared layer utilities
COPY layers/shared/python/ /opt/python/

# Copy Lambda function code
COPY video-segmentation/handler.py ${LAMBDA_TASK_ROOT}/

# Lambda function handler
CMD ["handler.lambda_handler"]
