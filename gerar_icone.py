"""Gera icone.png e icone.ico do HUB (quadrado escuro, H roxo)."""
from PIL import Image, ImageDraw

T = 1024
img = Image.new("RGBA", (T, T), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([32, 32, T - 32, T - 32], radius=220, fill=(23, 23, 31, 255),
                    outline=(139, 92, 246, 255), width=28)
# H: duas hastes roxas e travessao claro com no central
d.rounded_rectangle([280, 240, 420, 784], radius=50, fill=(139, 92, 246, 255))
d.rounded_rectangle([604, 240, 744, 784], radius=50, fill=(139, 92, 246, 255))
d.rounded_rectangle([280, 452, 744, 572], radius=50, fill=(236, 236, 241, 255))
d.ellipse([462, 462, 562, 562], fill=(124, 58, 237, 255), outline=(255, 255, 255, 255), width=14)
img.save("icone.png")
img.save("icone.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icone.png e icone.ico gerados")
