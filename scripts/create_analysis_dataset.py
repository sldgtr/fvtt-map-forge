"""Original CC0 synthetic maps with authored structural ground truth."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def create_dataset(root=Path("resources/evaluation")):
    root.mkdir(parents=True, exist_ok=True)
    base = [(100,100,700,100),(700,100,700,500),(700,500,100,500),(100,500,100,100),
            (400,100,400,260),(400,320,400,500)]
    door = (400,260,400,320)
    cave = [(130,240),(160,150),(250,100),(330,135),(410,85),(480,130),(620,105),
            (700,160),(665,240),(720,320),(650,390),(630,465),(525,490),(455,445),
            (370,505),(285,450),(200,480),(130,410),(165,320)]
    manifest = []
    categories = ("clean_dungeon", "gridless", "visible_grid", "cave", "ruins", "furnished", "painted_synthetic", "scanned")
    for index, name in enumerate(categories):
        image = Image.new("RGB", (800,600), "#e6ddc8")
        draw = ImageDraw.Draw(image)
        walls, doors, preset = list(base), [door], "dungeon"
        if name == "painted_synthetic":
            rng = np.random.default_rng(4127)
            pixels = rng.normal(155, 19, (600,800,3)).clip(0,255).astype(np.uint8)
            image = Image.fromarray(pixels).filter(ImageFilter.GaussianBlur(1.2))
            draw = ImageDraw.Draw(image)
            for _ in range(120):
                x, y = rng.integers(10,780), rng.integers(10,580)
                radius = int(rng.integers(5,35))
                draw.ellipse((x-radius,y-radius,x+radius,y+radius), fill=(95,111,96), outline=(65,80,65), width=2)
        if name == "visible_grid":
            for x in range(0,800,50):
                draw.line((x,0,x,600), fill="#858585", width=1)
            for y in range(0,600,50):
                draw.line((0,y,800,y), fill="#858585", width=1)
        if name == "gridless":
            walls = [(100,100,650,100),(650,100,720,220),(720,220,720,480),
                     (720,480,180,480),(180,480,100,360),(100,360,100,100)]
            doors = []
        if name == "ruins":
            walls = [(100,150,320,150),(380,150,680,150),(680,150,680,350),
                     (650,430,440,480),(360,480,160,400),(100,350,100,200)]
            doors = []
        if name == "cave":
            image = Image.new("RGB", (800,600), "#2a2b2d")
            draw = ImageDraw.Draw(image)
            draw.polygon(cave, fill="#e6ddc8")
            walls = [(*a,*b) for a,b in zip(cave,cave[1:]+cave[:1])]
            doors, preset = [], "cave"
        else:
            for wall in walls:
                draw.line(wall, fill="#23272a" if name != "painted_synthetic" else "#626060", width=12)
            for x1,y1,x2,y2 in doors:
                draw.line((x1,y1,x1+50,y1),fill="#65503a",width=3)
                draw.arc((x1-50,y1-50,x1+50,y1+50),0,90,fill="#65503a",width=2)
        if name == "furnished":
            for box in ((170,180,230,240),(520,170,590,225),(180,340,255,395),(530,370,590,420)):
                draw.rectangle(box,fill="#a99175",outline="#47413c",width=3)
            draw.text((220,290),"HALL 12",fill="#292929")
            draw.rectangle((5,5,795,595),outline="#555555",width=2)
        if name == "scanned":
            preset = "scanned"
            rng = np.random.default_rng(812)
            pixels = np.array(image).astype(float)
            lighting = np.linspace(0.64,1,800)[None,:,None]
            pixels = np.clip(pixels*lighting+rng.normal(0,6,pixels.shape),0,255).astype(np.uint8)
            image = Image.fromarray(pixels).filter(ImageFilter.GaussianBlur(0.8))
        image.save(root/f"{name}.png")
        record = {"name": name, "file": f"{name}.png", "preset": preset,
                  "grid": {"grid_size":50,"offset_x":0,"offset_y":0},
                  "walls": [{"x1":w[0],"y1":w[1],"x2":w[2],"y2":w[3],"type":"wall"} for w in walls],
                  "doors": [{"x1":w[0],"y1":w[1],"x2":w[2],"y2":w[3],"type":"door"} for w in doors]}
        manifest.append(record)
    (root/"ground-truth.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    (root/"LICENSE.txt").write_text("Original synthetic evaluation maps and authored ground truth: CC0 1.0 Universal.\n"
                                   "The painted_synthetic image is a procedural texture stress test, not a real artist-painted map.\n",encoding="utf-8")
    return manifest


if __name__ == "__main__":
    create_dataset()
