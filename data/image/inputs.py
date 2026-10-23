"""Bounded, local-only decoding for OpenAI image-edit uploads and data URLs."""
import sys
sys.dont_write_bytecode = True
import base64
from io import BytesIO
import re
import warnings
from PIL import Image, ImageOps
from contract import MAX_REFERENCE_IMAGES

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_EDIT_BODY_BYTES = 30 * 1024 * 1024
MAX_INPUT_PIXELS = 16 * 1024 * 1024


def decode_image(data):
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise ValueError('Each reference image must contain 1..10485760 bytes')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as source:
                if source.format not in ('PNG', 'JPEG', 'WEBP'):
                    raise ValueError('Reference images must be PNG, JPEG or WebP')
                if source.width * source.height > MAX_INPUT_PIXELS or min(source.size) < 16:
                    raise ValueError('Reference images require edges >=16 and at most 16777216 pixels')
                source.load()
                image = ImageOps.exif_transpose(source).convert('RGBA')
                rgb = Image.new('RGB', image.size, 'white')
                rgb.paste(image, mask=image.getchannel('A'))
                # Bound reference token cost independently of output resolution.
                rgb.thumbnail((512, 512), Image.Resampling.LANCZOS)
                width, height = (x // 16 * 16 for x in rgb.size)
                if not width or not height:
                    raise ValueError('Reference aspect ratio is too extreme for a 512-pixel longest edge')
                return rgb.resize((width, height), Image.Resampling.LANCZOS)
    except (OSError, SyntaxError, Image.DecompressionBombWarning, Image.DecompressionBombError) as exc:
        raise ValueError('Invalid or oversized reference image') from exc


def decode_data_url(value):
    if not isinstance(value, str):
        raise ValueError('image_url must be a base64 image data URL')
    match = re.fullmatch(r'data:image/(?:png|jpeg|webp);base64,([A-Za-z0-9+/=]+)', value)
    if not match or len(match[1]) > (MAX_IMAGE_BYTES + 2) // 3 * 4:
        raise ValueError('Use a PNG/JPEG/WebP base64 data URL; remote URLs and file IDs are unsupported')
    try:
        return base64.b64decode(match[1], validate=True)
    except ValueError as exc:
        raise ValueError('Invalid reference-image base64') from exc


def json_references(body):
    images = body.get('images')
    if not isinstance(images, list) or not 1 <= len(images) <= MAX_REFERENCE_IMAGES:
        raise ValueError('images must contain one or two reference images')
    data = []
    for image in images:
        if not isinstance(image, dict) or 'file_id' in image or set(image) != {'image_url'}:
            raise ValueError('Each images entry must contain only image_url with a base64 data URL')
        data.append(decode_data_url(image['image_url']))
    return data
