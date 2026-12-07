#!/usr/bin/env python3
"""FeedGrid OG 이미지(1200x630) 생성."""
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
W, H = 1200, 630

SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf"
SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.otf"


def font(path, size):
    return ImageFont.truetype(path, size)


def main():
    img = Image.new("RGB", (W, H), (12, 13, 16))
    d = ImageDraw.Draw(img)

    # 배경 글로우
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W * 0.55, -260, W * 1.15, 380], fill=(96, 34, 26))
    gd.ellipse([-200, 120, 420, 700], fill=(28, 34, 46))
    glow = glow.filter(ImageFilter.GaussianBlur(140))
    img = Image.blend(img, Image.blend(img, glow, 0.55), 0.85)
    d = ImageDraw.Draw(img)

    # 좌측 텍스트
    x = 76
    d.text((x, 78), "FEEDGRID", font=font(SANS, 26), fill=(255, 106, 77))
    d.text((x, 132), "인스타 피드 9컷", font=font(SERIF, 74), fill=(242, 237, 228))
    d.text((x, 222), "그리드 · 톤앤매너 시뮬레이터", font=font(SERIF, 46), fill=(230, 211, 182))
    d.text((x, 306), "사진 9장을 올리기 전에, 피드 전체를 먼저 봅니다.", font=font(SANS, 27), fill=(185, 179, 168))
    d.text((x, 348), "프리셋 5종으로 톤 통일 · 통일성 점수 100점 진단", font=font(SANS, 24), fill=(140, 135, 127))
    d.text((x, 384), "보정된 9컷 1080px ZIP 한 번에", font=font(SANS, 24), fill=(140, 135, 127))

    # 태그
    tags = ["무료", "회원가입 없음", "사진은 브라우저에서만"]
    tx = x
    for t in tags:
        f = font(SANS, 21)
        tw = d.textlength(t, font=f)
        d.rounded_rectangle([tx, 452, tx + tw + 34, 500], radius=24, outline=(70, 68, 64), width=2)
        d.text((tx + 17, 463), t, font=f, fill=(200, 194, 184))
        tx += tw + 46

    # 우측 3x3 그리드 카드
    gx, gy, cell, gap = 706, 96, 146, 6
    panel_w = cell * 3 + gap * 2
    d.rounded_rectangle([gx - 22, gy - 22, gx + panel_w + 22, gy + panel_w + 44],
                        radius=26, fill=(24, 26, 32), outline=(46, 48, 54), width=2)
    # 상단 프로필 점
    d.ellipse([gx, gy - 6, gx + 34, gy + 28], fill=(52, 30, 26))
    d.ellipse([gx + 44, gy + 2, gx + 132, gy + 12], fill=(44, 40, 38))
    d.ellipse([gx + 44, gy + 20, gx + 190, gy + 28], fill=(34, 32, 32))

    files = [f"{i:02d}.jpg" for i in range(1, 10)]
    for i, f in enumerate(files):
        r, c = divmod(i, 3)
        p = os.path.join(ROOT, "assets", "demo", "vintage", f)
        im = Image.open(p).resize((cell, cell), Image.LANCZOS)
        im = im.point(lambda v: v * 0.9 + 12)
        img.paste(im, (gx + c * (cell + gap), gy + 40 + r * (cell + gap)))

    # 오른쪽 아래 점수 배지
    bx, by = gx + panel_w - 96, gy + 40 + panel_w - 66
    d.rounded_rectangle([bx, by, bx + 118, by + 52], radius=26, fill=(255, 106, 77))
    d.text((bx + 22, by + 10), "92점", font=font(SANS, 26), fill=(26, 13, 10))

    d.text((76, 556), "feedsim.kr".replace("feedsim.kr", "lewis4800.github.io/feedgrid-mvp"), font=font(SANS, 22), fill=(120, 116, 110))

    out = os.path.join(ROOT, "assets", "og.png")
    img.save(out, optimize=True)
    print("saved", out)


if __name__ == "__main__":
    main()
