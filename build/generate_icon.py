#!/usr/bin/env python3
"""Generate a multi-resolution .ico icon for Private AI Copilot.

Creates a stylized "✦" (star/spark) icon in the app's signature
purple (#7c6aef) at multiple resolutions, then saves as .ico.

Usage:
    python build/generate_icon.py

Requires: Pillow (already in project dependencies)
"""

import sys
import math
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("ERROR: Pillow is required. Run: pip install Pillow")
    sys.exit(1)


# App branding colors
PURPLE = (124, 106, 239)       # #7c6aef - primary
DARK_BG = (30, 30, 34)         # #1e1e22 - background
LIGHT_PURPLE = (200, 184, 240) # #c8b8f0 - highlight
WHITE = (255, 255, 255)

# Icon sizes needed for Windows .ico
ICON_SIZES = [16, 24, 32, 48, 64, 128, 256]


def draw_spark(size: int) -> Image.Image:
    """Draw a 4-pointed star/spark shape."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    cx, cy = size // 2, size // 2
    outer_r = int(size * 0.42)
    inner_r = int(size * 0.12)

    # Draw a 4-pointed star
    points = []
    for i in range(8):
        angle = math.radians(i * 45 - 90)
        r = outer_r if i % 2 == 0 else inner_r
        x = cx + r * math.cos(angle)
        y = cy + r * math.sin(angle)
        points.append((x, y))

    # Glow layer (larger, semi-transparent)
    if size >= 32:
        glow_scale = 1.15
        glow_points = []
        for i in range(8):
            angle = math.radians(i * 45 - 90)
            r = int(outer_r * glow_scale) if i % 2 == 0 else int(inner_r * glow_scale)
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            glow_points.append((x, y))
        glow_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(glow_img)
        glow_color = (*PURPLE, 60)
        glow_draw.polygon(glow_points, fill=glow_color)
        glow_img = glow_img.filter(ImageFilter.GaussianBlur(radius=max(1, size // 16)))
        img = Image.alpha_composite(img, glow_img)
        draw = ImageDraw.Draw(img)

    # Main star body - gradient from purple to light purple
    draw.polygon(points, fill=(*PURPLE, 255))

    # Highlight on top-left
    if size >= 32:
        highlight_points = []
        for i in range(4):
            angle = math.radians(i * 90 - 135)
            r = int(inner_r * 1.8)
            x = cx + r * math.cos(angle) * 0.6
            y = cy + r * math.sin(angle) * 0.6
            highlight_points.append((x, y))
        draw.polygon(highlight_points, fill=(*LIGHT_PURPLE, 100))

    # Center dot
    dot_r = max(1, size // 16)
    draw.ellipse(
        [cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r],
        fill=(*WHITE, 200),
    )

    return img


def draw_with_border(size: int) -> Image.Image:
    """Draw the icon with a rounded dark background."""
    # Create base with rounded rect background
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Dark rounded background
    margin = max(1, size // 16)
    radius = max(2, size // 5)
    draw.rounded_rectangle(
        [margin, margin, size - margin - 1, size - margin - 1],
        radius=radius,
        fill=(*DARK_BG, 230),
    )

    # Draw the spark centered
    spark_size = int(size * 0.65)
    spark = draw_spark(spark_size)
    offset = (size - spark_size) // 2
    img.paste(spark, (offset, offset), spark)

    return img


def generate_ico(output_path: Path) -> None:
    """Generate the .ico file with multiple resolutions."""
    images = []

    for size in ICON_SIZES:
        if size <= 48:
            img = draw_spark(size)
        else:
            img = draw_with_border(size)
        images.append(img)

    # Save as .ico
    # The first image is the largest (256x256) for the icon
    images[0].save(
        output_path,
        format="ICO",
        sizes=[(s, s) for s in ICON_SIZES],
        append_images=images[1:],
    )
    print(f"[OK] Icon saved: {output_path} ({output_path.stat().st_size:,} bytes)")
    print(f"  Sizes: {', '.join(str(s) for s in ICON_SIZES)}")


def generate_png(output_path: Path, size: int = 256) -> None:
    """Generate a PNG version for documentation/web."""
    img = draw_with_border(size)
    img.save(output_path, format="PNG")
    print(f"[OK] PNG saved: {output_path}")


if __name__ == "__main__":
    # Need to import ImageFilter for the glow effect
    from PIL import ImageFilter

    build_dir = Path(__file__).parent
    icon_dir = build_dir / "icons"
    icon_dir.mkdir(exist_ok=True)

    ico_path = icon_dir / "app_icon.ico"
    png_path = icon_dir / "app_icon.png"

    generate_ico(ico_path)
    generate_png(png_path)

    print("\nDone! Use app_icon.ico in your PyInstaller spec and installer.")
