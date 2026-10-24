"""Lossless WebP adaptation for inline images sent to the VLM gateway."""
import sys
sys.dont_write_bytecode = True
import base64
from io import BytesIO
import json
import warnings
from PIL import Image, ImageOps
from inputs import MAX_IMAGE_BYTES, MAX_INPUT_PIXELS


def webp_to_png_url(value):
    if not isinstance(value, str) or not value.lower().startswith('data:image/webp;'):
        return value
    header, separator, encoded = value.partition(',')
    if not separator or header.lower() != 'data:image/webp;base64':
        raise ValueError('WebP images require a base64 data URL')
    if len(encoded) > (MAX_IMAGE_BYTES + 2) // 3 * 4:
        raise ValueError('Each WebP image must contain at most 10 MiB')
    try:
        raw = base64.b64decode(encoded, validate=True)
        if not raw or len(raw) > MAX_IMAGE_BYTES:
            raise ValueError('Each WebP image must contain 1..10485760 bytes')
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as source:
                if source.format != 'WEBP':
                    raise ValueError('image/webp data must contain a WebP image')
                if source.width * source.height > MAX_INPUT_PIXELS:
                    raise ValueError('WebP images must contain at most 16777216 pixels')
                # Decode the first frame, preserve orientation, and keep every
                # alpha value. Never flatten onto a background or resize.
                source.load()
                image = ImageOps.exif_transpose(source).convert('RGBA')
                output = BytesIO()
                image.save(output, format='PNG')
    except (OSError, SyntaxError, Image.DecompressionBombWarning, Image.DecompressionBombError) as exc:
        raise ValueError('Invalid or oversized WebP image') from exc
    return 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode('ascii')


def normalize_chat_images(content):
    # Keep ordinary requests byte-identical, including upstream handling of
    # malformed JSON. Only OpenAI image_url content parts are adapted.
    try:
        body = json.loads(content)
    except (ValueError, UnicodeError):
        return content
    if not isinstance(body, dict) or not isinstance(body.get('messages'), list):
        return content
    changed = False
    for message in body['messages']:
        if not isinstance(message, dict) or not isinstance(message.get('content'), list):
            continue
        for part in message['content']:
            if not isinstance(part, dict) or part.get('type') != 'image_url':
                continue
            image = part.get('image_url')
            if isinstance(image, dict):
                original = image.get('url')
                converted = webp_to_png_url(original)
                if converted != original:
                    image['url'] = converted
                    changed = True
            elif isinstance(image, str):
                converted = webp_to_png_url(image)
                if converted != image:
                    part['image_url'] = converted
                    changed = True
    return json.dumps(body, ensure_ascii=False).encode('utf-8') if changed else content
