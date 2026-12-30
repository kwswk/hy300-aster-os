"""Generate an original Aster mark for Android BootAnimation. Pillow >=9.1."""
from io import BytesIO
from math import cos, pi, sin
from zipfile import ZipFile, ZipInfo
from PIL import Image, ImageDraw

# Single-line letter paths on a 32 x 44 grid.
GLYPHS = [
 [[(0,44),(16,0),(32,44)],[(6,30),(26,30)]],
 [[(31,5),(24,1),(11,1),(4,5),(2,12),(6,18),(26,25),(30,31),(29,38),(22,43),(9,43),(1,38)]],
 [[(0,1),(32,1)],[(16,1),(16,44)]],
 [[(30,1),(3,1),(3,43),(30,43)],[(3,22),(26,22)]],
 [[(3,44),(3,1),(21,1),(28,5),(30,12),(28,19),(21,23),(3,23)],[(16,23),(32,44)]]
]
def ease(a):
    t=max(0,min(1,a))
    return t*t*(3-2*t)

def frame(index):
    scale=3
    im=Image.new('RGB',(512*scale,192*scale))
    draw=ImageDraw.Draw(im)
    def pt(x,y):return round(x*scale),round(y*scale)
    t=ease(index/18)
    glow=(1-cos(2*pi*max(0,index-36)/48))/2
    mint=tuple(round(v*t*(1-.20*glow)) for v in (141,244,220))
    size=t*(37+3*glow)
    x=256-155*ease((index-7)/20)
    star=[]
    for i in range(128):
        a=2*pi*i/128
        star.append(pt(x+size*cos(a)**3,96+size*sin(a)**3))
    draw.polygon(star,fill=mint)
    for n,paths in enumerate(GLYPHS):
        alpha=ease((index-14-2*n)/13)
        for path in paths:
            draw.line([pt(163+n*54+u,74+v+8*(1-alpha)) for u,v in path],
                      fill=tuple(round(v*alpha) for v in (239,246,255)),width=5*scale,joint='curve')
    return im.resize((512,192),Image.Resampling.LANCZOS)

def generate(path, *, compact=False):
    with ZipFile(path,'x') as z:
        z.writestr(ZipInfo('desc.txt'),b'512 192 24\np 1 0 part0\np 0 0 part1\n')
        for i in range(84):
            buf=BytesIO()
            image=frame(i)
            if compact:
                image=image.convert('RGB').quantize(colors=64, dither=Image.Dither.NONE)
            image.save(buf,format='PNG')
            part,n=(0,i) if i<36 else (1,i-36)
            z.writestr(ZipInfo(f'part{part}/{n:04}.png'),buf.getvalue())
