"""Retain PDF page order and use local OCR for pages without a text layer."""
from io import BytesIO
import time

from PIL import Image
from pypdf import PdfReader
from services.template_documents.source_pdf import ocr_image
from services.template_documents.source_pdf_text import pdf_text_pages
from services.template_search.preview import render_pdf_page


def extract(raw):
    if not raw.startswith(b'%PDF-'):
        raise ValueError('PDF 文件签名无效')
    try:
        reader = PdfReader(BytesIO(raw), strict=True)
        if reader.is_encrypted:
            raise ValueError('PDF 已加密，请解密后上传')
        count = len(reader.pages)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('PDF 无法读取，请重新导出') from exc
    if not count:
        raise ValueError('PDF 没有页面')
    pages = pdf_text_pages(raw, count)
    deadline = time.monotonic() + 145
    for index, page in enumerate(pages):
        if page.strip():
            continue
        remaining = deadline - time.monotonic()
        if remaining < 1:
            raise ValueError('扫描页识别超时，请将 PDF 拆分后上传')
        try:
            image = render_pdf_page(raw, index+1, timeout_seconds=min(15,remaining))
            with Image.open(BytesIO(image)) as preview:
                if preview.convert('L').getextrema()[0] >= 250:
                    continue  # Preserve the blank page in the ordered page sequence.
            pages[index] = ocr_image(image,deadline)
            if not pages[index].strip():
                raise ValueError('OCR 未识别到文字')
        except (ValueError,RuntimeError,TimeoutError,OSError) as exc:
            raise ValueError(f'PDF 第 {index+1} 页识别失败，请提供含文字的版本') from exc
    if not any(p.strip() for p in pages):
        raise ValueError('PDF 未识别到正文，请提供含文字的版本')
    return '\n\n'.join(f'第 {i} 页\n{v}' for i,v in enumerate(pages,1))
