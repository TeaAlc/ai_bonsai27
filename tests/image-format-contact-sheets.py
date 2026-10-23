#!/usr/bin/env -S python3 -B
"""Build labeled visual-review sheets without changing original generated PNGs."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory',type=Path)
parser.add_argument('--destination',type=Path,required=True)
args=parser.parse_args()
report=json.loads((args.directory/'report.json').read_text())
ready=[r for r in report['formats'] if r['completed']]
font=ImageFont.load_default(size=18)
small=ImageFont.load_default(size=14)
args.destination.mkdir(parents=True,exist_ok=True)
cell=384; panel_width=cell*2;panel_height=cell*2+72
for offset in range(0,len(ready),4):
 group=ready[offset:offset+4]
 sheet=Image.new('RGB',(panel_width*2,panel_height*2),'#dddddd');draw=ImageDraw.Draw(sheet)
 for i,shape in enumerate(group):
  left=(i%2)*panel_width;top=(i//2)*panel_height
  draw.text((left+8,top+4),shape['size']+' / '+shape['role'],font=font,fill='black')
  for n,case in enumerate(('relations','attribute-binding','text-and-scene','scoped-counting')):
   path=args.directory/shape['size']/('quality-'+case+'.png')
   image=Image.open(path).convert('RGB');image.thumbnail((cell-12,cell-28),Image.Resampling.LANCZOS)
   x=left+(n%2)*cell;y=top+32+(n//2)*(cell+16)
   draw.text((x+8,y),case,font=small,fill='black')
   sheet.paste(image,(x+(cell-image.width)//2,y+24+(cell-28-image.height)//2))
 sheet.save(args.destination/f'sheet-{offset//4+1:02d}.png')
print('Sheets for',len(ready),'completed shapes')
