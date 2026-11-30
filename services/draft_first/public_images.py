"""Export only approved visible pixels, never source EXIF/comments or animation."""
from io import BytesIO
from PIL import Image, ImageOps


def public_png(data):
    with Image.open(BytesIO(data)) as original:
        if original.width * original.height > 40_000_000:
            raise ValueError('题图像素尺寸超过限制')
        if getattr(original,'n_frames',1) != 1:
            raise ValueError('动画题图需先转换为明确的静态图片')
        oriented=ImageOps.exif_transpose(original)
        mode='RGBA' if 'A' in oriented.getbands() else 'RGB'
        clean=Image.new(mode,oriented.size)
        clean.paste(oriented.convert(mode))
        output=BytesIO();clean.save(output,format='PNG')
        return output.getvalue(),clean.width,clean.height
