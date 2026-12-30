"""Rivendell source material recipe, adapted from the approved collection builder."""
import math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter,distance_transform_edt
S=512; yy,xx=np.mgrid[:S,:S];xy=np.stack([xx,yy],-1)
rng=np.random.default_rng(7071)
font_path="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def unit(a):return a/np.linalg.norm(a)
def mask():return Image.new('L',(S,S))
def noise(sig):
    a=gaussian_filter(rng.normal(size=(S,S)),sig);return a/(a.std()+1e-9)
def bevel(m,w):return np.minimum(distance_transform_edt(m),w)/w
def signed_dist(poly,coords):
    c=poly.mean(0);result=np.full(coords.shape[:-1],np.inf)
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        d=unit(b-a);norm=np.array([-d[1],d[0]])
        if (c-a)@norm<0:norm=-norm
        result=np.minimum(result,(coords-a)@norm)
    return result

def clamp(a):return np.clip(a,0,1)
def mix(a,b,m):return a*(1-m[...,None])+np.asarray(b)*m[...,None]
def curve(a,b,c,d,count=42):
    t=np.linspace(0,1,count)[:,None];return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
def line(draw,pts,width,fill=255):draw.line([tuple(map(float,p)) for p in pts],fill=fill,width=width,joint='curve')
def leaf(draw,filldraw,base,tip,width):
    axis=tip-base; perp=unit(np.array([-axis[1],axis[0]]))
    a=curve(base,base+axis*.28+perp*width,base+axis*.71+perp*width,tip)
    b=curve(tip,base+axis*.72-perp*width,base+axis*.27-perp*width,base)
    polygon=np.concatenate([a,b])
    filldraw.polygon([tuple(p) for p in polygon],fill=255)
    line(draw,polygon,4);line(draw,curve(base,base+axis*.33+perp*2,base+axis*.67-perp*2,tip),2)

def draw_number(txt,center,up,target,dist,clearance):
    # Use the identical serif glyphs from the approved d20. Rotate locally
    # for d4 vertex-facing labels, then fit the actual raster to each face.
    for font_px in range(target,55,-3):
        font=ImageFont.truetype(font_path,font_px)
        bbox=font.getbbox(txt);w=bbox[2]-bbox[0];h=bbox[3]-bbox[1]
        im=mask();d=ImageDraw.Draw(im)
        d.text((center[0]-w/2-bbox[0],center[1]-h/2-bbox[1]),txt,font=font,fill=255)
        if txt in ('6','9'):
            r=max(3,font_px*.022)
            d.ellipse((center[0]+w/2+1.7*r,center[1]+h/2-1.4*r,center[0]+w/2+3.7*r,center[1]+h/2+.6*r),fill=255)
        angle=math.degrees(math.atan2(-up[0],-up[1]))
        if abs(angle)>1e-6:im=im.rotate(angle,resample=Image.Resampling.BICUBIC,center=tuple(center))
        num=np.asarray(im)>96
        if num.any() and dist[num].min()>clearance:
            return num,font_px
    raise RuntimeError((txt,center,target))

def face_maps(poly,kind,face,vals,idx,faces):
    c=poly.mean(0);dist=signed_dist(poly,xy)
    if kind=='d8':
        val=vals[idx];j=d20shape['faceValues'].index(val)
        result={k:im.crop((j%5*S,j//5*S,(j%5+1)*S,(j//5+1)*S)) for k,im in d20maps.items()}
        return result,[{'label':str(val),**master_audit[j]}]
    num=np.zeros((S,S),bool);label_audit=[]
    if kind=='d4':
        vvals={next(j for j in range(4) if j not in ff):v for ff,v in zip(faces,vals)}
        for j,v in enumerate(face):
            up=unit(poly[j]-c);center=c+(poly[j]-c)*.45
            m,h=draw_number(str(vvals[v]),center,up,121,dist,19)
            assert not (num&m).any()
            num|=m;label_audit.append({'label':str(vvals[v]),'vertex':v,'font_px':h,'minimum_edge_px':float(dist[m].min())})
    else:
        val=vals[idx]
        label={1:'−',2:'',3:'+',4:'−',5:'',6:'+'}[val]
        target={'d6':300,'d10':252,'d100':220,'d12':240}[kind]
        center=c+np.array([0,12 if kind in ('d10','d100') else 0])
        if label:
            num,h=draw_number(label,center,np.array([0.,-1.]),target,dist,25)
            label_audit.append({"label":label,"font_px":h})
    silver=mask();leaves=mask();glints=mask()
    d=ImageDraw.Draw(silver);ld=ImageDraw.Draw(leaves);e=ImageDraw.Draw(glints)
    inner=c+(poly-c)*.93
    line(d,np.vstack([inner,inner[0]]),5)
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        L=np.linalg.norm(b-a);u=unit(b-a)
        n=np.array([-u[1],u[0]])
        if (c-(a+b)/2)@n<0:n=-n
        depth=min(1.,L/420)
        def p(t,h):return a+u*(L*t)+n*h*depth
        line(d,curve(p(.08,14),p(.33,65),p(.69,5),p(.92,17)),7)
        line(d,curve(p(.10,9),p(.28,35),p(.43,75),p(.53,30)),2)
        leaf(d,ld,p(.24,38),p(.10,34),10*depth)
        leaf(d,ld,p(.36,39),p(.48,67),13*depth)
        leaf(d,ld,p(.68,23),p(.81,49),11*depth)
        leaf(d,ld,p(.80,18),p(.90,30),7*depth)
        line(e,curve(p(.34,39),p(.37,41),p(.40,43),p(.43,43)),2)
    for a in poly:
        direction=unit(c-a);base=a+direction*26;tip=a+direction*83
        leaf(d,ld,base,tip,8)

    nm=distance_transform_edt(~num)
    # thin silver outline like the concept's raised metallic lettering.
    numrim=(nm<=4.4)&~num
    seat=(nm<=6.5)&~num&~numrim
    ornament=(np.asarray(silver)>0)&(nm>12)&(dist>4)
    greenleaf=(np.asarray(leaves)>0)&(nm>12)&(dist>4)&~ornament
    glint=(np.asarray(glints)>0)&(nm>14)&(dist>4)&~ornament

    # Pearl-like laminated wisps, broad milky clouds and localized blue-green
    # refraction simulated in base color. Keep the high-contrast core bright.
    broad=noise(31); mid=noise(9); fine=noise(1.1)
    angle=rng.uniform(-1.1,1.1)
    sx=xx*np.cos(angle)+yy*np.sin(angle); sy=-xx*np.sin(angle)+yy*np.cos(angle)
    swirl=np.sin(sx*.035+sy*.009+noise(25)*.63+noise(11)*.09)
    silk=np.power(clamp(.5+.5*swirl),5)
    sheen=clamp(.40+.23*broad+.14*mid+.22*silk)
    mint=clamp(.45+.22*noise(33)+.16*swirl)
    base=np.stack([113+87*sheen-15*mint,166+66*sheen,172+67*sheen+12*(1-mint)],-1)
    base+=fine[...,None]*1.1+silk[...,None]*np.array([13,12,12])
    # darker patchy streaks behind pearl layers, never near-black.
    base-=clamp(-broad*.25)[...,None]*np.array([13,10,9])
    # Warm-neutral silver filigree: restrained highlight rather than yellow gold.
    grain=noise((.8,7))*2+noise(6)*1.5
    metal=np.stack([187+grain,191+grain,181+grain],-1)
    leafcol=np.stack([95+35*sheen,155+39*sheen,135+40*sheen],-1)
    filigree_seat=(distance_transform_edt(~ornament)<2.6)&~ornament&(nm>12)
    base=mix(base,leafcol,greenleaf.astype(float)*.90)
    base=mix(base,[65,101,96],filigree_seat.astype(float)*.67)
    base=mix(base,metal,ornament.astype(float))
    base=mix(base,[72,111,105],seat.astype(float)*.72)
    base=mix(base,[211,218,210],numrim.astype(float))
    teal=np.stack([15+grain*.55,49+grain*.9,53+grain*.85],-1)
    base=mix(base,teal,num.astype(float))

    # normal map and roughness combine fine mineral grain with raised conductors.
    h=(sheen-.5)*.045+fine*.006-filigree_seat*.11+bevel(ornament,2.2)*.70+bevel(numrim,2)*.72+bevel(num,4)*.34-seat*.13
    h=gaussian_filter(h,.62)
    dy,dx=np.gradient(h)
    normal=np.stack([-dx*2.6,-dy*2.6,np.ones_like(h)],-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    mr=np.empty((S,S,3)); mr[...,0]=255; mr[...,1]=np.clip(95-25*sheen+fine*3,56,115);mr[...,2]=10
    mr[greenleaf]=[255,82,22];mr[ornament]=[255,88,163];mr[numrim]=[255,72,175]
    mr[num]=[255,174,4];mr[seat]=[255,160,8]
    # Very soft glimmer behind translucent-looking stone. Numerals emit nothing.
    em=np.zeros_like(base)
    shimmer=clamp((sheen-.65)*3)*clamp((mint-.42)*2)
    em+=shimmer[...,None]*[13,27,25]
    em[greenleaf]=[6,17,14];em[glint]=[13,33,29];em[num|numrim|seat]=0
    arrays={'basecolor':base,'normal':(normal*.5+.5)*255,'metalrough':mr,'emissive':em,'height':np.repeat(((h+.2)/1.3*255)[...,None],3,axis=2)}
    return {k:Image.fromarray(np.uint8(np.clip(a,0,255))) for k,a in arrays.items()},label_audit


def regenerate(order):
    global rng
    rng=np.random.default_rng(7071)
    return [face_maps(np.array([[24,24],[488,24],[488,488],[24,488]],float),"d6",[0,1,2,3],order,i,[])[0] for i in range(6)]
