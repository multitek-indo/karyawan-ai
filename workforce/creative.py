"""Deterministic, offline brand layouts. No generated imagery or external services."""
import re
from PIL import Image, ImageDraw, ImageFont, ImageOps

FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BRAND="MULTITEK INDONESIA"
SITE="multitekindo.com"
MAX_PIXELS=24_000_000
STYLES={
    "industrial": {"bg":"#101e30","panel":"#1b3047","text":"#ffffff","muted":"#a8c2d0","accent":"#62c9df"},
    "light": {"bg":"#f5f7f9","panel":"#e3eaf0","text":"#172b40","muted":"#435b6b","accent":"#087c92"},
    "minimal": {"bg":"#f7f4ee","panel":"#e8e3d9","text":"#252c30","muted":"#565f64","accent":"#176c70"},
}

def parse_brief(brief):
    value=brief.strip()
    style="industrial"
    if value.startswith("[style:"):
        match=re.match(r"^\[style:([a-z]+)\]\s*",value)
        if not match or match[1] not in STYLES:
            raise ValueError("unknown style preset")
        style=match[1]
        value=value[match.end():].strip()
    if not value or len(value)>4000:
        raise ValueError("invalid creative headline")
    return style,value

def wrap(draw,text,font,width):
    lines=[]
    for paragraph in text.splitlines():
        line=""
        for word in paragraph.split():
            if draw.textlength(word,font=font)>width:
                return None
            trial=(line+" "+word).strip()
            if draw.textlength(trial,font=font)>width:
                lines.append(line); line=word
            else:
                line=trial
        if line:
            lines.append(line)
    return lines

def headline(draw,text,width,height):
    for size in range(68,29,-2):
        font=ImageFont.truetype(BOLD,size)
        lines=wrap(draw,text,font,width)
        step=int(size*1.27)
        if lines and len(lines)*step<=height:
            return font,lines,step
    raise ValueError("headline too long for layout; use shorter copy")

def render(src,brief,out,vertical=False):
    style,title=parse_brief(brief)
    p=STYLES[style]
    w,h=(1080,1920) if vertical else (1080,1350)
    margin=56
    canvas=Image.new("RGB",(w,h),p["bg"])
    d=ImageDraw.Draw(canvas)
    brand_font=ImageFont.truetype(BOLD,33)
    small=ImageFont.truetype(FONT,30)
    d.rectangle((margin,48,margin+64,56),fill=p["accent"])
    d.text((margin,78),BRAND,font=brand_font,fill=p["text"])
    # Preserve the whole submitted image, including edges. No AI alteration.
    x,y,pw,ph=margin,160,w-2*margin,(1060 if vertical else 720)
    d.rounded_rectangle((x,y,x+pw,y+ph),radius=22,fill=p["panel"])
    with Image.open(src) as raw:
        if raw.width*raw.height>MAX_PIXELS:
            raise ValueError("image too large")
        raw=ImageOps.exif_transpose(raw)
        photo=ImageOps.contain(raw.convert("RGB"),(pw-32,ph-32),Image.Resampling.LANCZOS)
        canvas.paste(photo,(x+(pw-photo.width)//2,y+(ph-photo.height)//2))
    title_y=y+ph+48
    footer_y=h-90
    font,lines,step=headline(d,title,w-2*margin,footer_y-title_y-36)
    for i,line in enumerate(lines):
        d.text((margin,title_y+i*step),line,font=font,fill=p["text"],anchor="lt")
    d.line((margin,footer_y-26,w-margin,footer_y-26),fill=p["accent"],width=3)
    d.text((margin,footer_y),SITE,font=small,fill=p["muted"],anchor="lt")
    canvas.save(out,"PNG")
