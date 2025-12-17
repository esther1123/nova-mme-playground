# Use AWS Lambda Python 3.11 base image
FROM public.ecr.aws/lambda/python:3.11

# Install system dependencies for Pillow, pdf2image, and FFmpeg
RUN yum install -y \
    poppler-utils \
    libjpeg-turbo \
    libtiff \
    freetype \
    lcms2 \
    libwebp \
    openjpeg2 \
    fontconfig \
    dejavu-sans-fonts \
    tar \
    xz \
    wget \
    && yum clean all

# Download and install FFmpeg static build (for ffmpeg and ffprobe)
# Use Docker's TARGETARCH to detect the correct architecture
ARG TARGETARCH
RUN mkdir -p /opt/bin && \
    if [ "$TARGETARCH" = "arm64" ]; then \
        FFMPEG_ARCH="arm64"; \
    else \
        FFMPEG_ARCH="amd64"; \
    fi && \
    echo "Building for architecture: $TARGETARCH, downloading ffmpeg-$FFMPEG_ARCH" && \
    wget https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-${FFMPEG_ARCH}-static.tar.xz -O /tmp/ffmpeg.tar.xz && \
    cd /tmp && \
    tar -xf ffmpeg.tar.xz && \
    mv ffmpeg-*-${FFMPEG_ARCH}-static/ffmpeg /opt/bin/ffmpeg && \
    mv ffmpeg-*-${FFMPEG_ARCH}-static/ffprobe /opt/bin/ffprobe && \
    chmod +x /opt/bin/ffmpeg /opt/bin/ffprobe && \
    rm -rf /tmp/ffmpeg*

# Verify ffmpeg and ffprobe installation
RUN /opt/bin/ffmpeg -version && /opt/bin/ffprobe -version

# Upgrade pip for better dependency resolution
RUN pip install --no-cache-dir --upgrade pip

# Copy and install Python dependencies (reuse upload requirements)
COPY upload/requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt

# Copy shared utilities from layer
COPY layers/shared/python/*.py ${LAMBDA_TASK_ROOT}/

# Copy function code
COPY process-upload/handler.py ${LAMBDA_TASK_ROOT}/

# Set the CMD to your handler
CMD ["handler.lambda_handler"]
