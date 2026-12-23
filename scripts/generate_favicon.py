"""Generate the FocusGuard browser icon."""

from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'static' / 'favicon.ico'


def build_icon(size=64):
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle(
        (2, 2, size - 3, size - 3),
        radius=size // 5,
        fill=(45, 90, 122, 255),
        outline=(90, 168, 196, 255),
        width=max(1, size // 24),
    )

    center = size / 2
    scale = size / 64
    ring_box = (
        int(center - 17 * scale),
        int(center - 17 * scale),
        int(center + 17 * scale),
        int(center + 17 * scale),
    )
    draw.ellipse(ring_box, outline=(225, 247, 252, 255), width=max(2, int(3 * scale)))
    draw.ellipse(
        (
            int(center - 7 * scale),
            int(center - 7 * scale),
            int(center + 7 * scale),
            int(center + 7 * scale),
        ),
        fill=(201, 239, 248, 255),
    )

    for start, end in (
        ((12, 24), (22, 24)),
        ((42, 24), (52, 24)),
        ((12, 40), (22, 40)),
        ((42, 40), (52, 40)),
    ):
        draw.line(
            (
                int(start[0] * scale),
                int(start[1] * scale),
                int(end[0] * scale),
                int(end[1] * scale),
            ),
            fill=(90, 168, 196, 255),
            width=max(1, int(2 * scale)),
        )
    return image


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    icon = build_icon(64)
    icon.save(
        OUTPUT,
        format='ICO',
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64)],
    )
    print(f'Generated {OUTPUT}')


if __name__ == '__main__':
    main()
