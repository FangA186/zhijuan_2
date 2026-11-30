"""Navigation thumbnail sheet; original per-page evidence remains untouched."""
import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('pages', nargs='+')
    args = parser.parse_args()
    width, height, columns = 480, 710, 2
    canvas = Image.new('RGB', (width*columns, height*math.ceil(len(args.pages)/columns)), '#e3e6ea')
    draw = ImageDraw.Draw(canvas)
    for index, source in enumerate(map(Path, args.pages)):
        with Image.open(source) as image:
            image = image.convert('RGB')
            image.thumbnail((width-16, height-40))
            x, y = (index % columns)*width+8, (index // columns)*height+32
            canvas.paste(image, (x,y))
            draw.text((x, y-24), f'Page {index+1}: {source.name}', fill='black')
    canvas.save(args.output)


if __name__ == '__main__':
    main()
