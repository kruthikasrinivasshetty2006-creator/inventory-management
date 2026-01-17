from PIL import Image, ImageDraw

# Create a 32x32 icon
img = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

# Draw a simple box
draw.rectangle([8, 8, 24, 24], fill=(52, 152, 219))  # Blue color

img.save('static/favicon.ico', format='ICO', sizes=[(32, 32)])
print("Favicon created at static/favicon.ico")