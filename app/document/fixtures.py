"""Original CC0 miniature adventure, no third-party book content."""
import io

import pymupdf
from PIL import Image, ImageDraw


def make_adventure(path):
    with pymupdf.open() as doc:
        for i in range(3):
            page = doc.new_page(width=600, height=800)
            page.insert_text((40, 25), "The Blackstone Adventure", fontsize=8)
            page.insert_text((290, 780), str(i + 1), fontsize=8)
            if i == 0:
                page.insert_text((40, 85), "Chapter 1: Borderlands", fontsize=22, fontname="hebo")
                page.insert_text((40, 130), "Blackstone Keep", fontsize=18, fontname="hebo")
                page.insert_text((40, 170), "An abandoned keep watches the valley.", fontsize=10)
                map_image = Image.new("RGB", (800, 600), "#e5dcc8")
                draw = ImageDraw.Draw(map_image)
                for x in range(0, 800, 50):
                    draw.line((x, 0, x, 600), fill="#aaa290")
                for y in range(0, 600, 50):
                    draw.line((0, y, 800, y), fill="#aaa290")
                draw.rectangle((100, 100, 700, 500), outline="black", width=10)
                data = io.BytesIO()
                map_image.save(data, "PNG")
                page.insert_image(pymupdf.Rect(40, 200, 560, 590), stream=data.getvalue())
                page.insert_text((200, 300), "A1", fontsize=12)
                page.insert_text((400, 480), "2", fontsize=12)
                page.insert_text((40, 615), "Map of Blackstone Keep", fontsize=10)
            elif i == 1:
                page.insert_text((40, 90), "A1. Entrance Hall", fontsize=14, fontname="hebo")
                page.insert_text((40, 120), "The iron gate stands open.", fontsize=10)
                page.insert_text((40, 190), "2. Guard Room", fontsize=14, fontname="hebo")
                page.insert_text((40, 220), "A brass bell hangs above the door.", fontsize=10)
                page.draw_rect(pymupdf.Rect(35, 245, 285, 310), fill=(.9, .9, .85))
                page.insert_text((45, 270), "Cold wind carries the scent of rain.", fontsize=10)
                page.insert_text((330, 90), "Captain Varro", fontsize=14, fontname="hebo")
                page.insert_text((330, 120), "Captain Varro commands the guards.", fontsize=10)
                portrait = Image.new("RGB", (180, 240), "#e4dac7")
                draw = ImageDraw.Draw(portrait)
                draw.ellipse((45, 25, 135, 130), fill="#b58358")
                draw.rectangle((25, 130, 155, 235), fill="#4b5964")
                data = io.BytesIO()
                portrait.save(data, "PNG")
                page.insert_image(pymupdf.Rect(330, 150, 510, 390), stream=data.getvalue())
                page.insert_text((330, 410), "Captain Varro", fontsize=10)
                page.insert_text((330, 480), "Area 4: Laboratory", fontsize=14, fontname="hebo")
                page.insert_text((330, 510), "Glass jars line the shelves.", fontsize=10)
            else:
                page.insert_text((40, 90), "Travel Encounters", fontsize=18, fontname="hebo")
                for y in (130, 160, 190, 220):
                    page.draw_line((40, y), (400, y))
                for x in (40, 100, 400):
                    page.draw_line((x, 130), (x, 220))
                for y, first, second in [(150, "d6", "Encounter"), (180, "1", "Wolves"), (210, "2", "Travellers")]:
                    page.insert_text((50, y), first, fontsize=10)
                    page.insert_text((110, y), second, fontsize=10)
        page = doc.new_page(width=600, height=800)
        image = Image.new("RGB", (600, 800), "white")
        ImageDraw.Draw(image).text((40, 70), "Scanned handout: The gate opens at dusk.", fill="black", font_size=18)
        data = io.BytesIO()
        image.save(data, "PNG")
        page.insert_image(page.rect, stream=data.getvalue())
        doc.save(path)
    return path
