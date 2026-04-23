from PIL import Image, ImageDraw

def draw_bear(offset_y=0, blink=False):
    size = 128
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    body_color = (150, 130, 110, 255)
    belly_color = (240, 240, 240, 255)
    eye_color = (30, 30, 30, 255)

    # 头
    draw.ellipse((32, 20 + offset_y, 96, 84 + offset_y), fill=body_color)

    # 耳朵
    draw.ellipse((20, 10 + offset_y, 50, 40 + offset_y), fill=body_color)
    draw.ellipse((78, 10 + offset_y, 108, 40 + offset_y), fill=body_color)

    # 身体
    draw.ellipse((28, 60 + offset_y, 100, 120 + offset_y), fill=body_color)

    # 手
    draw.ellipse((10, 70 + offset_y, 40, 100 + offset_y), fill=body_color)
    draw.ellipse((88, 70 + offset_y, 118, 100 + offset_y), fill=body_color)

    # 肚子
    draw.ellipse((50, 80 + offset_y, 78, 108 + offset_y), fill=belly_color)

    # 鼻子区域
    draw.ellipse((54, 48 + offset_y, 74, 68 + offset_y), fill=belly_color)

    # 👀 眼睛（眨眼效果）
    if blink:
        draw.line((50, 52 + offset_y, 58, 52 + offset_y), fill=eye_color, width=2)
        draw.line((70, 52 + offset_y, 78, 52 + offset_y), fill=eye_color, width=2)
    else:
        draw.ellipse((52, 50 + offset_y, 58, 56 + offset_y), fill=eye_color)
        draw.ellipse((70, 50 + offset_y, 76, 56 + offset_y), fill=eye_color)

    # 👃 鼻子
    draw.ellipse((62, 58 + offset_y, 66, 62 + offset_y), fill=eye_color)

    # 🙂 嘴巴
    draw.arc((58, 60 + offset_y, 70, 72 + offset_y), start=200, end=340, fill=eye_color, width=2)

    return img


frames = []
offsets = [0, 1, 2, 1, 0, -1, -2, -1]

for i, offset in enumerate(offsets):
    blink = (i == 3 or i == 4)  # 中间帧眨眼
    frame = draw_bear(offset, blink)
    frames.append(frame)

frames[0].save(
    "cute_bear_pet.gif",
    save_all=True,
    append_images=frames[1:],
    duration=120,
    loop=0,
    disposal=2
)

print("生成完成：cute_bear_pet.gif")