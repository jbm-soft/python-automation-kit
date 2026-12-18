from __future__ import annotations

import os
from pathlib import Path
import struct
import io


def generate_icon(output_path: str, *, force: bool = False) -> str:
    """
    assets/app_icon.ico 파일을 생성합니다.

    - Pillow로 간단한 그래픽 아이콘을 만들며, EXE 파일 아이콘으로도 사용할 수 있습니다.
    - 기본 생성은 "없으면 생성"이고, force=True이면 항상 재생성합니다.
    """

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    if output.exists() and not force:
        return str(output)

    # Pillow는 빌드/아이콘 생성 시에만 필요하도록 requirements에 포함했습니다.
    from PIL import Image, ImageDraw

    # Windows 탐색기에서 잘 보이도록 일반적인 ICO 크기들을 포함합니다.
    sizes = [256, 128, 64, 48, 32, 16]

    def make_image(size: int):
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # 세로 그라데이션
        top = (16, 42, 88, 255)  # dark blue
        bottom = (38, 190, 170, 255)  # teal
        for y in range(size):
            t = y / max(1, size - 1)
            r = int(top[0] * (1 - t) + bottom[0] * t)
            g = int(top[1] * (1 - t) + bottom[1] * t)
            b = int(top[2] * (1 - t) + bottom[2] * t)
            draw.line([(0, y), (size, y)], fill=(r, g, b, 255))

        # 투명 패널(가벼운 대비)
        pad = int(size * 0.10)
        panel = (pad, pad, size - pad, size - pad)
        draw.rounded_rectangle(panel, radius=int(size * 0.20), fill=(255, 255, 255, 28))
        draw.rounded_rectangle(panel, radius=int(size * 0.20), outline=(255, 255, 255, 50), width=max(1, int(size * 0.02)))

        # 중앙 '티켓' 도형(깔끔한 그래픽)
        cx = size // 2
        cy = size // 2
        ticket_w = int(size * 0.56)
        ticket_h = int(size * 0.52)
        left = cx - ticket_w // 2
        top_y = cy - ticket_h // 2
        right = cx + ticket_w // 2
        bottom_y = cy + ticket_h // 2

        corner = max(6, int(size * 0.10))
        ticket_radius = corner
        ticket_fill = (255, 255, 255, 210)
        ticket_outline = (10, 45, 95, 160)

        draw.rounded_rectangle(
            (left, top_y, right, bottom_y),
            radius=ticket_radius,
            fill=ticket_fill,
            outline=ticket_outline,
            width=max(2, int(size * 0.03)),
        )

        # 중앙 가로선 느낌
        y_mid = cy
        line_color = (10, 45, 95, 110)
        draw.line([(left + 10, y_mid), (right - 10, y_mid)], fill=line_color, width=max(2, int(size * 0.02)))

        # 티켓 좌/우 반원 '펀치' 효과
        punch_r = max(4, int(size * 0.06))
        punch_gap = max(8, int(size * 0.06))
        for sign in (-1, 1):
            px = cx + sign * (ticket_w // 2)
            draw.ellipse(
                (px - punch_r, cy - punch_r - punch_gap // 2, px + punch_r, cy + punch_r - punch_gap // 2),
                fill=(0, 0, 0, 0),
                outline=(10, 45, 95, 130),
                width=max(2, int(size * 0.02)),
            )

        # 별/스파클 포인트
        sparkle = (255, 255, 255, 220)
        star_points = [
            (cx, top_y - int(size * 0.06)),
            (right + int(size * 0.05), cy - int(size * 0.10)),
            (right - int(size * 0.08), bottom_y + int(size * 0.07)),
            (left + int(size * 0.08), bottom_y + int(size * 0.07)),
            (left - int(size * 0.05), cy - int(size * 0.10)),
        ]
        dot_r = max(2, int(size * 0.04))
        for x, y in star_points:
            draw.ellipse((x - dot_r, y - dot_r, x + dot_r, y + dot_r), fill=sparkle)

        # 하단 음영(입체감)
        shadow = (0, 0, 0, 60)
        draw.rounded_rectangle(
            (left + int(size * 0.02), top_y + int(size * 0.02), right + int(size * 0.02), bottom_y + int(size * 0.02)),
            radius=ticket_radius,
            outline=shadow,
            width=max(2, int(size * 0.02)),
        )

        return img

    images = [make_image(s) for s in sizes]

    # Pillow 빌드에 따라 ICO 저장 인코더가 없을 수 있으므로,
    # ICO 포맷을 직접 바이너리로 작성합니다. (각 이미지 데이터는 PNG로 내장)
    # ICO 헤더: reserved(2) + type(2=1 for icon) + count(2)
    # 디렉토리 엔트리 1개당 16바이트:
    # width(1), height(1), color_count(1), reserved(1), planes(2), bit_count(2),
    # bytes_in_res(4), image_offset(4)
    png_blobs: list[tuple[int, bytes]] = []
    for s, img in zip(sizes, images, strict=True):
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_blobs.append((s, buf.getvalue()))

    count = len(png_blobs)
    header_size = 6
    dir_size = 16 * count
    offset = header_size + dir_size

    with open(output, "wb") as f:
        # ICO Header
        f.write(struct.pack("<HHH", 0, 1, count))

        # Directory Entries
        for s, png_bytes in png_blobs:
            width = 0 if s >= 256 else s
            height = 0 if s >= 256 else s
            color_count = 0
            reserved = 0
            planes = 1
            bit_count = 32
            bytes_in_res = len(png_bytes)
            image_offset = offset

            f.write(
                struct.pack(
                    "<BBBBHHII",
                    width,
                    height,
                    color_count,
                    reserved,
                    planes,
                    bit_count,
                    bytes_in_res,
                    image_offset,
                )
            )
            offset += bytes_in_res

        # Image Data (PNG blobs)
        for _s, png_bytes in png_blobs:
            f.write(png_bytes)

    return str(output)


if __name__ == "__main__":
    # repo root/assets/app_icon.ico
    repo_root = Path(__file__).resolve().parent.parent
    icon_path = repo_root / "assets" / "app_icon.ico"
    path = generate_icon(str(icon_path), force=False)
    print(f"ICON generated: {path}")

