# Use AWS Lambda Python 3.11 base image
FROM public.ecr.aws/lambda/python:3.11

# Install system dependencies for Pillow and pdf2image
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
    && yum clean all

# Copy and install Python dependencies (reuse upload requirements)
COPY upload/requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt

# Copy shared utilities from layer
COPY layers/shared/python/*.py ${LAMBDA_TASK_ROOT}/

# Copy function code
COPY process-upload/handler.py ${LAMBDA_TASK_ROOT}/

# Set the CMD to your handler
CMD ["handler.lambda_handler"]
