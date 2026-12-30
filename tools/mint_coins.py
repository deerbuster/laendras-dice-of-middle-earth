"""Mint separate, original obverse/reverse designs for the Laendra DC models.
Uses their original thematic surface and astronomical/object geometry.
Run after build_special.py and the DSN orientation correction.
"""
from pathlib import Path
import sys,math
import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image,ImageDraw,ImageFont
from build_special import read,write,mat_img,replace_image,texture,STYLE,FONT
S=512
# Distinct heraldic, natural and astronomical symbols for the two faces.
MOTIFS={
'one-ring':('ring','flame'), 'khazad-dum':('hammer','anvil'), 'rivendell':('leaf','star'),
'shire':('door','oak'), 'lonely-mountain':('mountain','gem'),
'istan':('sail','wave'),'kourna':('sun','spear'),'vabbi':('gem','lotus'),'awakened':('scarab','crescent'),
'stellar-nursery':('star','nebula'),'event-horizon':('blackhole','orbit'),'ringed-giant':('saturn','orbit'),
'asteroid-belt':('asteroid','crater'),'cryovolcanic-moon':('snow','plume'),'molten-exoplanet':('flame','mountain'),
'grand-tour':('planet','orbit'),'wonders-of-the-cosmos':('nebula','star'),'starship-systems':('ship','circuit')}
def emblem(kind):
 im=Image.new('L',(256,256));d=ImageDraw.Draw(im)
 def l(p,w=7):d.line(p,fill=255,width=w,joint='curve')
 def e(b,w=7):d.ellipse(b,outline=255,width=w)
 def a(b,start,end,w=6):d.arc(b,start,end,fill=255,width=w)
 def p(q,w=7):l(q+[q[0]],w)
 def star(cx,cy,r,n=4):
  pts=[(cx+(r if i%2==0 else r*.32)*math.cos(-math.pi/2+i*math.pi/n),cy+(r if i%2==0 else r*.32)*math.sin(-math.pi/2+i*math.pi/n)) for i in range(n*2)];p(pts,6)
 if kind=='ring':
  e((33,67,223,189),12);e((50,83,206,173),5)
  for x,y in [(72,101),(105,88),(142,88),(179,101)]:l([(x-5,y+7),(x,y-7),(x+7,y+5)],3)
 elif kind=='flame':
  p([(128,20),(152,69),(159,96),(187,65),(210,131),(203,173),(178,211),(128,231),(80,213),(48,174),(49,132),(83,79),(95,121),(120,82)],8)
  p([(128,117),(146,151),(165,171),(158,196),(128,213),(102,196),(93,176),(112,148)],5)
 elif kind=='hammer':
  p([(27,49),(45,31),(188,31),(212,55),(212,101),(188,119),(45,119),(27,101)]);p([(100,119),(137,119),(147,222),(90,222)]);l([(52,49),(189,49)],4);l([(52,100),(188,100)],4)
 elif kind=='anvil':
  p([(25,61),(231,61),(190,103),(153,109),(158,151),(195,182),(195,206),(61,206),(61,182),(98,151),(103,109),(65,105)]);l([(67,81),(187,81)],4);l([(86,185),(170,185)],4)
 elif kind in ['leaf','oak']:
  if kind=='leaf':
   p([(128,22),(178,63),(194,112),(176,165),(128,214),(80,165),(62,112),(78,63)],7)
   l([(128,25),(128,236)],6)
   for y in (72,106,140,172):l([(128,y+17),(88 if y<140 else 105,y-12)],4);l([(128,y+17),(168 if y<140 else 151,y-12)],4)
  else:
   p([(128,27),(152,45),(150,71),(181,60),(202,81),(185,105),(214,120),(194,145),(168,143),(180,174),(157,191),(128,174),(100,191),(76,174),(88,143),(62,145),(42,120),(71,105),(54,81),(75,60),(105,71),(105,45)],7)
   l([(128,30),(128,237)],6);l([(128,148),(76,106)],4);l([(128,148),(180,106)],4)
 elif kind=='door':
  e((31,31,225,225),11);e((45,45,211,211),6)
  for x in (77,111,145,179):l([(x,62 if x in (111,145) else 77),(x,194 if x in (111,145) else 179)],4)
  e((143,121,159,137),5);l([(48,100),(85,100)],5);l([(48,156),(85,156)],5)
 elif kind=='mountain':
  p([(22,211),(72,136),(91,150),(130,36),(180,142),(193,121),(234,211)],8);l([(97,121),(130,36),(146,92),(139,111),(129,99),(117,124)],5);l([(34,228),(222,228)],5)
 elif kind=='gem':
  p([(128,26),(191,63),(223,119),(128,225),(33,119),(65,63)],8)
  l([(65,63),(191,63),(223,119),(33,119),(65,63),(128,225),(191,63)],5);l([(128,26),(128,225)],4)
 elif kind=='sail':
  l([(128,26),(128,183)],8);p([(118,40),(118,158),(45,158)],6);p([(140,53),(207,158),(140,158)],6);p([(24,183),(232,183),(198,220),(58,220)],7)
 elif kind=='wave':
  for y in (81,132,183):
   l([(25,y+12),(50,y),(73,y-8),(98,y),(122,y+12),(147,y+4),(171,y-9),(197,y-4),(231,y+10)],8)
 elif kind=='sun':
  e((77,77,179,179),8)
  for i in range(12):
   q=i*math.tau/12;l([(128+68*math.cos(q),128+68*math.sin(q)),(128+102*math.cos(q),128+102*math.sin(q))],7)
 elif kind=='spear':
  p([(128,17),(159,84),(128,116),(97,84)],8);l([(128,116),(128,239)],10);l([(85,131),(170,131)],7)
 elif kind=='lotus':
  p([(128,29),(158,82),(150,130),(128,158),(106,130),(98,82)]);p([(128,158),(67,147),(30,71),(86,90),(112,119)]);p([(128,158),(189,147),(226,71),(170,90),(144,119)]);a((40,127,216,231),0,180,7)
 elif kind=='scarab':
  e((82,68,174,210),8);e((104,32,152,80),7);l([(128,82),(128,207)],5)
  for y in (96,135,174):l([(86,y),(53,y-18),(36,y-13)],6);l([(170,y),(203,y-18),(220,y-13)],6)
 elif kind=='crescent':
  a((39,33,216,223),55,305,10);a((91,33,220,223),65,295,7);star(175,70,30)
 elif kind=='star':
  star(128,128,100,8);e((108,108,148,148),5)
 elif kind=='nebula':
  for i in range(5):
   a((32+i*8,55+i*8,224-i*8,201-i*8),195+i*10,340+i*9,5)
  star(120,128,33);star(177,77,22);star(74,176,20)
 elif kind=='blackhole':
  e((83,83,173,173),10);a((24,66,232,190),175,355,8);a((24,66,232,190),0,175,4);a((48,36,208,220),195,345,5)
 elif kind in ['orbit','planet','saturn']:
  e((63,63,193,193),8)
  # orbital arc tilted in image coordinates
  pts=[]
  for i in range(121):
   t=i*math.tau/120;x=105*math.cos(t);y=37*math.sin(t);ang=-.31
   pts.append((128+x*math.cos(ang)-y*math.sin(ang),128+x*math.sin(ang)+y*math.cos(ang)))
  l(pts,7)
  if kind=='planet':a((70,87,186,169),10,180,4);a((70,101,186,182),0,160,4)
  if kind=='orbit':star(211,56,22)
 elif kind=='asteroid':
  p([(80,34),(168,42),(217,105),(191,192),(115,223),(42,167),(28,97)],8);e((64,75,111,116),6);e((142,136,183,179),6);l([(117,48),(131,100),(211,105)],5);l([(43,166),(114,142),(115,223)],4)
 elif kind=='crater':
  e((34,34,222,222),8);e((72,62,115,106),5);e((139,126,195,182),6);e((64,139,88,163),5);e((152,65,178,91),4)
 elif kind=='snow':
  for i in range(6):
   q=i*math.tau/6;u=np.array([math.cos(q),math.sin(q)]);v=np.array([-u[1],u[0]]);c=np.array([128,128]);l([tuple(c),tuple(c+100*u)],7)
   for t in (57,78):
    for s in (-1,1):l([tuple(c+t*u),tuple(c+(t-20)*u+s*20*v)],5)
 elif kind=='plume':
  a((28,132,228,231),180,360,8)
  for x in (84,128,172):l([(128,151),(x,101),(x-10,50)],6)
  star(128,32,19)
 elif kind=='ship':
  p([(128,25),(156,89),(218,181),(155,167),(145,220),(111,220),(101,167),(38,181),(100,89)],7);l([(128,63),(128,204)],5)
 elif kind=='circuit':
  p([(85,85),(171,85),(171,171),(85,171)],8);e((107,107,149,149),6)
  for q in (0,math.pi/2,math.pi,3*math.pi/2):
   u=np.array([math.cos(q),math.sin(q)]);v=np.array([-u[1],u[0]]);c=np.array([128,128])
   for t in (-23,23):
    f=c+44*u+t*v;o=c+95*u+t*v;l([tuple(f),tuple(o)],5);e((o[0]-7,o[1]-7,o[0]+7,o[1]+7),5)
 else:raise ValueError(kind)
 return im
def layer(mask,icon,center,size):
 im=emblem(icon).resize((size,size),Image.Resampling.LANCZOS)
 mask.paste(im,(round(center[0]-size/2),round(center[1]-size/2)),im)
def mask_for(theme,side,transparent):
 m=Image.new('L',(S,S));d=ImageDraw.Draw(m)
 # concentric beaded coin border with deliberately distinct reverse.
 d.ellipse((11,11,501,501),outline=255,width=7);d.ellipse((27,27,485,485),outline=255,width=3)
 for i in range(36):
  t=math.tau*i/36;x=256+231*math.sin(t);y=256-231*math.cos(t)
  r=2 if i%3 else 4
  d.ellipse((x-r,y-r,x+r,y+r),fill=255)
 if not transparent:
  d.ellipse((72,72,440,440),outline=255,width=2)
  # ornate minted obverse and reverse in a recessed circular field.
  layer(m,MOTIFS[theme][0 if side=='H' else 1],(256,232),240)
  for x in (108,404):
   d.polygon([(x,238),(x+9,247),(x,256),(x-9,247)],fill=255)
  font=ImageFont.truetype(FONT,76)
  d.text((256,389),side,font=font,anchor='mm',fill=255)
 else:
  # Keep actual central 3D object unobscured. Distinct small relief crests at upper arc.
  layer(m,MOTIFS[theme][0 if side=='H' else 1],(256,83),90)
  font=ImageFont.truetype(FONT,75)
  d.text((256,427),side,font=font,anchor='mm',fill=255)
  for x in (93,419):
   d.polygon([(x,246),(x+10,256),(x,266),(x-10,256)],fill=255)
 return m
def mint(root):
 for file in sorted((root/'assets').glob('*-dc-special.glb')):
  theme=file.name.split('-dc-special')[0];j,b=read(file);fj,fb=read(root/'assets'/f'{theme}-df-special.glb')
  for mat in j['materials']:
   if not mat.get('name','').startswith('Readable cap '):continue
   side=mat['name'][-1];transparent=mat.get('alphaMode')=='MASK'
   col=STYLE.get(theme,(226,232,238))
   if theme=='rivendell':col=(50,92,96)
   mask=mask_for(theme,side,transparent)
   if transparent:im=Image.new('RGBA',(S,S),(0,0,0,0))
   else:
    res=mat_img(fj,fb,fj['materials'][0],'baseColorTexture');assert res
    atlas=res[1];n=atlas.width//3;tile=atlas.crop((n,0,n*2,n))
    im=tile.resize((S,S)).convert('RGBA')
   # Minted relief: black seat and bright raised metal, shadow on lower/right edges.
   from PIL.ImageFilter import MaxFilter
   shadow=mask.filter(MaxFilter(7))
   im.paste((10,16,19,255),mask=shadow)
   im.paste((*col,255),mask=mask)
   # Directional engraved relief without altering the geometry.
   a=np.asarray(mask,dtype=float)/255;h=gaussian_filter(a,1.1);dy,dx=np.gradient(h)
   variation=np.clip((dx+dy)*1.4,-.28,.28)
   rgb=np.asarray(im).copy();rgb[:,:,:3]=np.uint8(np.clip(rgb[:,:,:3].astype(float)*(1+variation[...,None]),0,255));im=Image.fromarray(rgb)
   i,_=mat_img(j,b,mat,'baseColorTexture');replace_image(j,b,i,im)
   normal=np.stack([-dx*2.8,-dy*2.8,np.ones_like(h)],-1);normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
   norm=Image.fromarray(np.uint8((normal*.5+.5)*255))
   # Replace old label relief instead of leaving the obsolete oversized H/T baked in.
   mr=Image.new('RGB',(S,S),(255,152,10));mr.paste((255,86,190),mask=mask)
   if not transparent:
    for key,img in [('normalTexture',norm),('metallicRoughnessTexture',mr)]:
     source=mat_img(fj,fb,fj['materials'][0],key)
     if source:
      orig=source[1];n=orig.width//3;orig=orig.crop((n,0,2*n,n)).resize((S,S)).convert('RGB')
      orig.paste(img,mask=shadow);img=orig
     res=mat_img(j,b,mat,key)
     if res:replace_image(j,b,res[0],img)
     else:
      block=mat['pbrMetallicRoughness'] if key=='metallicRoughnessTexture' else mat;block[key]={'index':texture(j,b,img,'Minted relief '+side)}
    # Keep the motif from glowing if the source material includes a glow map.
    em=mat_img(j,b,mat,'emissiveTexture')
    if em:img=em[1].convert('RGB');img.paste((0,0,0),mask=shadow);replace_image(j,b,em[0],img)
   else:
    mat['normalTexture']={'index':texture(j,b,norm,'Minted relief '+side)}
   print(theme,side,MOTIFS[theme][0 if side=='H' else 1],flush=True)
  write(file,j,b)
if __name__=='__main__':
 for root in sys.argv[1:]:mint(Path(root))
