import sys
sys.dont_write_bytecode=True
from pathlib import Path
import json,random,shutil
from PIL import Image,ImageDraw,ImageFont
root=Path(sys.argv[1]);destination=Path(sys.argv[2]);destination.mkdir(parents=True,exist_ok=False)
plan=json.loads((root/'format-plan.json').read_text());cases=json.loads((root/'image-cases.json').read_text())
offsets=[n for n in plan['protocol']['quality_seed_offsets'] if n]
rng=random.Random(20261023);rng.shuffle(offsets);mapping={}
font=ImageFont.load_default(size=18);small=ImageFont.load_default(size=14)
cell=384;pw=768;ph=840
for index,offset in enumerate(offsets,1):
 formats=list(plan['formats']);rng.shuffle(formats);row={};folder=destination/f'set-{index}';folder.mkdir()
 sheet=Image.new('RGB',(pw*2,ph*2),'#dddddd');draw=ImageDraw.Draw(sheet)
 for i,item in enumerate(formats):
  code='ABC'[i];row[code]=dict(size=item['size'],offset=offset);left=(i%2)*pw;top=(i//2)*ph
  draw.text((left+8,top+4),f'Set {index} / {code}',font=font,fill='black')
  for n,case in enumerate(cases['quality_cases']):
   seed=(case['seed']+offset)%2**32
   source=root/item['size']/f"quality-{case['id']}-seed-{seed}.png"
   target=folder/f"{code}-{case['id']}.png";shutil.copy2(source,target)
   image=Image.open(source).convert('RGB');image.thumbnail((cell-12,cell-28),Image.Resampling.LANCZOS)
   x=left+(n%2)*cell;y=top+32+(n//2)*(cell+16)
   draw.text((x+8,y),case['id'],font=small,fill='black')
   sheet.paste(image,(x+(cell-image.width)//2,y+24+(cell-28-image.height)//2))
 sheet.save(destination/f'set-{index}.png');mapping[str(index)]=row
(destination/'mapping.json').write_text(json.dumps(mapping,indent=2)+'\n')
print('Created five label-hidden review sheets and coded originals; keep mapping unopened until verdicts are recorded.')
