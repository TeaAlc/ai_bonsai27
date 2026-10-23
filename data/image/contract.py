"""Shared public image capabilities; recommendations do not restrict valid sizes."""
OUTPUT_TYPES = {'png': 'image/png', 'jpeg': 'image/jpeg', 'webp': 'image/webp'}
RECOMMENDED_SIZES = (
    '384x384', '512x512', '768x768', '1024x1024',
    '384x512', '512x384', '512x768', '768x512',
    '512x1024', '1024x512', '640x960', '960x640',
    '576x1024', '1024x576', '768x1024', '1024x768',
)


def capabilities():
    """Return fresh JSON-compatible metadata, independent of CUDA/model loading."""
    return dict(output_formats=list(OUTPUT_TYPES), recommended_sizes=list(RECOMMENDED_SIZES),
                default_output_format='png', response_formats=['b64_json', 'url'],
                dimension_limits=dict(min=256, max=2048, multiple_of=32),
                encoding=dict(png='unchanged', jpeg='quality 95, 4:4:4, white alpha matte',
                              webp='lossless, exact alpha'),
                ignored_fields=['quality', 'style', 'background', 'output_compression',
                                'moderation', 'user', 'stream'])
