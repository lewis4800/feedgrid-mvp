#!/usr/bin/env python3
"""FeedGrid 데모 팩 3종 이미지 생성기 (v3).

9장씩 3팩(빈티지 레드 / 미니멀 베이지 카페 / 딥다크 뷰티)을 절차적으로 그려
assets/demo/<pack>/01..09.jpg 로 저장한다. 외부 사진 없이 앱을 즉시 체험시키기 위한 것.

스타일: 얕은 심도(배경 블러) + 부드러운 3D 셰이딩 + 필름 그레인 + 비네트.
"""
import os, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

W, H = 540, 675
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "demo")

PACKS = {
    "vintage": dict(wall=(62, 22, 24), wall2=(128, 44, 38), floor=(104, 34, 30),
                    light=(255, 200, 150), accent=(208, 138, 92)),
    "beige":   dict(wall=(210, 199, 182), wall2=(192, 179, 160), floor=(163, 146, 122),
                    light=(255, 250, 238), accent=(168, 146, 118)),
    "dark":    dict(wall=(9, 10, 13), wall2=(32, 36, 46), floor=(18, 20, 27),
                    light=(226, 236, 252), accent=(150, 162, 186)),
}


# ---------------------------------------------------------------- 기본 도구
def rnd_grid(w, h):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    return x, y


def backdrop(pal, seed, angle=200, spot=(0.5, 0.28, 0.9, 0.5), horizon=0.62, dob=5.0):
    """벽 + 바닥 + 빛 웅덩이. 배경은 살짝 아웃포커스."""
    rng = np.random.default_rng(seed)
    x, y = rnd_grid(W, H)
    xn, yn = x / (W - 1), y / (H - 1)
    a = math.radians(angle)
    t = xn * math.cos(a) + yn * math.sin(a)
    t = (t - t.min()) / (t.max() - t.min())
    wall = np.array(pal["wall"], np.float32)[None, None] * (1 - t[..., None]) + \
        np.array(pal["wall2"], np.float32)[None, None] * t[..., None]

    floor_col = np.array(pal["floor"], np.float32)
    fy = H * horizon
    fshade = np.clip((y - fy) / (H - fy), 0, 1)[..., None]
    floor = floor_col[None, None] * (1.0 - 0.25 * fshade)
    mask = (y >= fy)[..., None].astype(np.float32)
    arr = wall * (1 - mask) + floor * mask

    # 벽/바닥 경계 부드럽게
    edge = np.clip(1 - np.abs(y - fy) / 6.0, 0, 1)[..., None] * 0.35
    arr = arr * (1 - edge) + np.array(pal["light"], np.float32)[None, None] * edge * 0.5

    sx, sy, sr, strength = spot
    d = np.sqrt(((x - sx * W) / (sr * W)) ** 2 + ((y - sy * H) / (sr * H)) ** 2)
    arr *= (1 + strength * np.clip(1 - d, 0, 1) ** 1.5)[..., None]

    # 저주파 얼룩
    small = rng.normal(0, 1, (16, 12)).astype(np.float32)
    small = (small - small.min()) / (small.max() - small.min() + 1e-6)
    mot = np.array(Image.fromarray((small * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255
    arr *= (0.93 + 0.14 * mot[..., None])

    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    return img.filter(ImageFilter.GaussianBlur(dob))


def shade(mask, color, light=(-0.45, -0.8, 0.45), ambient=0.42, spec=0.35,
          gloss=22.0, height_blur=14, relief=7.0, opacity=255, rim=0.0, rim_color=(255, 250, 240)):
    """실루엣(mask)을 3D 셰이딩한 RGBA 물체로. mask: L 모드 Image."""
    a = np.array(mask, np.float32) / 255.0
    h = np.array(mask.filter(ImageFilter.GaussianBlur(height_blur)), np.float32) / 255.0
    gy, gx = np.gradient(h)
    nx, ny = -gx * relief, -gy * relief
    nz = np.ones_like(nx)
    n = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / n, ny / n, nz / n
    L = np.array(light, np.float32)
    L /= np.linalg.norm(L)
    diff = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
    Hv = np.array([L[0], L[1], L[2] + 1.0], np.float32)
    Hv /= np.linalg.norm(Hv)
    sp = np.clip(nx * Hv[0] + ny * Hv[1] + nz * Hv[2], 0, 1) ** gloss * spec
    sh = ambient + (1 - ambient) * diff
    col = np.array(color, np.float32)
    out = col[None, None, :] * sh[..., None] + 255.0 * sp[..., None]
    if rim:
        er = np.array(mask.filter(ImageFilter.MinFilter(7)), np.float32) / 255.0
        edge = np.clip(a - er, 0, 1)[..., None]
        out = out + edge * np.array(rim_color, np.float32)[None, None] * rim
    rgba = np.dstack([np.clip(out, 0, 255), a * opacity]).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def drop_shadow(base, mask, offset=(10, 14), blur=16, alpha=120, squash=1.0, scale=1.0):
    m = mask.copy()
    if scale != 1.0:
        nw, nh = int(W * scale), int(H * scale)
        m = m.resize((nw, nh), Image.LANCZOS).resize((W, H), Image.LANCZOS)
    if squash != 1.0:
        m = m.resize((W, int(H * squash)), Image.LANCZOS).resize((W, H), Image.LANCZOS)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh.paste((0, 0, 0, alpha), (int(offset[0]), int(offset[1])), m)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    out = base.convert("RGBA")
    out.alpha_composite(sh)
    return out.convert("RGB")


def put(base, obj, blur=0.0):
    if blur:
        obj = obj.filter(ImageFilter.GaussianBlur(blur))
    out = base.convert("RGBA")
    out.alpha_composite(obj)
    return out.convert("RGB")


class _MaskDraw:
    """fill 을 매번 쓰지 않아도 되도록 기본 fill=255 를 넣어 주는 프록시."""
    def __init__(self, d):
        self._d = d

    def __getattr__(self, name):
        fn = getattr(self._d, name)

        def call(*a, **kw):
            if kw.get("outline") is not None:
                if kw.get("outline") is None:
                    kw["outline"] = 255
            elif kw.get("fill") is None:
                kw["fill"] = 255
            return fn(*a, **kw)
        return call


def mask_from(draw_fn, blur=0.0):
    m = Image.new("L", (W, H), 0)
    draw_fn(_MaskDraw(ImageDraw.Draw(m)))
    if blur:
        m = m.filter(ImageFilter.GaussianBlur(blur))
    return m


def grain(img, seed, amount=5.0):
    rng = np.random.default_rng(seed)
    arr = np.array(img, np.float32)
    fine = rng.normal(0, amount, (H, W, 1)).astype(np.float32)
    mid = rng.normal(0, amount * 2.0, (H // 4, W // 4)).astype(np.float32)
    mid = np.array(Image.fromarray(np.uint8(np.clip(mid + 128, 0, 255))).resize((W, H), Image.BICUBIC), np.float32) - 128
    return Image.fromarray(np.clip(arr + fine + mid[..., None] * 0.5, 0, 255).astype(np.uint8))


def vignette(img, strength=0.42, power=2.0):
    y, x = rnd_grid(W, H)
    r = np.sqrt(((x - W / 2) / (W * 0.8)) ** 2 + ((y - H / 2) / (H * 0.8)) ** 2)
    m = np.clip(1 - strength * np.clip(r, 0, 1.5) ** power, 0, 1)[..., None]
    return Image.fromarray(np.clip(np.array(img, np.float32) * m, 0, 255).astype(np.uint8))


def bloom(img, threshold=205, amount=0.30, radius=14):
    arr = np.array(img, np.float32)
    lum = arr.mean(2)[..., None]
    hi = np.clip((arr - threshold) / (255 - threshold), 0, 1) * arr
    hi_img = Image.fromarray(hi.astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius))
    out = arr + np.array(hi_img, np.float32) * amount
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def tonemap(img, color, alpha):
    ov = Image.new("RGB", (W, H), color)
    return Image.blend(img, ImageChops.soft_light(img, ov), alpha)


# ---------------------------------------------------------------- 물체
def obj_cup_top(cx, cy, r, cream=(250, 246, 238), coffee=(118, 80, 56)):
    m = mask_from(lambda d: d.ellipse([cx - r, cy - r, cx + r, cy + r]))
    cup = shade(m, cream, ambient=0.62, spec=0.12, gloss=30, height_blur=r * 0.55, relief=6)
    inner = mask_from(lambda d: d.ellipse([cx - r * 0.84, cy - r * 0.84, cx + r * 0.84, cy + r * 0.84]))
    liq = shade(inner, coffee, ambient=0.55, spec=0.22, gloss=26, height_blur=r * 0.4, relief=5)
    cup.alpha_composite(liq)
    # 크레마
    crema = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(crema)
    for k in range(3):
        rr = r * (0.22 + 0.17 * k)
        d.arc([cx - rr, cy - rr, cx + rr, cy + rr], start=15 + k * 80, end=245 + k * 80,
              fill=(196, 152, 110, 190), width=max(2, int(r * 0.07)))
    cup.alpha_composite(crema.filter(ImageFilter.GaussianBlur(2.2)))
    return cup, m


def obj_cup_side(cx, base_y, r, cream=(250, 246, 238), coffee=(120, 82, 58)):
    def body(d):
        d.rounded_rectangle([cx - r, base_y - r * 1.55, cx + r, base_y], radius=r * 0.3, fill=255)
        d.ellipse([cx + r * 0.7, base_y - r * 1.25, cx + r * 1.5, base_y - r * 0.25], fill=255)
        d.ellipse([cx + r * 0.82, base_y - r * 1.12, cx + r * 1.36, base_y - r * 0.38], fill=0)
    m = mask_from(body)
    cup = shade(m, cream, ambient=0.55, spec=0.18, gloss=24, height_blur=r * 0.5, relief=5)
    # 커피 표면
    liq = mask_from(lambda d: d.ellipse([cx - r * 0.86, base_y - r * 1.62, cx + r * 0.86, base_y - r * 1.14]))
    cup.alpha_composite(shade(liq, coffee, ambient=0.6, spec=0.25, height_blur=r * 0.35, relief=4))
    rim = mask_from(lambda d: d.arc([cx - r * 0.86, base_y - r * 1.62, cx + r * 0.86, base_y - r * 1.14],
                                    start=180, end=360, width=max(3, int(r * 0.09))))
    cup.alpha_composite(shade(rim, cream, ambient=0.9, spec=0.1, height_blur=2, relief=1))
    return cup, m


def obj_bottle(cx, base_y, w, h, body=(16, 18, 24), cap=(198, 188, 160), label=None, neck=0.55):
    def shape(d):
        d.rounded_rectangle([cx - w / 2, base_y - h, cx + w / 2, base_y], radius=w * 0.18, fill=255)
        nw = w * neck
        d.rectangle([cx - nw / 2, base_y - h - h * 0.3, cx + nw / 2, base_y - h + h * 0.05], fill=255)
    m = mask_from(shape)
    glass = shade(m, body, ambient=0.32, spec=0.85, gloss=44, height_blur=w * 0.6, relief=6, rim=0.45)
    if label:
        lm = mask_from(lambda d: d.rectangle([cx - w * 0.42, base_y - h * 0.68, cx + w * 0.42, base_y - h * 0.3]))
        glass.alpha_composite(shade(lm, label, ambient=0.9, spec=0.05, height_blur=3, relief=1))
    cm = mask_from(lambda d: d.rounded_rectangle(
        [cx - w * neck / 2 - 4, base_y - h - h * 0.4, cx + w * neck / 2 + 4, base_y - h - h * 0.28],
        radius=6, fill=255))
    glass.alpha_composite(shade(cm, cap, ambient=0.45, spec=0.5, gloss=30, height_blur=6, relief=4))
    return glass, m


def obj_jar(cx, cy, r, lid=(196, 202, 214), glass_body=(64, 70, 82)):
    m = mask_from(lambda d: d.ellipse([cx - r, cy - r * 0.72, cx + r, cy + r * 0.72]))
    jar = shade(m, glass_body, ambient=0.42, spec=0.45, gloss=26, height_blur=r * 0.5, relief=6, rim=0.35)
    lm = mask_from(lambda d: d.ellipse([cx - r * 0.82, cy - r * 0.62, cx + r * 0.82, cy + r * 0.1]))
    jar.alpha_composite(shade(lm, lid, ambient=0.55, spec=0.6, gloss=18, height_blur=r * 0.3, relief=5))
    return jar, m


def obj_plate(cx, cy, r, rim=(248, 244, 236), inner=(214, 202, 184)):
    m = mask_from(lambda d: d.ellipse([cx - r, cy - r, cx + r, cy + r]))
    pl = shade(m, rim, ambient=0.6, spec=0.22, gloss=26, height_blur=r * 0.45, relief=6)
    im = mask_from(lambda d: d.ellipse([cx - r * 0.76, cy - r * 0.76, cx + r * 0.76, cy + r * 0.76]))
    pl.alpha_composite(shade(im, inner, ambient=0.7, spec=0.1, height_blur=r * 0.3, relief=3))
    return pl, m


def obj_vase(cx, base_y, w, h, color=(232, 222, 204)):
    def shape(d):
        d.rounded_rectangle([cx - w * 0.42, base_y - h, cx + w * 0.42, base_y], radius=w * 0.3, fill=255)
        d.ellipse([cx - w / 2, base_y - h * 0.36, cx + w / 2, base_y + h * 0.05], fill=255)
    m = mask_from(shape)
    v = shade(m, color, ambient=0.5, spec=0.28, gloss=20, height_blur=w * 0.5, relief=5)
    return v, m


def obj_book(cx, base_y, w, h, cover=(92, 30, 30), page=(236, 226, 208)):
    def shape(d):
        d.rounded_rectangle([cx - w / 2, base_y - h, cx + w / 2, base_y], radius=4, fill=255)
    m = mask_from(shape)
    b = shade(m, cover, ambient=0.5, spec=0.2, gloss=14, height_blur=18, relief=3)
    pm = mask_from(lambda d: d.rectangle([cx - w / 2 + 3, base_y - h + 2, cx + w / 2 - 3, base_y - h * 0.82]))
    b.alpha_composite(shade(pm, page, ambient=0.9, spec=0.05, height_blur=2, relief=1))
    return b, m


def obj_candle(cx, base_y, w, h, wax=(236, 226, 208), lit=True):
    m = mask_from(lambda d: d.rounded_rectangle([cx - w / 2, base_y - h, cx + w / 2, base_y], radius=6, fill=255))
    c = shade(m, wax, ambient=0.52, spec=0.3, gloss=18, height_blur=w * 0.5, relief=4)
    t = mask_from(lambda d: d.ellipse([cx - w / 2, base_y - h - 8, cx + w / 2, base_y - h + 12]))
    c.alpha_composite(shade(t, (246, 236, 218), ambient=0.85, spec=0.15, height_blur=4, relief=2))
    return c, m


def stems(base, pal, base_x, base_y, height, count, seed, head_col, thick=2, head_r=18):
    rng = random.Random(seed)
    for k in range(count):
        m = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(m)
        x0 = base_x + rng.uniform(-14, 14)
        x1 = x0 + rng.uniform(-height * 0.3, height * 0.3)
        y1 = base_y - height * rng.uniform(0.8, 1.0)
        d.line([(x0, base_y), (x1, y1)], fill=255, width=thick)
        hx, hy = x1, y1
        for j in range(rng.randint(4, 8)):
            a = rng.uniform(-0.9, 0.9)
            rr = head_r * rng.uniform(0.6, 1.4)
            d.line([(hx, hy), (hx + math.sin(a) * rr, hy - math.cos(a) * rr)],
                   fill=255, width=max(2, thick - 1))
        obj = shade(m, head_col, ambient=0.62, spec=0.1, height_blur=3, relief=2)
        base = put(base, obj, blur=1.2)
    return base


# ---------------------------------------------------------------- 팩
def vintage(i, pal):
    random.seed(11 + i)
    img = backdrop(pal, 700 + i, angle=210 + i * 7, spot=(0.34, 0.26, 0.95, 0.55), horizon=0.7, dob=6)

    def place(obj, m, dy=14, alpha=130, blur=18, y=0.9, squash=0.28):
        return put(drop_shadow(img, m, (12, dy), blur, alpha, squash=squash), obj)

    if i == 0:  # 흩어진 꽃잎
        for k in range(18):
            cx, cy = random.uniform(50, W - 50), random.uniform(H * 0.45, H - 60)
            r = random.uniform(16, 34)
            ang = random.uniform(0, math.pi)
            m = mask_from(lambda d, cx=cx, cy=cy, r=r, ang=ang: d.ellipse(
                [cx - r, cy - r * 0.42, cx + r, cy + r * 0.42]))
            petal = shade(m.rotate(math.degrees(ang), center=(cx, cy)), (158, 48, 44),
                          ambient=0.55, spec=0.18, height_blur=6, relief=3)
            img = put(drop_shadow(img, m, (4, 6), 8, 70), petal, blur=0.8)
    elif i == 1:  # 마른 꽃다발
        v, vm = obj_vase(W * 0.5, H * 0.9, 92, 150, (226, 208, 186))
        img = place(v, vm, y=0.9)
        img = stems(img, pal, W * 0.5, H * 0.78, H * 0.4, 16, 22, (172, 84, 62), thick=3, head_r=24)
    elif i == 2:  # 와인잔 (유리)
        cx, by, s = W * 0.5, H * 0.88, W * 0.21
        def g(d):
            d.ellipse([cx - s, by - s * 2.3, cx + s, by - s * 1.05], fill=255)
            d.rectangle([cx - 3, by - s * 1.1, cx + 3, by - s * 0.14], fill=255)
            d.ellipse([cx - s * 0.85, by - s * 0.2, cx + s * 0.85, by + s * 0.06], fill=255)
        m = mask_from(g)
        glass = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glass)
        gd.bitmap((0, 0), m, fill=(255, 236, 222, 42))
        img = put(drop_shadow(img, m, (14, 16), 22, 90), glass)
        hi = mask_from(lambda d: d.arc([cx - s * 0.9, by - s * 2.2, cx + s * 0.5, by - s * 1.1],
                                       start=165, end=270, width=5))
        img = put(img, shade(hi, (255, 240, 230), ambient=0.9, spec=0.2, height_blur=3, relief=1), blur=2)
        hi2 = mask_from(lambda d: d.arc([cx - s * 0.95, by - s * 2.3, cx + s * 0.95, by - s * 1.0],
                                        start=25, end=90, width=2))
        img = put(img, shade(hi2, (255, 220, 200), ambient=0.8, spec=0.2, height_blur=2, relief=1), blur=1.4)
    elif i == 3:  # 캔들
        c, cm = obj_candle(W * 0.47, H * 0.86, 108, 190)
        img = place(c, cm, y=0.86)
        cy = H * 0.86 - 190
        for r, al in ((46, 90), (26, 130), (11, 220)):
            fl = mask_from(lambda d, r=r: d.ellipse([W * 0.47 - r, cy - 30 - r * 1.5,
                                                     W * 0.47 + r, cy - 30 + r * 0.8]))
            img = put(img, shade(fl, (255, 206, 138), ambient=0.9, spec=0.3, height_blur=r * 0.4, relief=2),
                      blur=r * 0.5)
    elif i == 4:  # 원형 거울
        cx, cy, r = W * 0.5, H * 0.45, W * 0.32
        m = mask_from(lambda d: d.ellipse([cx - r, cy - r, cx + r, cy + r]))
        ring = shade(m, (196, 152, 108), ambient=0.45, spec=0.55, gloss=20, height_blur=r * 0.4, relief=5)
        img = put(drop_shadow(img, m, (16, 22), 30, 120), ring)
        im = mask_from(lambda d: d.ellipse([cx - r * 0.86, cy - r * 0.86, cx + r * 0.86, cy + r * 0.86]))
        img = put(img, shade(im, (86, 26, 26), ambient=0.35, spec=0.55, gloss=8, height_blur=r * 0.7, relief=3))
        hi = mask_from(lambda d: d.ellipse([cx - r * 0.6, cy - r * 0.78, cx + r * 0.1, cy - r * 0.1]))
        img = put(img, shade(hi, (255, 222, 190), ambient=0.6, spec=0.2, height_blur=r * 0.4, relief=2), blur=12)
    elif i == 5:  # 책 + 리본
        b, bm = obj_book(W * 0.5, H * 0.78, W * 0.62, 96)
        img = place(b, bm, y=0.78, squash=0.16)
        lay = mask_from(lambda d: d.line([(W * 0.58, H * 0.77), (W * 0.66, H * 0.86)], fill=255, width=8))
        img = put(img, shade(lay, (182, 112, 76), ambient=0.6, spec=0.25, height_blur=4, relief=2), blur=1.4)
        b2, b2m = obj_book(W * 0.5, H * 0.66, W * 0.52, 74, (110, 36, 34))
        img = place(b2, b2m, y=0.66, squash=0.16)
    elif i == 6:  # 긴 줄기 한 대
        v, vm = obj_vase(W * 0.53, H * 0.92, 70, 170, (208, 186, 162))
        img = place(v, vm, y=0.92)
        img = stems(img, pal, W * 0.53, H * 0.8, H * 0.62, 4, 66, (168, 96, 72), thick=3, head_r=16)
    elif i == 7:  # 패브릭 주름
        for k in range(7):
            x0 = W * (0.02 + 0.15 * k)
            hi = mask_from(lambda d, x0=x0: d.polygon(
                [(x0, 0), (x0 + W * 0.09, 0), (x0 + W * 0.03, H), (x0 - W * 0.07, H)], fill=255))
            img = put(img, shade(hi, (150, 54, 44), ambient=0.35, spec=0.4, height_blur=30, relief=4), blur=26)
            lo = mask_from(lambda d, x0=x0: d.polygon(
                [(x0 + W * 0.06, 0), (x0 + W * 0.26, 0), (x0 + W * 0.2, H), (x0 + W * 0.02, H)], fill=90))
            img = put(img, shade(lo, (40, 8, 8), ambient=0.9, spec=0.0, height_blur=26, relief=2), blur=30)
    else:  # 접시 + 마른 오렌지
        p, pm = obj_plate(W * 0.5, H * 0.52, W * 0.35, (226, 208, 186), (112, 44, 40))
        img = place(p, pm, y=0.52, alpha=110)
        for k in range(3):
            cx = W * 0.5 + random.uniform(-46, 46)
            cy = H * 0.52 + random.uniform(-46, 46)
            r = random.uniform(38, 48)
            m = mask_from(lambda d, cx=cx, cy=cy, r=r: d.ellipse([cx - r, cy - r, cx + r, cy + r]))
            org = shade(m, (212, 138, 74), ambient=0.55, spec=0.3, height_blur=r * 0.35, relief=4)
            d = ImageDraw.Draw(org)
            for j in range(7):
                a = j * math.pi / 7
                d.line([(cx - math.cos(a) * r * 0.8, cy - math.sin(a) * r * 0.8),
                        (cx + math.cos(a) * r * 0.8, cy + math.sin(a) * r * 0.8)],
                       fill=(238, 190, 132, 170), width=2)
            img = put(img, org.filter(ImageFilter.GaussianBlur(1.0)))

    img = tonemap(img, (255, 110, 70), 0.10)
    img = bloom(img, 210, 0.16, 12)
    img = vignette(img, 0.5, 1.9)
    return grain(img, 900 + i, 6)


def beige(i, pal):
    random.seed(211 + i)
    img = backdrop(pal, 1700 + i, angle=170 + i * 6, spot=(0.28, 0.22, 1.0, 0.10), horizon=0.64, dob=7)

    def place(obj, m, dy=10, alpha=95, blur=18, squash=0.22):
        return put(drop_shadow(img, m, (6, dy), blur, alpha, squash=squash), obj)

    if i == 0:
        cup, cm = obj_cup_top(W * 0.45, H * 0.55, W * 0.21)
        img = place(cup, cm, dy=16, alpha=110, squash=0.55)
    elif i == 1:
        cup, cm = obj_cup_side(W * 0.36, H * 0.74, W * 0.19)
        img = place(cup, cm)
        # 김이
        for k in range(2):
            m = Image.new("L", (W, H), 0)
            pts = [(W * 0.36 + math.sin(s * 0.9 + k * 2.1) * 10, H * 0.5 - s * 22) for s in range(9)]
            ImageDraw.Draw(m).line(pts, fill=140, width=9, joint="curve")
            img = put(img, shade(m, (255, 255, 255), ambient=0.9, spec=0, height_blur=6, relief=2), blur=9)
        # 크루아상
        def cross(d):
            d.ellipse([W * 0.60, H * 0.68, W * 0.92, H * 0.87], fill=255)
            d.ellipse([W * 0.65, H * 0.755, W * 0.87, H * 0.845], fill=0)
        m = mask_from(cross)
        cr = shade(m, (206, 152, 84), ambient=0.48, spec=0.3, height_blur=20, relief=8, rim=0.15)
        for k in range(5):
            ang = -50 + k * 20
            lm = Image.new("L", (W, H), 0)
            d = ImageDraw.Draw(lm)
            cx0, cy0 = W * 0.76, H * 0.775
            d.line([(cx0 + math.cos(math.radians(ang)) * 26, cy0 + math.sin(math.radians(ang)) * 26),
                    (cx0 + math.cos(math.radians(ang)) * 58, cy0 + math.sin(math.radians(ang)) * 58)],
                   fill=110, width=3)
            cr.alpha_composite(shade(lm, (150, 98, 52), ambient=0.6, spec=0.1, height_blur=2, relief=1, opacity=140))
        img = put(drop_shadow(img, m, (8, 14), 16, 100, squash=0.3), cr, blur=0.6)
    elif i == 2:
        lay = mask_from(lambda d: d.polygon([(0, H * 0.75), (W, H * 0.68), (W, H), (0, H)], fill=255))
        img = put(img, shade(lay, (246, 240, 228), ambient=0.9, spec=0.05, height_blur=40, relief=3), blur=6)
        v, vm = obj_vase(W * 0.55, H * 0.8, 78, 104, (238, 230, 214))
        img = place(v, vm)
        img = stems(img, pal, W * 0.55, H * 0.73, H * 0.32, 6, 71, (228, 220, 208), thick=2, head_r=14)
    elif i == 3:
        v, vm = obj_vase(W * 0.5, H * 0.93, 74, 190, (222, 208, 188))
        img = place(v, vm)
        img = stems(img, pal, W * 0.5, H * 0.8, H * 0.68, 8, 77, (198, 180, 150), thick=2, head_r=28)
    elif i == 4:
        for k in range(24):
            cx, cy = random.uniform(40, W - 40), random.uniform(H * 0.42, H - 40)
            r = random.uniform(10, 16)
            ang = random.uniform(0, math.pi)
            m = mask_from(lambda d, cx=cx, cy=cy, r=r: d.ellipse([cx - r, cy - r * 0.7, cx + r, cy + r * 0.7]))
            bean = shade(m.rotate(math.degrees(ang), center=(cx, cy)), (110, 76, 52),
                         ambient=0.45, spec=0.35, height_blur=7, relief=5)
            ImageDraw.Draw(bean).line([(cx - r * 0.55, cy), (cx + r * 0.55, cy)], fill=(74, 48, 32, 210), width=2)
            img = put(drop_shadow(img, m, (3, 5), 6, 70), bean, blur=0.5)
    elif i == 5:
        for k in range(3):
            x, y = W * 0.34 + k * 48, H * 0.66 - (k % 2) * 10
            m = mask_from(lambda d, x=x, y=y: d.rounded_rectangle([x, y, x + 44, y + 36], radius=5, fill=255))
            img = put(drop_shadow(img, m, (5, 9), 10, 90, squash=0.4),
                      shade(m, (250, 247, 240), ambient=0.85, spec=0.1, height_blur=6, relief=2))
        sm = mask_from(lambda d: d.rounded_rectangle([W * 0.52, H * 0.56, W * 0.9, H * 0.585], radius=9, fill=255))
        img = put(drop_shadow(img, sm, (4, 8), 10, 90),
                  shade(sm, (200, 204, 210), ambient=0.6, spec=0.7, gloss=40, height_blur=9, relief=4))
        em = mask_from(lambda d: d.ellipse([W * 0.855, H * 0.535, W * 0.93, H * 0.61]))
        img = put(img, shade(em, (206, 210, 216), ambient=0.6, spec=0.7, gloss=30, height_blur=8, relief=4))
    elif i == 6:
        p, pm = obj_plate(W * 0.5, H * 0.6, W * 0.34)
        img = place(p, pm, alpha=80)
        def cake(d):
            d.polygon([(W * 0.35, H * 0.66), (W * 0.35, H * 0.43), (W * 0.63, H * 0.49), (W * 0.63, H * 0.66)], fill=255)
            d.polygon([(W * 0.63, H * 0.49), (W * 0.73, H * 0.55), (W * 0.73, H * 0.66), (W * 0.63, H * 0.63)], fill=200)
        m = mask_from(cake)
        img = put(drop_shadow(img, m, (8, 12), 14, 100), shade(m, (240, 224, 198), ambient=0.7, spec=0.12, height_blur=14, relief=3))
        tm = mask_from(lambda d: d.polygon([(W * 0.35, H * 0.43), (W * 0.63, H * 0.49), (W * 0.63, H * 0.535), (W * 0.35, H * 0.475)], fill=255))
        img = put(img, shade(tm, (252, 248, 242), ambient=0.9, spec=0.1, height_blur=4, relief=1))
    elif i == 7:
        cup, cm = obj_cup_side(W * 0.55, H * 0.8, W * 0.17)
        img = place(cup, cm)
        for k in range(4):
            x0 = W * (0.0 + k * 0.19)
            m = mask_from(lambda d, x0=x0: d.polygon(
                [(x0, 0), (x0 + W * 0.12, 0), (x0 + W * 0.2, H), (x0 + W * 0.08, H)], fill=70))
            img = put(img, shade(m, (255, 252, 240), ambient=0.95, spec=0.02, height_blur=30, relief=1), blur=24)
    else:
        cup, cm = obj_cup_top(W * 0.5, H * 0.55, W * 0.25, coffee=(240, 234, 224))
        img = place(cup, cm, dy=18, alpha=100, squash=0.55)
        m = mask_from(lambda d: d.ellipse([W * 0.16, H * 0.35, W * 0.84, H * 0.75], outline=255, width=7))
        img = put(drop_shadow(img, m, (8, 14), 14, 60, squash=0.4),
                  shade(m, (250, 246, 238), ambient=0.85, spec=0.2, height_blur=6, relief=2))

    img = tonemap(img, (255, 248, 232), 0.08)
    img = bloom(img, 224, 0.08, 16)
    img = vignette(img, 0.22, 2.4)
    return grain(img, 1900 + i, 3.5)


def dark(i, pal):
    random.seed(311 + i)
    img = backdrop(pal, 2700 + i, angle=250 + i * 8, spot=(0.5, 0.3, 0.85, 1.05), horizon=0.78, dob=8)

    def place(obj, m, dy=16, alpha=170, blur=22, squash=0.2):
        return put(drop_shadow(img, m, (8, dy), blur, alpha, squash=squash), obj)

    # 실크 광택
    for k in range(3):
        m = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(m)
        y0 = H * (0.18 + 0.24 * k) + random.uniform(-20, 20)
        pts = [(W * s / 12, y0 + math.sin(s * 0.62 + k * 1.7 + i) * random.uniform(22, 40)) for s in range(13)]
        d.line(pts, fill=150, width=random.randint(6, 14), joint="curve")
        img = put(img, shade(m, (150, 164, 190), ambient=0.4, spec=0.6, gloss=30, height_blur=18, relief=4), blur=14)
        m2 = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m2).line([(x, y + 26) for x, y in pts], fill=120, width=20, joint="curve")
        img = put(img, shade(m2, (16, 18, 24), ambient=0.6, spec=0.1, height_blur=16, relief=3), blur=16)

    if i == 0:
        b, bm = obj_bottle(W * 0.5, H * 0.9, 156, 350, (14, 16, 22), (200, 190, 162), label=(226, 218, 200))
        img = place(b, bm)
    elif i == 1:
        b, bm = obj_bottle(W * 0.5, H * 0.88, 112, 260, (18, 22, 30), (206, 200, 184))
        img = place(b, bm)
    elif i == 2:
        j, jm = obj_jar(W * 0.5, H * 0.55, W * 0.28)
        img = place(j, jm, dy=20, squash=0.55)
    elif i == 3:
        for k in range(6):
            m = Image.new("L", (W, H), 0)
            d = ImageDraw.Draw(m)
            y0 = H * (0.1 + 0.16 * k)
            pts = [(W * s / 10, y0 + math.sin(s * 0.8 + k * 1.3) * 46) for s in range(11)]
            d.line(pts, fill=110, width=random.randint(14, 30), joint="curve")
            img = put(img, shade(m, (120, 136, 166), ambient=0.5, spec=0.7, gloss=26, height_blur=26, relief=6), blur=10)
    elif i == 4:
        for r, al in ((160, 95), (108, 130), (60, 170)):
            m = mask_from(lambda d, r=r: d.ellipse([W * 0.5 - r, H * 0.42 - r, W * 0.5 + r, H * 0.42 + r]))
            img = put(img, shade(m, (198, 210, 236), ambient=0.8, spec=0.3, height_blur=34, relief=4), blur=34)
        m = mask_from(lambda d: d.ellipse([W * 0.5 - 10, H * 0.42 - 10, W * 0.5 + 10, H * 0.42 + 10]))
        img = put(img, shade(m, (255, 255, 255), ambient=1.0, spec=0.4, height_blur=6, relief=2), blur=8)
    elif i == 5:
        cx, cy, r = W * 0.5, H * 0.48, W * 0.3
        m = mask_from(lambda d: d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=255, width=18))
        ring = shade(m, (188, 196, 214), ambient=0.35, spec=0.9, gloss=36, height_blur=10, relief=5)
        img = put(drop_shadow(img, m, (18, 26), 34, 170), ring)
        hi = mask_from(lambda d: d.arc([cx - r, cy - r, cx + r, cy + r], start=200, end=330, width=6))
        img = put(img, shade(hi, (255, 255, 255), ambient=1.0, spec=0.6, height_blur=4, relief=2), blur=4)
    elif i == 6:
        b, bm = obj_bottle(W * 0.5, H * 0.82, 170, 250, (24, 28, 38), (176, 170, 154))
        img = place(b, bm)
        rm = mask_from(lambda d: d.rectangle([W * 0.18, H * 0.825, W * 0.82, H * 0.99], fill=120))
        img = put(img, shade(rm, (30, 34, 44), ambient=0.8, spec=0.5, height_blur=20, relief=3), blur=18)
    elif i == 7:
        m = mask_from(lambda d: d.rounded_rectangle([W * 0.2, H * 0.24, W * 0.8, H * 0.86], radius=30, fill=255))
        slab = shade(m, (34, 38, 48), ambient=0.35, spec=0.5, gloss=24, height_blur=40, relief=4)
        img = put(drop_shadow(img, m, (14, 20), 30, 170), slab)
        for k in range(24):
            cx, cy = random.uniform(W * 0.24, W * 0.76), random.uniform(H * 0.28, H * 0.82)
            r = random.uniform(5, 15)
            dm = mask_from(lambda d, cx=cx, cy=cy, r=r: d.ellipse([cx - r, cy - r, cx + r, cy + r]))
            drop = shade(dm, (200, 216, 244), ambient=0.7, spec=0.9, gloss=50, height_blur=r * 0.5, relief=3, opacity=170)
            d = ImageDraw.Draw(drop)
            d.ellipse([cx - r * 0.5, cy - r * 0.75, cx + r * 0.05, cy - r * 0.2], fill=(255, 255, 255, 210))
            img = put(img, drop, blur=0.6)
    else:
        for k in range(18):
            m = Image.new("L", (W, H), 0)
            d = ImageDraw.Draw(m)
            x0 = W * (0.04 + k * 0.052) + random.uniform(-5, 5)
            pts = [(x0 + math.sin(s * 0.8 + k * 1.1) * 14, H * s / 8) for s in range(9)]
            d.line(pts, fill=110, width=random.randint(2, 5), joint="curve")
            img = put(img, shade(m, (140, 150, 174), ambient=0.5, spec=0.6, gloss=30, height_blur=5, relief=2), blur=1.6)

    img = tonemap(img, (120, 152, 208), 0.10)
    img = bloom(img, 190, 0.30, 18)
    img = vignette(img, 0.75, 1.7)
    return grain(img, 2900 + i, 6)


BUILDERS = {"vintage": vintage, "beige": beige, "dark": dark}


def snapshot_jitter(img, seed):
    """실제 촬영본처럼 컷마다 노출·색온도가 조금씩 다른 '정리 전' 상태를 만든다."""
    rng = np.random.default_rng(seed)
    b = rng.uniform(0.88, 1.13)
    warm = rng.uniform(-0.055, 0.06)
    con = rng.uniform(0.93, 1.08)
    arr = np.array(img, np.float32) * b
    arr[..., 0] *= (1 + warm)
    arr[..., 1] *= (1 + warm * 0.12)
    arr[..., 2] *= (1 - warm * 0.9)
    arr = (arr - 128) * con + 128
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def main():
    for name, pal in PACKS.items():
        d = os.path.join(OUT, name)
        os.makedirs(d, exist_ok=True)
        for i in range(9):
            img = BUILDERS[name](i, pal)
            img = snapshot_jitter(img, 4242 + i * 7 + len(name))
            img = img.filter(ImageFilter.UnsharpMask(radius=1.6, percent=38, threshold=2))
            img.save(os.path.join(d, f"{i+1:02d}.jpg"), quality=85, optimize=True, progressive=True)
        print("built", name)


if __name__ == "__main__":
    main()
