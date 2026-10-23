"""Shared public image capabilities; recommendations do not restrict valid sizes."""
MAX_REFERENCE_IMAGES = 2
REFERENCE_PROMPT_GUIDANCE = (
    'For reference-image input, describe the desired result in very detailed terms: '
    'identify each source image and its role, specify which objects and features to preserve, '
    'their spatial relationship, and the shared scene, perspective and lighting. '
    'Detailed instructions improve the chance of a good result but do not guarantee faithful identities.'
)


def validate_reference_input(body):
    """Never silently discard image conditioning on the text-only endpoint."""
    fields = [key for key in ('image', 'images', 'reference_images') if body.get(key) is not None]
    count = sum(len(body[key]) if isinstance(body[key], list) else 1 for key in fields)
    if count > MAX_REFERENCE_IMAGES:
        return fields[0], f'At most {MAX_REFERENCE_IMAGES} reference images are allowed in total'
    if count:
        return fields[0], 'Use POST /v1/images/edits for reference-image input. ' + REFERENCE_PROMPT_GUIDANCE
    return None


OUTPUT_TYPES = {'png': 'image/png', 'jpeg': 'image/jpeg', 'webp': 'image/webp'}
RECOMMENDED_SIZES = (
    '384x384', '512x512', '768x768', '1024x1024',
    '384x512', '512x384', '512x768', '768x512',
    '512x1024', '1024x512', '640x960', '960x640',
    '576x1024', '1024x576', '768x1024', '1024x768',
)


def capabilities(reference_supported=True):
    """Return fresh JSON-compatible metadata, independent of CUDA/model loading."""
    return dict(reference_images=dict(supported=reference_supported, max_images=MAX_REFERENCE_IMAGES,
                                      endpoint='/v1/images/edits', input_formats=['png', 'jpeg', 'webp'],
                                      max_input_edge=512,
                                      prompt_guidance=REFERENCE_PROMPT_GUIDANCE),
                output_formats=list(OUTPUT_TYPES), recommended_sizes=list(RECOMMENDED_SIZES),
                default_output_format='png', response_formats=['b64_json', 'url'],
                dimension_limits=dict(min=256, max=2048, multiple_of=32),
                encoding=dict(png='unchanged', jpeg='quality 95, 4:4:4, white alpha matte',
                              webp='lossless, exact alpha'),
                ignored_fields=['quality', 'style', 'background', 'output_compression',
                                'moderation', 'user', 'stream'])
