"""Exact outside-frame PDF comparison plus bounded raster sampling diagnostics."""
from io import BytesIO
import hashlib
import math
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from pypdf import PdfReader
from services.template_search.preview import render_pdf_page


def pixel_hash(image):
    value = image.convert('RGB')
    return hashlib.sha256(str(value.size).encode() + value.tobytes()).hexdigest()


def image_occurrences(page, wanted):
    names = {}
    for name in page.images.keys():
        image = page.images[name].image
        key = pixel_hash(image)
        if key in wanted: names[str(name)] = key
    occurrences = []
    def operator(op, args, matrix, _text_matrix):
        if op != b'Do' or str(args[0]) not in names: return
        a,b,c,d,e,f = map(float, matrix)
        if b or c or a <= 0 or d <= 0: raise ValueError('NORMALIZATION_PDF_IMAGE_MATRIX_UNSUPPORTED')
        occurrences.append({'pixel_sha256': names[str(args[0])], 'relationship_id':wanted[names[str(args[0])]][0]['relationship_id'], 'rect_pt': [e,f,e+a,f+d]})
    page.extract_text(visitor_operand_before=operator)
    return occurrences


def compare_normalization_pdfs(source_pdf, normalized_pdf, normalized, manifest):
    source, actual = PdfReader(BytesIO(source_pdf)), PdfReader(BytesIO(normalized_pdf))
    from .native_source_normalization_signatures import optimized_image_signatures
    wanted = optimized_image_signatures(normalized, manifest, pixel_hash)
    rows, occurrences = [], []
    if len(source.pages) != len(actual.pages): raise ValueError('NORMALIZATION_PAGE_COUNT_CHANGED')
    for index,(original,page) in enumerate(zip(source.pages,actual.pages),1):
        sizes = [float(original.mediabox.width),float(original.mediabox.height)]
        if sizes != [float(page.mediabox.width),float(page.mediabox.height)]:
            raise ValueError('NORMALIZATION_PAGE_GEOMETRY_CHANGED')
        before = Image.open(BytesIO(render_pdf_page(source_pdf,index))).convert('RGB')
        after = Image.open(BytesIO(render_pdf_page(normalized_pdf,index))).convert('RGB')
        if before.size != after.size: raise ValueError('NORMALIZATION_RASTER_GEOMETRY_CHANGED')
        diff = ImageChops.difference(before,after)
        outside = diff.copy(); frames = image_occurrences(page,wanted)
        scale_x,scale_y = before.width/sizes[0],before.height/sizes[1]
        for frame in frames:
            x0,y0,x1,y1 = frame['rect_pt']
            box = (math.floor(x0*scale_x), math.floor((sizes[1]-y1)*scale_y),
                   math.ceil(x1*scale_x), math.ceil((sizes[1]-y0)*scale_y))
            left,right = before.crop(box),after.crop(box)
            mask1=left.convert('L').point(lambda value:255 if value<128 else 0)
            mask2=right.convert('L').point(lambda value:255 if value<128 else 0)
            missing=ImageChops.subtract(mask1,mask2.filter(ImageFilter.MaxFilter(3)))
            extra=ImageChops.subtract(mask2,mask1.filter(ImageFilter.MaxFilter(3)))
            frame.update(page=index,source_ink_pixels=mask1.histogram()[255],normalized_ink_pixels=mask2.histogram()[255],
                missing_ink_beyond_one_pixel=missing.histogram()[255],extra_ink_beyond_one_pixel=extra.histogram()[255])
            ImageDraw.Draw(outside).rectangle((box[0],box[1],box[2]-1,box[3]-1), fill='black')
        occurrences.extend(frames)
        rows.append({'page':index,'size_pt':sizes,'outside_changed_pixels':sum(outside.convert('L').histogram()[1:]),
            'raster_size_px':list(before.size),'dpi_xy':[scale_x*72,scale_y*72],
            'all_changed_pixels':sum(diff.convert('L').histogram()[1:]),'source_chars':len(original.extract_text()),
            'normalized_chars':len(page.extract_text()),'normalized_frames':frames})
    found={frame['pixel_sha256'] for frame in occurrences}
    return {'source_pdf_sha256':hashlib.sha256(source_pdf).hexdigest(),
        'normalized_pdf_sha256':hashlib.sha256(normalized_pdf).hexdigest(),'page_count':len(source.pages),
        'page_sizes_pt':[row['size_pt'] for row in rows],
        'all_registered_images_located':found==set(wanted),
        'registered_frame_count_matches':len(occurrences)==len(manifest['objects']),
        'algorithm':'native-normalization-equivalence.v1','rasterizer':'pdftoppm-scale-to-1600',
        'ink_threshold_8bit':128,'ink_sampling_tolerance_px':1,'outside_tolerance_px':0,
        'pages':rows,
        'status':'DIAGNOSTIC_ONLY','accepted':False}
