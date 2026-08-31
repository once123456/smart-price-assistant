from PIL import Image

from .weights import get_rembg_session


def extract_subject(img: Image.Image) -> Image.Image:
    from rembg import remove

    session = get_rembg_session()
    rgba = remove(img, session=session)
    bg = Image.new("RGB", rgba.size, (255, 255, 255))
    bg.paste(rgba, mask=rgba.split()[3])
    return bg
