from PIL import Image, ImageDraw

# Create a high-resolution transparent image
size = 256
img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

orange = (255, 135, 25, 255)
dark = (25, 28, 31, 255)
white = (245, 245, 245, 255)

# Safety vest shape
vest = [
    (90, 35), (115, 35), (128, 65),
    (141, 35), (166, 35), (195, 75),
    (180, 220), (76, 220), (61, 75)
]

draw.polygon(vest, fill=orange, outline=dark, width=5)

# Central opening
draw.rectangle((119, 40, 137, 220), fill=dark)

# Reflective safety strips
draw.rectangle((75, 145, 181, 160), fill=white)
draw.rectangle((72, 185, 184, 200), fill=white)

# Downscale for smooth edges
img = img.resize((64, 64), Image.Resampling.LANCZOS)

# Save favicon
img.save("assets/favicon.png")

print("Favicon created successfully!")