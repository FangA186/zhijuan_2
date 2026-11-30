from PIL import Image
from pathlib import Path
from collections import Counter
p=Path(__file__).parent
for rid in ['rId19','rId25']:
 im=Image.open(p/f'math8-source-{rid}.png').convert('L');w,h=im.size
 points={(x,y) for y in range(h) for x in range(34,273) if im.getpixel((x,y))<128};boxes=[]
 while points:
  seed=points.pop();todo=[seed];group=[seed]
  while todo:
   x,y=todo.pop()
   for dx,dy in ((-1,-1),(0,-1),(1,-1),(-1,0),(1,0),(-1,1),(0,1),(1,1)):
    n=(x+dx,y+dy)
    if n in points:points.remove(n);todo.append(n);group.append(n)
  box=(min(x for x,y in group),min(y for x,y in group),max(x for x,y in group),max(y for x,y in group));boxes.append((box,len(group)))
 print(rid,len(boxes),Counter((b[0][2]-b[0][0]+1,b[0][3]-b[0][1]+1,b[1]) for b in boxes));print(sorted(boxes)[:6])
