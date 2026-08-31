import argparse
import sys
from pathlib import Path

from .config import get_enable_denoise
from .pipeline import prepare_subject, process_image
from .types import SubjectMode


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('image', type=Path)
    parser.add_argument('-o', '--output', type=Path, required=True)
    parser.add_argument(
        '--subject',
        choices=('rembg', 'none'),
        default='rembg',
    )
    parser.add_argument('--no-denoise', action='store_true')
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    if not args.image.is_file():
        sys.exit(1)

    try:
        from PIL import Image

        pil = Image.open(args.image).convert('RGB')
        if args.subject == 'none':
            img = pil
        else:
            enable_denoise = get_enable_denoise() and not args.no_denoise
            img, _, _ = prepare_subject(pil, args.subject, enable_denoise=enable_denoise)
    except (FileNotFoundError, OSError, ImportError):
        sys.exit(1)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.suffix.lower() in {'.jpg', '.jpeg'}:
        img.save(args.output, quality=95)
    else:
        img.save(args.output)


if __name__ == '__main__':
    main()
