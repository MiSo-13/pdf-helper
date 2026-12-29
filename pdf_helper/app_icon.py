"""PDF Helper 전용 문서 병합 아이콘. 외부 이미지나 폰트를 사용하지 않는다."""
from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageDraw


def create_icon(size: int = 1024) -> Image.Image:
    """벡터 형태를 고해상도로 그려 작은 아이콘에서도 식별 가능하게 만든다."""
    if size < 1:
        raise ValueError("아이콘 크기는 양수여야 합니다.")
    canvas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((64, 64, 960, 960), radius=188, fill="#B91C32")
    # 뒤쪽 문서와 앞쪽 접힌 문서.
    draw.rounded_rectangle((210, 212, 638, 792), radius=46, fill="#F6A9B4")
    draw.polygon([(360, 154), (660, 154), (813, 307), (813, 840), (360, 840)],
                 fill="#FFFFFF")
    draw.polygon([(660, 154), (660, 307), (813, 307)], fill="#F4C9D0")
    # 문서의 텍스트 줄과 두 문서가 하나로 합쳐지는 형태.
    for top, right in ((390, 737), (468, 737), (546, 630)):
        draw.rounded_rectangle((430, top, right, top + 34), radius=17, fill="#A92A40")
    draw.rounded_rectangle((435, 640, 738, 765), radius=32, fill="#B91C32")
    draw.line([(482, 673), (535, 702), (598, 702)], fill="white", width=22, joint="curve")
    draw.line([(482, 731), (535, 702)], fill="white", width=22, joint="curve")
    draw.line([(598, 702), (682, 702)], fill="white", width=22)
    draw.polygon([(700, 702), (656, 664), (656, 740)], fill="white")
    if size == 1024:
        return canvas
    try:
        return canvas.resize((size, size), Image.Resampling.LANCZOS)
    finally:
        canvas.close()


def icon_png_bytes(size: int = 256) -> bytes:
    with create_icon(size) as image, BytesIO() as buffer:
        image.save(buffer, format="PNG")
        return buffer.getvalue()
