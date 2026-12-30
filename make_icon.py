from PIL import Image, ImageDraw, ImageFont
size = 256
img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# rounded square gradient teal->dark
for y in range(size):
    ratio = y / size
    r = int(20 + (13 - 20) * ratio)
    g = int(184 + (148 - 184) * ratio)
    b = int(166 + (136 - 166) * ratio)
    d.line([(0, y), (size, y)], fill=(r, g, b, 255))
mask = Image.new("L", (size, size), 0)
ImageDraw.Draw(mask).rounded_rectangle((0, 0, size, size), radius=56, fill=255)
img.putalpha(mask)
d = ImageDraw.Draw(img)
# bridge arc + nodes
d.arc((38, 70, 218, 210), start=180, end=360, fill=(255, 255, 255, 255), width=16)
d.line([(38, 140), (218, 140)], fill=(255, 255, 255, 255), width=14)
for x in (58, 128, 198):
    d.line([(x, 140), (x, 178)], fill=(255, 255, 255, 220), width=10)
for cx, cy in [(38, 140), (218, 140), (128, 72)]:
    d.ellipse((cx - 17, cy - 17, cx + 17, cy + 17), fill=(4, 33, 28, 255),
              outline=(255, 255, 255, 255), width=7)
img.save(r"D:\agent\jetmcp-bridge\icon.ico",
         sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.save(r"D:\agent\jetmcp-bridge\icon.png")
print("icon created")
