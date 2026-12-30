from PIL import Image, ImageDraw, ImageFilter
S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
# diagonal gradient deep navy -> teal
for y in range(S):
    for x in range(0, S, 4):
        r_ = (x + y) / (2 * S)
        r = int(11 + (20 - 11) * r_)
        g = int(32 + (184 - 32) * r_)
        b = int(64 + (166 - 64) * r_)
        ImageDraw.Draw(img).rectangle((x, y, x + 4, y + 1), fill=(r, g, b, 255))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle((8, 8, S - 8, S - 8), radius=110, fill=255)
img.putalpha(mask)
d = ImageDraw.Draw(img)
# glowing bridge arc
glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.arc((86, 150, 426, 430), start=180, end=360, fill=(94, 234, 212, 160), width=34)
img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(18)))
d = ImageDraw.Draw(img)
d.arc((86, 150, 426, 430), start=180, end=360, fill=(255, 255, 255, 255), width=26)
d.line([(86, 290), (426, 290)], fill=(255, 255, 255, 255), width=24)
for x in (146, 256, 366):
    top = 290 - int((140 ** 2 - (x - 256) ** 2) ** 0.5) if abs(x - 256) < 140 else 290
    d.line([(x, top + 10), (x, 350)], fill=(204, 251, 241, 235), width=16)
for cx, cy, rad in [(86, 290, 30), (426, 290, 30), (256, 150, 34)]:
    d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad),
              fill=(4, 33, 28, 255), outline=(255, 255, 255, 255), width=12)
d.ellipse((246, 140, 266, 160), fill=(94, 234, 212, 255))
img.save(r"D:\agent\jetmcp-bridge\icon.ico",
         sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.save(r"D:\agent\jetmcp-bridge\icon.png")
print("icon v2 created")
