"""Draws the XAUUSD PREDICT AI robot (our own character): a dark 3D humanoid bust with a neon visor and glowing
circuits, rendered with simple lighting (numpy) as an animation: head turning slightly, visor scan, circuits that
pulse. 12 frames x 3 colours (blue = thinking/waiting, green = BUY, red = SELL), BMP for the MT5 panel."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[1] / "mql5" / "Images"
W, H, K = 130, 160, 3           # final size and supersampling
FRAMES = 12
COLOURS = {"blu": (40, 140, 255), "verde": (40, 230, 120), "rosso": (255, 60, 60)}
BG = (6, 14, 34)
LIGHT = np.array([-0.45, -0.55, 0.70])
LIGHT /= np.linalg.norm(LIGHT)


def ellipsoid(img_rgb, depth, cx, cy, rx, ry, base, spec=0.6, rim=None):
    """Paints a shaded ellipsoid (Lambert + specular + coloured rim light) with a z-buffer."""
    h, w = depth.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    nx, ny = (xx - cx) / rx, (yy - cy) / ry
    r2 = nx ** 2 + ny ** 2
    m = r2 < 1
    nz = np.sqrt(np.clip(1 - r2, 0, 1))
    z = nz * min(rx, ry)
    m &= z + 1000 > depth
    lam = np.clip(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2], 0, 1)
    refl = 2 * lam * nz - LIGHT[2]
    sp = np.clip(refl, 0, 1) ** 24 * spec
    col = np.array(base, float)[None, None, :] * (0.18 + 0.9 * lam[..., None]) + 255 * sp[..., None]
    if rim is not None:
        edge = np.clip(1 - nz, 0, 1) ** 3
        col += np.array(rim, float)[None, None, :] * edge[..., None] * 0.9
    img_rgb[m] = np.clip(col[m], 0, 255)
    depth[m] = z[m] + 1000


def frame(colour, t):
    w, h = W * K, H * K
    a = 2 * np.pi * t / FRAMES
    yaw = np.sin(a) * 0.06                      # small head turn
    pulse = 0.65 + 0.35 * (0.5 + 0.5 * np.sin(a * 2))
    c = np.array(colour, float)
    # background: dark room with a glowing ring like a studio light
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    bg = np.zeros((h, w, 3))
    bg[:] = (6, 14, 34)
    halo = np.exp(-(((xx - w / 2) / (w * .55)) ** 2 + ((yy - h * .38) / (h * .45)) ** 2) * 2.2)
    bg += c[None, None, :] * halo[..., None] * 0.22
    ring = np.exp(-((((xx - w / 2) / (w * .48)) ** 2 + ((yy - h * .13) / (h * .05)) ** 2) - 1) ** 2 * 30)
    bg += np.array([170, 210, 255])[None, None, :] * ring[..., None] * 0.35
    img = bg.copy()
    depth = np.full((h, w), -1e9)
    body = (28, 34, 52)
    # torso, shoulders, neck, head (dark armour lit from the top-left, coloured rim light)
    ellipsoid(img, depth, w * .50, h * 1.02, w * .47, h * .30, body, spec=.35, rim=c * .6)
    for sx in (.20, .80):
        ellipsoid(img, depth, w * sx, h * .80, w * .17, h * .11, body, spec=.5, rim=c * .7)
    ellipsoid(img, depth, w * .50, h * .66, w * .11, h * .12, (22, 26, 40), spec=.3, rim=c * .5)
    hx = w * (.50 + yaw)
    ellipsoid(img, depth, hx, h * .40, w * .23, h * .25, (30, 36, 56), spec=.8, rim=c * .8)
    for sx in (-1, 1):                          # ear pods
        ellipsoid(img, depth, hx + sx * w * .22, h * .40, w * .05, h * .07, (20, 24, 38), spec=.6, rim=c)
    im = Image.fromarray(img.astype(np.uint8))
    # glowing parts drawn on a separate layer, blurred and added (bloom)
    glow = Image.new("RGB", (w, h), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    gc = tuple(int(v * pulse) for v in colour)
    vy, vh = h * .37, h * .065
    g.rounded_rectangle((hx - w * .19, vy, hx + w * .19, vy + vh), radius=vh / 2, fill=gc)
    # circuits: neck and chest lines
    lw = max(2, K)
    for side in (-1, 1):
        pts = [(w * .5 + side * w * .03, h * .58), (w * .5 + side * w * .05, h * .70),
               (w * .5 + side * w * .14, h * .76), (w * .5 + side * w * .16, h * .86),
               (w * .5 + side * w * .28, h * .92)]
        g.line(pts, fill=gc, width=lw)
        g.line([(w * .5 + side * w * .14, h * .76), (w * .5 + side * w * .30, h * .76)], fill=gc, width=lw)
        g.ellipse((w * .5 + side * w * .30 - 2 * K, h * .76 - 2 * K, w * .5 + side * w * .30 + 2 * K, h * .76 + 2 * K), fill=gc)
    g.line([(w * .5, h * .74), (w * .5, h * .98)], fill=gc, width=lw)
    g.ellipse((w * .5 - 4 * K, h * .82 - 4 * K, w * .5 + 4 * K, h * .82 + 4 * K), outline=gc, width=lw)
    # head seams
    g.arc((hx - w * .2, h * .17, hx + w * .2, h * .52), 200, 340, fill=tuple(v // 3 for v in gc), width=max(1, K // 2))
    bloom = glow.filter(ImageFilter.GaussianBlur(5 * K))
    arr = np.array(im, float) + np.array(bloom, float) * 1.4 + np.array(glow, float)
    # visor core: bright line with a scanning highlight that moves left-right
    core = Image.new("RGB", (w, h), (0, 0, 0))
    cd = ImageDraw.Draw(core)
    cd.rounded_rectangle((hx - w * .17, vy + vh * .35, hx + w * .17, vy + vh * .65), radius=vh / 4,
                         fill=tuple(min(255, int(v * .6 + 110)) for v in colour))
    sx = hx - w * .17 + (w * .34) * (0.5 + 0.5 * np.sin(a))
    cd.ellipse((sx - w * .035, vy - vh * .2, sx + w * .035, vy + vh * 1.2), fill=(255, 255, 255))
    core = core.filter(ImageFilter.GaussianBlur(K))
    arr += np.array(core, float)
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    return out.resize((W, H), Image.LANCZOS)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, col in COLOURS.items():
        for t in range(FRAMES):
            frame(col, t).save(OUT / f"pai_{name}_{t:02d}.bmp", format="BMP")
    print("ok", len(list(OUT.glob("pai_*.bmp"))), "immagini")


def from_photo(src, out_dir, top=0.0, height=0.42):
    """The user's own photo (kept only on their PC, never in the package): crops head and shoulders and animates
    it: a light scan line, a pulsing glow and the colour of the decision (blue / green BUY / red SELL)."""
    im = Image.open(src)
    if im.mode in ("RGBA", "LA", "P"):          # cut-out with transparent background: put it on our dark blue
        im = im.convert("RGBA")
        back = Image.new("RGBA", im.size, BG + (255,))
        im = Image.alpha_composite(back, im)
    im = im.convert("RGB")
    w, h = im.size
    ch = int(h * height)
    cw = min(w, int(ch * W / H))
    x0, y0 = (w - cw) // 2, int(h * top)
    crop = im.crop((x0, y0, x0 + cw, y0 + int(cw * H / W))).resize((W, H), Image.LANCZOS)
    base = np.array(crop, float)
    lum = base.mean(axis=2, keepdims=True)
    yy = np.mgrid[0:H, 0:W][0].astype(float)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, col in COLOURS.items():
        c = np.array(col, float)[None, None, :]
        for t in range(FRAMES):
            a = 2 * np.pi * t / FRAMES
            img = base if name == "blu" else base * 0.3 + lum / 255 * c * 1.1
            img = img * (0.9 + 0.12 * np.sin(a))
            scan = np.exp(-((yy - H * t / FRAMES) / 3.0) ** 2)[..., None]
            img = img + c * scan * 0.35
            edge = np.zeros((H, W, 1))
            edge[:3], edge[-3:], edge[:, :3], edge[:, -3:] = 1, 1, 1, 1
            img = img * (1 - edge) + c * edge * (0.6 + 0.4 * np.sin(a))
            Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(out_dir / f"pai_{name}_{t:02d}.bmp", format="BMP")
    return out_dir
