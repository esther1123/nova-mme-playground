"""
Asset processing and metadata extraction module
"""
from typing import Dict, Any, Optional, Tuple
import io
import os


def extract_metadata(file_path: str, asset_type: str) -> Dict[str, Any]:
    """
    Extract metadata from asset file based on type

    Args:
        file_path: Path to the file
        asset_type: Type of asset ('image', 'video', 'audio', 'document')

    Returns:
        Dictionary containing metadata

    Raises:
        Exception: If metadata extraction fails
    """
    try:
        if asset_type == 'image':
            return extract_image_metadata(file_path)
        elif asset_type == 'video':
            return extract_video_metadata(file_path)
        elif asset_type == 'audio':
            return extract_audio_metadata(file_path)
        elif asset_type == 'document':
            return extract_document_metadata(file_path)
        else:
            raise ValueError(f'Unsupported asset type: {asset_type}')
    except Exception as e:
        print(f'Error extracting metadata: {str(e)}')
        # Return minimal metadata
        return get_basic_metadata(file_path)


def extract_image_metadata(file_path: str) -> Dict[str, Any]:
    """
    Extract metadata from image file

    Args:
        file_path: Path to image file

    Returns:
        Image metadata
    """
    try:
        from PIL import Image

        with Image.open(file_path) as img:
            metadata = {
                'width': img.width,
                'height': img.height,
                'format': img.format,
                'mode': img.mode,
            }

            # Add file size
            metadata['fileSize'] = os.path.getsize(file_path)

            return metadata

    except Exception as e:
        print(f'Error extracting image metadata: {str(e)}')
        return get_basic_metadata(file_path)


def extract_video_metadata(file_path: str) -> Dict[str, Any]:
    """
    Extract metadata from video file

    Args:
        file_path: Path to video file

    Returns:
        Video metadata
    """
    try:
        import ffmpeg

        probe = ffmpeg.probe(file_path)
        video_info = next((s for s in probe['streams'] if s['codec_type'] == 'video'), None)

        if not video_info:
            raise ValueError('No video stream found')

        metadata = {
            'duration': float(probe['format'].get('duration', 0)),
            'width': video_info.get('width'),
            'height': video_info.get('height'),
            'resolution': f"{video_info.get('width')}x{video_info.get('height')}",
            'codec': video_info.get('codec_name'),
            'fps': eval(video_info.get('r_frame_rate', '0/1')),
            'bitrate': int(probe['format'].get('bit_rate', 0)),
            'fileSize': os.path.getsize(file_path),
        }

        return metadata

    except Exception as e:
        print(f'Error extracting video metadata: {str(e)}')
        return get_basic_metadata(file_path)


def extract_audio_metadata(file_path: str) -> Dict[str, Any]:
    """
    Extract metadata from audio file

    Args:
        file_path: Path to audio file

    Returns:
        Audio metadata
    """
    try:
        import ffmpeg

        probe = ffmpeg.probe(file_path)
        audio_info = next((s for s in probe['streams'] if s['codec_type'] == 'audio'), None)

        if not audio_info:
            raise ValueError('No audio stream found')

        metadata = {
            'duration': float(probe['format'].get('duration', 0)),
            'codec': audio_info.get('codec_name'),
            'sampleRate': int(audio_info.get('sample_rate', 0)),
            'bitrate': int(probe['format'].get('bit_rate', 0)),
            'channels': int(audio_info.get('channels', 0)),
            'fileSize': os.path.getsize(file_path),
        }

        return metadata

    except Exception as e:
        print(f'Error extracting audio metadata: {str(e)}')
        return get_basic_metadata(file_path)


def extract_document_metadata(file_path: str) -> Dict[str, Any]:
    """
    Extract metadata from document file

    Args:
        file_path: Path to document file

    Returns:
        Document metadata
    """
    try:
        file_ext = os.path.splitext(file_path)[1].lower()

        metadata = {
            'format': file_ext[1:] if file_ext else 'unknown',
            'fileSize': os.path.getsize(file_path),
        }

        # Try to extract page count for PDF
        if file_ext == '.pdf':
            try:
                from PyPDF2 import PdfReader
                with open(file_path, 'rb') as f:
                    pdf = PdfReader(f)
                    metadata['pages'] = len(pdf.pages)
            except Exception as e:
                print(f'Error reading PDF: {str(e)}')
                metadata['pages'] = None

        return metadata

    except Exception as e:
        print(f'Error extracting document metadata: {str(e)}')
        return get_basic_metadata(file_path)


def get_basic_metadata(file_path: str) -> Dict[str, Any]:
    """
    Get basic file metadata (fallback when specific extraction fails)

    Args:
        file_path: Path to file

    Returns:
        Basic metadata
    """
    try:
        return {
            'fileSize': os.path.getsize(file_path),
            'format': os.path.splitext(file_path)[1][1:] if os.path.splitext(file_path)[1] else 'unknown',
        }
    except Exception:
        return {}


def get_mime_type(file_path: str) -> str:
    """
    Get MIME type for a file based on extension

    Args:
        file_path: Path to file

    Returns:
        MIME type string
    """
    import mimetypes

    mime_type, _ = mimetypes.guess_type(file_path)
    return mime_type or 'application/octet-stream'


def validate_file_size(file_size: int, asset_type: str) -> bool:
    """
    Validate file size based on asset type

    Args:
        file_size: File size in bytes
        asset_type: Type of asset

    Returns:
        True if valid, False otherwise
    """
    size_limits = {
        'image': 10 * 1024 * 1024,      # 10 MB
        'document': 50 * 1024 * 1024,   # 50 MB
        'audio': 100 * 1024 * 1024,     # 100 MB
        'video': 500 * 1024 * 1024,     # 500 MB
    }

    limit = size_limits.get(asset_type, 10 * 1024 * 1024)
    return file_size <= limit


def get_pdf_page_count(pdf_content: bytes) -> int:
    """
    Get the number of pages in a PDF

    Args:
        pdf_content: PDF file bytes

    Returns:
        Number of pages in the PDF
    """
    try:
        from PyPDF2 import PdfReader

        pdf_file = io.BytesIO(pdf_content)
        pdf = PdfReader(pdf_file)
        return len(pdf.pages)
    except Exception as e:
        print(f'Error getting PDF page count: {str(e)}')
        raise


def convert_pdf_to_image(pdf_content: bytes, page_number: int = 1, dpi: int = 200, output_format: str = 'png') -> Tuple[bytes, str]:
    """
    Convert PDF page to image using pdf2image
    Returns PNG format by default for lossless quality

    Args:
        pdf_content: PDF file bytes
        page_number: Page number to convert (1-based, default: 1 for first page)
        dpi: DPI for rendering (default 200)
        output_format: Output format ('jpeg' or 'png', default: 'png' for lossless quality)

    Returns:
        Tuple of (image_bytes, format)
    """
    try:
        from pdf2image import convert_from_bytes
        from PIL import Image

        # Convert specified page to image
        images = convert_from_bytes(
            pdf_content,
            dpi=dpi,
            first_page=page_number,
            last_page=page_number,
            fmt='png'  # pdf2image internal format
        )

        if not images:
            raise ValueError(f'No pages found in PDF or could not convert page {page_number}')

        # Get the page image
        img = images[0]

        # Convert to requested format
        img_bytes = io.BytesIO()
        if output_format.lower() == 'jpeg':
            # Convert RGBA to RGB if necessary (JPEG doesn't support transparency)
            if img.mode in ('RGBA', 'LA', 'P'):
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                img = background
            img.save(img_bytes, format='JPEG', quality=95)
            return img_bytes.getvalue(), 'jpeg'
        else:
            # PNG format (lossless)
            img.save(img_bytes, format='PNG')
            img_bytes.seek(0)
            return img_bytes.read(), 'png'

    except Exception as e:
        print(f'Error converting PDF page {page_number} to image: {str(e)}')
        raise


def create_thumbnail(image_bytes: bytes, max_size: Tuple[int, int] = (300, 300)) -> bytes:
    """
    Create a thumbnail from image bytes
    Returns JPEG format for faster loading in UI

    Args:
        image_bytes: Original image bytes
        max_size: Maximum size for thumbnail (width, height)

    Returns:
        Thumbnail image bytes (JPEG format)
    """
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(image_bytes))
        img.thumbnail(max_size, Image.Resampling.LANCZOS)

        # Convert to JPEG for smaller file size (faster loading)
        thumb_bytes = io.BytesIO()
        img.convert('RGB').save(thumb_bytes, format='JPEG', quality=85, optimize=True)
        thumb_bytes.seek(0)

        return thumb_bytes.read()
    except Exception as e:
        print(f'Error creating thumbnail: {str(e)}')
        raise


def extract_text_from_docx(docx_content: bytes) -> str:
    """
    Extract text from DOCX file

    Args:
        docx_content: DOCX file bytes

    Returns:
        Extracted text as string
    """
    import tempfile
    from docx import Document

    try:
        # Create temporary file for DOCX
        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as docx_file:
            docx_file.write(docx_content)
            docx_path = docx_file.name

        try:
            # Load DOCX document
            doc = Document(docx_path)

            # Extract text from paragraphs
            paragraphs = []
            for para in doc.paragraphs:
                text = para.text.strip()
                if text:
                    paragraphs.append(text)

            return '\n\n'.join(paragraphs)

        finally:
            # Clean up temporary file
            if os.path.exists(docx_path):
                os.unlink(docx_path)

    except Exception as e:
        print(f'Error extracting text from DOCX: {str(e)}')
        raise


def process_document_for_embedding(content: bytes, filename: str) -> Tuple[Any, str]:
    """
    Process document for embedding generation

    - PDF: Convert to image (DOCUMENT_IMAGE embedding)
    - DOCX/TXT/MD: Extract text (TEXT embedding)

    Supported formats: .pdf, .docx, .txt, .md

    Args:
        content: Document file bytes
        filename: Original filename

    Returns:
        Tuple of (processed_content, content_type)
        - For PDF: (image_bytes, 'document')  # Will use DOCUMENT_IMAGE embedding
        - For DOCX/TXT/MD: (text_string, 'text')  # Will use TEXT embedding
    """
    file_ext = os.path.splitext(filename)[1].lower()

    if file_ext == '.pdf':
        # PDF: Convert to image for DOCUMENT_IMAGE embedding
        print(f'Converting PDF to image for DOCUMENT_IMAGE embedding: {filename}')
        image_bytes, _ = convert_pdf_to_image(content)
        return image_bytes, 'document'  # Use 'document' type for DOCUMENT_IMAGE detail level

    elif file_ext == '.docx':
        # DOCX: Extract text for TEXT embedding
        print(f'Extracting text from DOCX for TEXT embedding: {filename}')
        text = extract_text_from_docx(content)
        return text, 'text'

    elif file_ext in ['.txt', '.md']:
        # TXT/MD: Decode text for TEXT embedding
        print(f'Processing text file for TEXT embedding: {filename}')
        try:
            # Try UTF-8 first, fallback to latin-1
            try:
                text = content.decode('utf-8')
            except UnicodeDecodeError:
                text = content.decode('latin-1')
            return text, 'text'
        except Exception as e:
            print(f'Error decoding text file: {str(e)}')
            raise

    else:
        raise ValueError(f'Unsupported document format: {file_ext}. Supported formats: .pdf, .docx, .txt, .md')
