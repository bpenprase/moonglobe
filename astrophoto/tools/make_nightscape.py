"""Make a computer-generated practice nightscape: landscape silhouette with trees, light-pollution glow, vignetting,
stars and a Milky Way band. Writes the JPG and the true horizon (row of the sky/ground edge for every column)."""
import json, sys
import numpy as np, cv2

out_jpg, out_json = sys.argv[1], sys.argv[2]
W, H = 3000, 2000
rng = np.random.default_rng(42)

def fractal_1d(n, rough, seed):
    r = np.random.default_rng(seed); pts = np.array([0.0, 0.0]); amp = 1.0
    while len(pts) < n:
        mid = (pts[:-1] + pts[1:]) / 2 + r.normal(0, amp, len(pts) - 1)
        new = np.empty(len(pts) * 2 - 1); new[0::2] = pts; new[1::2] = mid; pts = new; amp *= rough
    return np.interp(np.linspace(0, len(pts) - 1, n), np.arange(len(pts)), pts)

x = np.arange(W)
ridge = 0.70 * H + 0.07 * H * fractal_1d(W, 0.55, 3) / 1.2 - 0.05 * H * np.exp(-((x - 0.35 * W) / (0.12 * W)) ** 2)
hy = ridge.copy()
for _ in range(38):   # pine trees on the left and right edges
    cx = rng.choice([rng.uniform(0, 0.28 * W), rng.uniform(0.82 * W, W)])
    th, tw = rng.uniform(0.05, 0.14) * H, rng.uniform(0.012, 0.025) * W
    tri = np.clip(1 - np.abs(x - cx) / (tw / 2), 0, 1)
    prof = np.where(tri > 0, np.interp(cx, x, ridge) + 0.01 * H - th * tri * (1 + 0.12 * np.sin(x * 0.9)), np.inf)
    hy = np.minimum(hy, prof)

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
sky = np.clip(hy[None, :] - yy + 0.5, 0, 1).astype(np.float32)          # 1 in the sky, 0 on the ground (antialiased)

img = np.zeros((H, W, 3), np.float32)
# sky: dark blue, brighter toward the horizon, with an orange light-pollution dome on the right
smooth_ridge = cv2.GaussianBlur(ridge.astype(np.float32).reshape(1, -1), (0, 0), 60).ravel()
above = np.clip((smooth_ridge[None, :] - yy) / H, 0, 1)
img += np.array([0.035, 0.045, 0.075], np.float32)
img += np.array([0.10, 0.10, 0.12], np.float32) * np.exp(-above / 0.18)[..., None]
dome = np.exp(-above / 0.22) * np.exp(-((xx - 0.78 * W) / (0.30 * W)) ** 2)
img += np.array([0.34, 0.20, 0.09], np.float32) * dome[..., None]
# Milky Way band, tilted, with dust lanes
def noise(scale, seed):
    r = np.random.default_rng(seed); small = r.random((H // scale + 2, W // scale + 2)).astype(np.float32)
    return cv2.GaussianBlur(cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), scale / 3)
d = ((xx - 0.45 * W) * np.cos(1.15) + (yy - 0.30 * H) * np.sin(1.15)) / W
band = np.exp(-(d / 0.07) ** 2) * (0.55 + 0.6 * noise(60, 5)) * (1 - 0.75 * np.clip(noise(25, 7) * 2 - 0.6, 0, 1) * np.exp(-(d / 0.025) ** 2))
img += np.array([0.20, 0.18, 0.15], np.float32) * np.clip(band, 0, None)[..., None]
# stars
stars = np.zeros((H, W, 3), np.float32)
n = 9000; sx = rng.integers(0, W, n); sy = rng.integers(0, H, n); f = rng.pareto(1.6, n) * 0.25 + 0.15
col = np.stack([1 + rng.normal(0, 0.12, n), np.ones(n), 1 - rng.normal(0, 0.12, n)], 1)
np.add.at(stars, (sy, sx), (f[:, None] * col).astype(np.float32))
stars = cv2.GaussianBlur(stars, (0, 0), 1.1) * 7
img += stars
# vignetting
r2 = ((xx - W / 2) ** 2 + (yy - H / 2) ** 2) / ((W / 2) ** 2 + (H / 2) ** 2)
img *= (1 - 0.45 * r2)[..., None]
# foreground: dark rocky ground with faint light on the slopes, trees darker
ground = np.array([0.05, 0.055, 0.045], np.float32) * (0.7 + 0.6 * noise(8, 11))[..., None]
ground += np.array([0.035, 0.03, 0.02], np.float32) * np.clip((yy - smooth_ridge[None, :]) / (0.3 * H), 0, 1)[..., None] * noise(40, 13)[..., None]
img = img * sky[..., None] + ground * (1 - sky[..., None])
img += rng.normal(0, 0.008, img.shape).astype(np.float32)
out = np.clip(np.power(np.clip(img, 0, 1), 1 / 1.6) * 255, 0, 255).astype(np.uint8)
cv2.imwrite(out_jpg, out[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
json.dump({'W': W, 'H': H, 'horizon': [round(float(v), 2) for v in hy]}, open(out_json, 'w'))
print('done', out.shape)
