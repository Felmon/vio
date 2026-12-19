"""Regenerate VIO's icon and transparent homepage marks with Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).parent / 'assets'
S = 6
WHITE = '#ffffff'
MINT = '#54ffda'
BLUE = '#1646e2'

def render(mark=False, dark=False):
    im = Image.new('RGBA', (512*S, 512*S))
    d = ImageDraw.Draw(im)
    def circle(x, y, r, color):
        d.ellipse(tuple(round(v*S) for v in (x-r,y-r,x+r,y+r)), fill=color)
    def shape(points, color):
        d.polygon([(round(x*S),round(y*S)) for x,y in points], fill=color)
    def line(points, width, color):
        d.line([(x*S,y*S) for x,y in points], fill=color, width=width*S, joint='curve')
        for x,y in points:
            circle(x,y,width/2,color)
    def compass(x, y, scale, ink, needle):
        circle(x,y,68*scale,ink)
        circle(x,y,40*scale,(0,0,0,0))
        shape([(x+a*scale,y+b*scale) for a,b in [(-24,24),(-10,-10),(24,-24),(10,10)]],needle)
    if mark:
        compass(256,256,3.55,WHITE if dark else BLUE,MINT if dark else '#00b79e')
    else:
        line([(106,203),(155,309),(204,203)],30,WHITE)
        line([(249,245),(249,309)],30,WHITE)
        circle(249,206,16,MINT)
        compass(353,256,1,WHITE,MINT)
    return im.resize((512,512),Image.Resampling.LANCZOS)

if __name__ == '__main__':
    bg = Image.new('RGB',(512,512))
    for y in range(512):
        for x in range(512):
            t = (0.35*x+0.65*y)/511
            bg.putpixel((x,y),tuple(round(a*(1-t)+b*t) for a,b in zip((45,108,255),(29,25,186))))
    fg = render()
    fg.save(OUT/'wordmark.png')
    bg.save(OUT/'background.png')
    bg.paste(fg,mask=fg)
    bg.save(OUT/'vio.png')
    bg.save(OUT/'foreground.png')
    for dark in [True,False]:
        render(True,dark).save(OUT/('mark-dark.png' if dark else 'mark-light.png'))
