from PIL import Image,ImageDraw,ImageFont,ImageFilter
from functools import lru_cache
from math import sin,cos,pi,exp,atan2,hypot,sqrt
from random import Random
from pathlib import Path
import sys,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'engine'))
import imageio_ffmpeg
W,H,D,FPS=450,800,24,30
OUT_SCALE=2.4
OUT_W,OUT_H=round(W*OUT_SCALE),round(H*OUT_SCALE)
gold=(255,218,125);ice=(131,222,255); violet=(189,155,253)
F={s:ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',s) for s in (12,14,16,18,22,24,27,30)}
def clamp(p):return max(0,min(1,p))
def label(d,x,y,s,n,c):d.text((x,y),s,font=F[n],anchor='mm',fill=c)
def star(d,x,y,r,col):
 d.polygon([(x+cos(i*pi/4)*(r if i%2==0 else .28*r),y+sin(i*pi/4)*(r if i%2==0 else .28*r)) for i in range(8)],fill=col)
SPRITES=Path(__file__).resolve().parents[1]/'assets'/'sprites'

@lru_cache(maxsize=32)
def original_letter(letter):
 with Image.open(SPRITES/f'Letter_{letter}_Color.png') as image:
  rgba=image.convert('RGBA')
  return rgba.crop(rgba.getbbox())

HAND_PATH=Path('/Users/kingboat/Desktop/Bubble Motion Studio/projects/UI/其它UI/img_v3_02189_4715f5c5-559d-4eb5-8a88-94c3fe8962dg.png')
@lru_cache(maxsize=1)
def original_hand():
 with Image.open(HAND_PATH) as image:
  rgba=image.convert('RGBA')
  return rgba.crop(rgba.getbbox())

@lru_cache(maxsize=32)
def hand_sprite(height):
 im=original_hand()
 width=max(1,round(im.width*height/im.height))
 return im.resize((width,height),Image.Resampling.LANCZOS)

def find_letter_pos(pile,ch):
 for b in pile:
  if ch in b['letters']:
   return letter_position(b,b['letters'].index(ch),0)
 return None

def draw_hand_pointer(im,d,t,pile,sources,hand_state,scale):
 idx=next((i for i,at in enumerate(timeline) if at>t-.18),len(timeline)-1)
 target_ch=all_letters[idx]
 target_at=timeline[idx]
 target_pos=sources.get(target_ch,()[:2])[:2] or find_letter_pos(pile,target_ch) or hand_state['pos']
 prev_pos=hand_state['pos']
 if t<target_at-.52:
  hx,hy=prev_pos[0],prev_pos[1]+3*sin(t*2.2)
  press_p=0.0
 elif t<target_at-.08:
  q=rotation_ease((t-(target_at-.52))/.44)
  hx=prev_pos[0]+(target_pos[0]-prev_pos[0])*q
  hy=prev_pos[1]+(target_pos[1]-prev_pos[1])*q
  press_p=0.0
 elif t<=target_at+.18:
  hx,hy=target_pos
  hand_state['pos']=target_pos
  press_p=sin(pi*clamp((t-(target_at-.08))/.26))
 else:
  hx,hy=target_pos[0],target_pos[1]+3*sin(t*2.2)
  press_p=0.0
 tap_age=t-target_at
 if 0<=tap_age<.36:
  rp=tap_age/.36
  rr=8+28*(1-(1-rp)**2)
  d.ellipse((hx-rr,hy-rr,hx+rr,hy+rr),outline=(255,255,255,round(210*(1-rp))),width=2)
 sp=hand_sprite(round(84*scale*(1-.08*press_p)))
 fx_off,fy_off=round(.12*sp.width),round(.01*sp.height)
 im.alpha_composite(sp,(round(hx*scale-fx_off),round((hy+5*press_p)*scale-fy_off)))

@lru_cache(maxsize=256)
def letter_sprite(letter,height):
 im=original_letter(letter)
 width=max(1,round(im.width*height/im.height))
 return im.resize((width,height),Image.Resampling.LANCZOS)

@lru_cache(maxsize=8)
def title_banner(text,letter_h,scale,shadow_rgb=(68,36,14)):
 h=round(letter_h*scale)
 gap=round(1.4*scale)
 word_gap=round(10*scale)
 items=[]
 total_w=0
 letter_idx=0
 for ch in text:
  if ch==' ':
   items.append(None)
   total_w+=word_gap
  else:
   b_scale=1.06 if ch in 'BWD' else (.97 if letter_idx%2==1 else 1.02)
   sp=letter_sprite(ch,round(h*b_scale))
   tilt=((-1)**letter_idx)*4.5
   sp=sp.rotate(tilt,resample=Image.Resampling.BICUBIC,expand=True)
   items.append(sp)
   total_w+=sp.width+gap
   letter_idx+=1
 pad=round(10*scale)
 arc_h=round(8*scale)
 canvas=Image.new('RGBA',(total_w+pad*2,h+pad*2+arc_h*2))
 shadow=Image.new('RGBA',canvas.size)
 sx_off,sy_off=round(1.8*scale),round(2.8*scale)
 x=pad
 mid_x=pad+total_w/2
 for item in items:
  if item is None:
   x+=word_gap
   continue
  cx_i=x+item.width/2
  norm=(cx_i-mid_x)/max(1,total_w/2)
  y=round(pad+arc_h*(1-cos(norm*pi*.5))+(h-item.height)/2)
  alpha_ch=item.getchannel('A')
  sh_tile=Image.new('RGBA',item.size,(*shadow_rgb,0))
  sh_tile.putalpha(alpha_ch.point(lambda a:round(a*.48)))
  shadow.alpha_composite(sh_tile,(x+sx_off,y+sy_off))
  canvas.alpha_composite(item,(x,y))
  x+=item.width+gap
 shadow=shadow.filter(ImageFilter.GaussianBlur(max(1,round(2.4*scale))))
 return Image.alpha_composite(shadow,canvas)

def glyph(draw,x,y,letter,color,n):
 is_vector=isinstance(draw,VectorDraw)
 scale=AA if is_vector else 1
 canvas=draw.draw._image if is_vector else draw._image
 sprite=letter_sprite(letter,round((n+2)*scale))
 canvas.alpha_composite(sprite,(round(x*scale-sprite.width/2),round(y*scale-sprite.height/2)))
def wood_board():
 grain = Random(52)
 rows = [grain.uniform(-2.5, 2.5) for _ in range(OUT_H)]
 pixels = []
 for y in range(OUT_H):
  ly = y / OUT_SCALE
  for x in range(OUT_W):
   lx = x / OUT_SCALE
   ripple = sin(ly*.123 + sin(lx*.009)*1.3) + .45*sin(ly*.39+lx*.012)
   light = 13*exp(-((lx-210)/220)**2-((ly-265)/440)**2)
   edge = 18*((lx-225)/225)**2 + 11*(ly/H)**2
   value = ripple*3 + rows[y] + light - edge
   pixels.append(tuple(round(base+value) for base in (228,184,128)))
 board=Image.new('RGB',(OUT_W,OUT_H))
 board.putdata(pixels)
 return board.convert('RGBA')

bg=wood_board()
def shell(r):
 with Image.open(SPRITES/'bubble.png') as image:
  art=image.convert('RGBA').resize((r*2,r*2),Image.Resampling.LANCZOS)
 canvas=Image.new('RGBA',(r*2+8,r*2+8))
 canvas.alpha_composite(art,(4,4))
 return canvas

W,H,D,FPS=450,800,60,60
OUT_SCALE=2.4
OUT_W,OUT_H=round(W*OUT_SCALE),round(H*OUT_SCALE)
taps=[1.5,4.0,8.05,11.10,15.0]
shells={r:shell(r) for r in (61,70)}
def ease(t):
 t=clamp(t)
 return t*t*(3-2*t)
def tr(x,y,a,p):
 u,v=p
 return x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a)
def path(d,pts,c,w):
 d.line(pts+pts[:1],fill=c,width=w,joint='curve')
WOOD_PALETTES = (
 ((112,53,28),(172,86,44),(237,186,111)),
 ((82,43,29),(155,66,39),(247,200,119)),
 ((103,54,29),(233,154,71),(255,226,164)),
)

@lru_cache(maxsize=16)
def petal(radius, twist):
 # The radial profile bends each wooden slat into a leaf.
 return tuple((24+(radius-24)*sin(pi*i/30)**.92, twist*(i/30-.5))
              for i in range(31))

def mechanism_parts(layer):
 """Return individual wooden pieces in polar coordinates around their hinge."""
 if layer == 0:
  for band,(count,radius,twist) in enumerate(((10,144,1.88),(10,133,-1.63),(10,96,1.5))):
   for j in range(count):
    angle=pi/2+2*pi*j/count+band*.13
    yield angle,petal(radius,twist),band,(12,10,8)[band]
 elif layer == 1:
  for j in range(5):
   angle=pi/2+j*2*pi/5
   # Five nested chevrons form a 5-fold wooden iris aligned with the 5 locks.
   for band,radius in enumerate((147,124,91)):
    points=((radius-35,-.25),(radius,0),(radius-35,.25),(radius-61,.16),(radius-49,0),(radius-61,-.16),(radius-35,-.25))
    yield angle,points,band,(13,11,9)[band]
 else:
  for j in range(5):
   angle=pi/2+j*2*pi/5
   # Five broad curled vanes make the innermost mechanism a 5-fold wooden turbine.
   for band in range(2):
    points=tuple((38+105*i/22, .92*(i/22)**1.35-.38+band*.14) for i in range(23))
    yield angle,points,band,(23,10)[band]
   yield angle,((43,-.1),(73,-.20),(90,.13),(68,.29),(43,-.1)),2,9

PARTS=tuple(tuple(mechanism_parts(layer)) for layer in range(3))

def socket_glass():
 art=shell(32)
 highlight=Image.new('RGBA',art.size)
 ImageDraw.Draw(highlight).ellipse((5,5,art.width-6,art.height-6),fill=(54,31,29,177))
 return Image.alpha_composite(highlight,art)

@lru_cache(maxsize=64)
def socket_sprite(size,opacity):
 art=SOCKET_GLASS.resize((size,size),Image.Resampling.LANCZOS)
 art.putalpha(art.getchannel('A').point(lambda value:round(value*opacity/8)))
 return art

SOCKET_GLASS=socket_glass()

def ribbon(draw, points, wood, width, alpha):
 def rgba(rgb):
  return (*rgb,round(255*alpha))
 dark = tuple(round(x*.48) for x in wood)
 edge = tuple(round(x*.75) for x in wood)
 light = tuple(min(255,round(x*1.14+9)) for x in wood)
 draw.line([(x+1,y+4) for x,y in points],fill=rgba(dark),width=width+2,joint='curve')
 draw.line(points,fill=rgba(edge),width=width,joint='curve')
 draw.line([(x-.65,y-.8) for x,y in points],fill=rgba(wood),width=width-2,joint='curve')
 draw.line([(x-1.6,y-2) for x,y in points[1:-1]],fill=rgba(light),width=1,joint='curve')
 draw.line([(x+1.65,y+1) for x,y in points[3:-3]],fill=rgba(edge),width=.65,joint='curve')

def brass_pin(draw, x, y, radius):
 draw.ellipse((x-radius+1,y-radius+2,x+radius+1,y+radius+2),fill='#704122')
 draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill='#d59547',outline='#884b24')
 draw.ellipse((x-radius*.59,y-radius*.65,x+radius*.49,y+radius*.43),fill='#f7d990')
 draw.line(((x-radius*.42,y+1),(x+radius*.42,y-1)),fill='#9a6635')

all_letters='KRATMFZNCQVYBLS'
timeline=[19*stage+time for stage in range(3) for time in taps]
removal={l:t+.29 for l,t in zip(all_letters,timeline)}
tap_time=dict(zip(all_letters,timeline))
bubble_layout=[
 # Large anchors and smaller gap fillers form three staggered rows.
 (53,734,47,'EIH'),(153,713,71,'KR'),(277,717,67,'AFC'),(393,726,56,'MN'),
 (40,647,40,'PJ'),(86,615,57,'DGU'),(213,608,58,'EO'),(336,621,54,'JW'),(411,634,41,'PX'),
 (53,537,44,'HI'),(155,524,49,'UG'),(294,519,49,'DP'),(393,535,49,'HE')]
refills={'KR':(139,63,'TZQ'),'MN':(322,57,'VYL'),'AFC':(217,63,'BS')}
spare_radius=49
available={letter for _,_,_,chars in bubble_layout for letter in chars}
for letter in all_letters:
 assert letter in available, f'Letter {letter} is not yet available'
 for old,(_,_,new) in refills.items():
  if letter in old and tap_time[letter]==max(tap_time[c] for c in old):
   available.update(new)
floor=774
rim_top=484
pile_shells={r:shell(round(r*OUT_SCALE)) for r in {row[2] for row in bubble_layout}|{row[1] for row in refills.values()}|{spare_radius}}
def make_bubble(x,y,r,letters):
 return {'x':float(x),'y':float(y),'vx':0.,'vy':0.,'r':r,'letters':letters}
def record_contact(bubble,time,strength):
 if time is None:return
 last_time=bubble.get('impact_at',-100)
 last_strength=bubble.get('impact_strength',0)
 if time-last_time<.085:
  if strength>last_strength:bubble['impact_strength']=strength
  return
 bubble['impact_at']=time
 bubble['impact_strength']=strength

def spring_wave(age,amplitude,frequency,decay):
 if not 0<=age<.64:return 0
 return amplitude*exp(-age*decay)*sin(frequency*age)

def bubble_squash(bubble,time):
 tap=sum(spring_wave(time-tap_time[ch],.39,25,5.8)
         for ch in bubble['letters'] if ch in tap_time)
 impact=spring_wave(time-bubble.get('impact_at',-100),
                   bubble.get('impact_strength',0),23,5.2)
 return max(-.24,min(.39,tap+impact))

def droplet_step(bubbles,dt,limit_top=False,time=None):
 for b in bubbles:
  b['vy']=min(580,b['vy']+650*dt)
  b['vx']*=.988
  b['x']+=b['vx']*dt
  b['y']+=b['vy']*dt
 for _ in range(4):
  for i,a in enumerate(bubbles):
   for b in bubbles[i+1:]:
    dx=b['x']-a['x'];dy=b['y']-a['y']
    dist=max(.01,hypot(dx,dy))
    reach=(a['r']+b['r'])*.94
    if dist>=reach:continue
    nx,ny=dx/dist,dy/dist
    correction=(reach-dist)*.5
    a['x']-=nx*correction;a['y']-=ny*correction
    b['x']+=nx*correction;b['y']+=ny*correction
    speed=(b['vx']-a['vx'])*nx+(b['vy']-a['vy'])*ny
    if speed<-88 and abs(ny)>.31:
     strength=min(.43,abs(speed)*.00135)
     record_contact(a,time,strength)
     record_contact(b,time,strength*.82)
    if speed<0:
     impulse=-speed*.53
     a['vx']-=nx*impulse;a['vy']-=ny*impulse
     b['vx']+=nx*impulse;b['vy']+=ny*impulse
   r=a['r']
   if a['x']<r+4:a['x']=r+4;a['vx']=max(0,a['vx'])
   if a['x']>W-r-4:a['x']=W-r-4;a['vx']=min(0,a['vx'])
   if a['y']>floor-r:
    speed=a['vy']
    if speed>86:record_contact(a,time,min(.48,speed*.00146))
    a['y']=floor-r
    a['vy']=-max(0,speed)*(.15 if speed>86 else .10)
   if limit_top and a['y']<rim_top+r:a['y']=rim_top+r
def letter_position(b,j,squash=0):
 count=len(b['letters'])
 q=[(0,0)] if count==1 else [(-.34,.03),(.35,.05)] if count==2 else [(-.32,-.25),(.33,-.16),(.04,.35)]
 a,v=q[j]
 return b['x']+b['r']*a*(1+.58*squash),b['y']+b['r']*(v*(1-squash)+squash*.32)
def bubble_letter_size(bubble):
 ratio=.76 if len(bubble['letters'])<3 else .66
 return min(58,round(bubble['r']*ratio))

AA=2.4
VECTOR_HEIGHT=590
class VectorDraw:
 def __init__(self,image):
  self.draw=ImageDraw.Draw(image)
 def point(self,point):
  return tuple(round(v*AA) for v in point)
 def line(self,points,fill,width=1,joint=None):
  if len(points)==4 and isinstance(points[0],(int,float)):
   points=((points[0],points[1]),(points[2],points[3]))
  self.draw.line([self.point(p) for p in points],fill=fill,width=max(1,round(width*AA)),joint=joint)
 def polygon(self,points,fill,outline=None,width=1):
  self.draw.polygon([self.point(p) for p in points],fill=fill,outline=outline,width=max(1,round(width*AA)))
 def ellipse(self,box,fill=None,outline=None,width=1):
  self.draw.ellipse(self.point(box),fill=fill,outline=outline,width=max(1,round(width*AA)))
 def rounded_rectangle(self,box,radius=0,fill=None,outline=None,width=1):
  self.draw.rounded_rectangle(self.point(box),radius=round(radius*AA),fill=fill,outline=outline,width=max(1,round(width*AA)))
 def text(self,point,text,font,anchor,fill):
  face=ImageFont.truetype(font.path,round(font.size*AA))
  self.draw.text(self.point(point),text,font=face,anchor=anchor,fill=fill)

def rotation_ease(t):
 t=clamp(t)
 return t*t*t*(t*(6*t-15)+10)

def flight_position(source,target,p,bend):
 sx,sy=source
 tx,ty=target
 return sx+(tx-sx)*p+bend*sin(pi*p),sy+(ty-sy)*p

def silky_choreography(base_angle, role_sign, since, land):
 """Alternating fast-and-slow two-beat choreography for calm woodcraft rhythm."""
 a0 = since - land[0]
 p0_a = rotation_ease(a0 / .65)
 p0_b = rotation_ease((a0 - .50) / 1.80)
 a1 = since - land[1]
 p1_a = rotation_ease(a1 / 1.40)
 a2 = since - land[2]
 p2_a = rotation_ease(a2 / .60)
 p2_b = rotation_ease((a2 - .48) / 1.80)
 a3 = since - land[3]
 p3_a = rotation_ease(a3 / 1.75)
 p3_b = rotation_ease((a3 - 1.35) / .75)
 a4 = since - land[4]
 p4_a = rotation_ease(a4 / .60)
 p4_b = rotation_ease((a4 - .45) / 1.85)

 wave5 = cos(5 * (base_angle - pi / 2))
 rad_off = (15.0 * p0_a
            + 11.0 * wave5 * p2_a + 4.0 * p2_b
            - 14.0 * p3_a
            + 22.0 * p4_a)
 twist_off = (0.14 * p0_b
              + role_sign * 0.22 * p1_a
              - 0.14 * p2_b
              - role_sign * 0.15 * p3_b
              + 0.20 * p4_b)
 scale_mul = (1.0
              + 0.10 * p0_a
              + 0.08 * wave5 * p2_a + 0.03 * p2_b
              - 0.08 * p3_a
              + 0.12 * p4_a)
 return rad_off, twist_off, scale_mul

def draw_letter_transfer(image,letter,source,target,letter_size,age):
 if not 0<=age<.55:return
 sx,sy=source
 tx,ty=target
 overlay=Image.new('RGBA',image.size)
 draw=VectorDraw(overlay)
 travel=.29
 if age<travel:
  p=clamp((age-.022)/(travel-.022))
  progress=p*p*(2.4-1.4*p)
  bend=(1 if tx<=sx else -1)*min(49,abs(ty-sy)*.15)
  points=[flight_position(source,target,max(0,progress-.29+i*.029),bend) for i in range(11)]
  for i,(start,end) in enumerate(zip(points,points[1:]),1):
   strength=i/10
   draw.line((start,end),fill=(149,221,247,round(175*strength)),width=round(2+9*strength))
   draw.line((start,end),fill=(239,250,255,round(238*strength)),width=round(1+3*strength))
   if i in (3,6,9) and progress>.09:
    x,y=end
    star(draw,x+(-1)**i*8,y,1+2*strength,(233,249,255,round(210*strength)))
  x,y=points[-1]
  stretch=1+.12*sin(pi*clamp(age/.11))
  size=round((letter_size+(24-letter_size)*progress**1.7)*stretch)
  glyph(draw,x,y,letter,gold,size)
 else:
  p=clamp((age-travel)/.26)
  glow=1-p
  if p<.6:star(draw,tx,ty,12*glow,(233,249,255,round(245*glow)))
  if p<.36:glyph(draw,tx,ty,letter,gold,round(24-12*p))
 image.alpha_composite(overlay)

def render_frames():
 pile=[make_bubble(*entry) for entry in bubble_layout]
 for i in range(140):droplet_step(pile,1/120)
 pending=[]
 popped=[]
 sources={}
 hand_state={'pos':(325.0,725.0)}
 spare=0
 settle_until=0.0
 for f in range(FPS*D):
  t=f/FPS
  scene=min(2,int(t//19));u=t-scene*19
  hits=taps; land=[x+.29 for x in hits]
  removed=sum(u>=x for x in land)
  im=bg.copy()
  fx=Image.new('RGBA',(OUT_W,round(VECTOR_HEIGHT*AA)));d=VectorDraw(fx)
  halo=Image.new('RGBA',fx.size);g=VectorDraw(halo)
  cx,cy=225,285
  for radius in (156,162,178,182):
   d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),outline=(137,81,43,130),width=1)
  for j in range(40):
   angle=j*pi/20
   d.line((tr(cx,cy,angle,(174,0)),tr(cx,cy,angle,(181,0))),fill='#b48150')
  for j in range(10):
   x,y=tr(cx,cy,j*pi/5,(167,0))
   brass_pin(d,x,y,3)
  stages=('KRATM','FZNCQ','VYBLS')
  layer_palette=[(112,215,206),(181,159,249),(245,177,117)]
  anchor_pts=[(cx,cy,0.0)]*5
  for layer,parts in enumerate(PARTS):
   since=t-layer*19
   if since<-2.10:continue
   spent=since-(land[4]+.22)
   if spent>2.50:continue
   emerge=1.0 if layer==0 else ease((since+2.10)/2.05)
   shade=layer_palette[layer]
   spinup=.14*rotation_ease((since-4.4)/1.9)+.10*rotation_ease((since-11.42)/1.55)
   cadence=[(since-hit) for hit in land]
   ribbons=[]
   for k,(angle,profile,band,width) in enumerate(parts):
    sector=min(range(5),key=lambda j:abs(sin((angle-(pi/2+2*pi*j/5))/2)))
    stagger=(sector%5)*.16
    local_fall=max(0.0,spent-stagger)
    dissolve=ease(local_fall/1.80)
    shrink=0.92*(.22+.78*emerge)*(1-.50*dissolve)
    part_alpha=emerge*(1-ease(local_fall/1.65))
    if part_alpha<=.02:continue
    age=cadence[sector]
    open_amount=rotation_ease(age/.75)
    sweep=(1 if band%2==0 else -1)
    rad_off,twist_off,scale_mul=silky_choreography(angle,sweep,since,land)
    turn=angle+sweep*spinup+(.18+.03*layer)*open_amount+twist_off+dissolve*.35*sweep
    spread=(10*open_amount+54*dissolve+rad_off)*shrink
    px,py=tr(cx,cy-26*dissolve,angle+(1-emerge)*.22+dissolve*.25+twist_off,(spread,0))
    points=[tr(px,py,turn+bend,(radius*shrink*scale_mul,0)) for radius,bend in profile]
    ribbons.append((points,WOOD_PALETTES[layer][band],width,part_alpha))
    # Anchor the 5 lock letters 1:1 onto the outer wooden slats/chevrons/vanes
    if layer==scene and band==0:
     if layer==0 and k%2==0:
      anchor_pts[k//2]=points[len(points)//2]+(turn,)
     elif layer==1:
      anchor_pts[k//3]=points[1]+(turn,)
     elif layer==2:
      anchor_pts[k//3]=points[len(points)//2]+(turn,)
   for points,wood,width,part_alpha in ribbons:
    ribbon(d,points,wood,width,part_alpha)
   if layer==0:
    for k,(points,wood,width,part_alpha) in enumerate(ribbons):
     if k%2==0:ribbon(d,points[11:19],wood,width,part_alpha)
   if .90<spent<1.65:
    bounce=spent-.90
    rr=15+bounce*210
    d.ellipse((cx-rr,476-rr*.18,cx+rr,476+rr*.18),outline=(*shade,int(240*(1-bounce/.75))),width=3)
    for j in range(15):
     x=cx+(j-7)*bounce*57
     y=476-68*sin(pi*bounce/.75)*(j%5+1)/5
     star(d,x,y,3+2*(j%3),(*gold,int(233*(1-bounce/.75))))
  spin=.34*rotation_ease((u-4.45)/1.64)+.32*rotation_ease((u-11.5)/1.24)
  hub=[tr(cx,cy,pi*j/4,(31,0)) for j in range(8)]
  d.polygon(hub,fill=(119,64,37,255)); path(d,hub,(*gold,210),2)
  core=ease((t-(38+land[4]))/.84)
  if core:
   for j in range(8):
    a=j*pi/4+core*pi/4
    x,y=tr(cx,cy,a,(22+28*core,0))
    brass_pin(d,x,y,6)
   star(d,cx,cy,5+13*core,(*gold,250))
  for r in (21,15,8):
   d.ellipse((cx-r,cy-r,cx+r,cy+r),outline=(*gold,215-r*3),width=2)
  for j in range(8):
   x,y=tr(cx,cy,j*pi/4,(24,0))
   d.ellipse((x-1,y-1,x+1,y+1),fill=(*gold,230))
  letters=stages[scene]
  # Slot headings point from the exposed guide into the joint.
  locks=list(anchor_pts)
  for j in range(5):
   x,y,angle=locks[j]
   age=u-land[j]
   if age>.34:continue
   focus=hits[j]-.23<=u<land[j]
   alpha=1-ease(max(0,age)/.34)
   pulse=3*sin(pi*clamp((u-hits[j]+.23)/.52)) if focus else 0
   size=round(AA*(44+pulse-14*ease(max(0,age)/.34)))
   sprite=socket_sprite(size,round(8*alpha))
   fx.alpha_composite(sprite,(round(x*AA-size/2),round(y*AA-size/2)))
   if age<0:glyph(d,x,y,letters[j],gold,24)
  for j,at in enumerate(land):
   age=u-at
   if not 0<=age<1.15:continue
   x,y,angle=locks[j]
   big=j==4
   tone=(255,214,130)
   strength=max(0,1-age/.38)
   if strength:
    g.ellipse((x-17,y-17,x+17,y+17),fill=(*tone,round(210*strength)))
    star(d,x,y,5+15*strength,(*tone,round(250*strength)))
   # Option B: Warm golden pollen & firefly motes drifting outward from the lock
   for p_idx in range(10):
    pa=angle+(p_idx-4.5)*.45+age*.4
    pr=10+(1-(1-min(1.0,age/1.15))**2)*(52 if big else 38)+(p_idx%3)*8
    px_m=x+cos(pa)*pr
    py_m=y+sin(pa)*pr-14*age
    p_fade=max(0.0,1.0-age/1.15)
    if p_fade>0:
     mr=1.6+(p_idx%3)*.8
     g.ellipse((px_m-mr*2.2,py_m-mr*2.2,px_m+mr*2.2,py_m+mr*2.2),fill=(255,214,120,round(105*p_fade)))
     d.ellipse((px_m-mr,py_m-mr,px_m+mr,py_m+mr),fill=(255,240,185,round(220*p_fade)))
   if j==1 and age<1.40:
    # Tap 1: 20 warm golden firefly/pollen spores blooming from the brass center
    rp=age/1.40
    bloom_r=24+(1-(1-rp)**2)*125
    b_fade=(1-rp)**1.4
    for k in range(20):
     ba=k*pi/10+age*.22
     bx_m,by_m=tr(cx,cy,ba,(bloom_r+(k%3)*9,0))
     by_m-=10*rp
     mr=1.8+(k%2)*1.0
     g.ellipse((bx_m-mr*2.4,by_m-mr*2.4,bx_m+mr*2.4,by_m+mr*2.4),fill=(255,205,105,round(95*b_fade)))
     d.ellipse((bx_m-mr,by_m-mr,bx_m+mr,by_m+mr),fill=(255,244,195,round(225*b_fade)))
   # Each broken latch throws splinters outward and sparks along its own sector.
   for k in range(30 if big else 19):
    direction=angle+(k%9-4)*.34+(pi if k%5==0 else 0)
    speed=55+(k*29)%190
    px=x+cos(direction)*age*speed
    py=y+sin(direction)*age*speed+145*age**2
    fade=clamp(1-age/(.47+(k%7)*.10))
    if fade<=0:continue
    tip=(px-cos(direction)*10*fade,py-sin(direction)*10*fade)
    d.line((tip,(px,py)),fill=(*tone,round(246*fade)),width=1.2)
    if k%3==0:
     fragment=[tr(px,py,k+age*9,(a*fade,b*fade)) for a,b in ((-5,-2),(5,-1),(2,3))]
     d.polygon(fragment,fill=(170+k%4*18,86+k%5*13,43,round(248*fade)))
   if big:
    for k in range(10):
     turn=k*2*pi/10
     tip=tr(cx,cy+110*age**2,turn,(30+125*age,0))
     star(d,*tip,2+4*(1-age/1.15),(*tone,round(235*(1-age/1.15))))
  vector=Image.alpha_composite(halo.filter(ImageFilter.GaussianBlur(round(8*AA))),fx)
  im.alpha_composite(vector,(0,0))
  for b in pile[:]:
   removed_at=[removal.get(ch,1e6) for ch in b['letters']]
   if t<max(removed_at):continue
   pile.remove(b)
   settle_until=max(settle_until,t+1.68)
   popped.append((t,b['x'],b['y'],b['r']))
   if b['letters'] in refills:
    drop_x,rad,new=refills[b['letters']]
   else:
    drop_x=(b['x']+78+spare*39)%318+65
    rad,new=spare_radius,('JH','IO','PD','EG','WX','UP')[spare%6]
    spare+=1
   pending.append((t+.24,drop_x,rad,new))
  for event in pending[:]:
   when,x,r,chars=event
   if t>=when:
    b=make_bubble(x,rim_top-r-10,r,chars);b['vy']=78
    pile.append(b);pending.remove(event)
  if t<settle_until:
   for i in range(4):droplet_step(pile,1/(FPS*4),time=t+i/(FPS*4))
  else:
   for b in pile:b['vx']=b['vy']=0.0
  front=Image.new('RGBA',im.size)
  d=VectorDraw(front)
  bubble_colors=[(255,170,0),(0,150,246),(153,63,255),(255,46,132),(77,205,19),(255,62,48),(29,217,241)]
  for b in sorted(pile,key=lambda b:b['y']):
   bx,by,r,chars=b['x'],b['y'],b['r'],b['letters']
   press=bubble_squash(b,t)
   for j,l in enumerate(chars):
    at=tap_time.get(l,1e6)
    if -.25<=t-at<=0:sources[l]=(*letter_position(b,j,press),bubble_letter_size(b))
   sh=pile_shells[r]
   if abs(press)>.003:
    sh=sh.resize((round(sh.width*(1+.58*press)),round(sh.height*(1-press))),Image.Resampling.BICUBIC)
   front.alpha_composite(sh,(round(bx*OUT_SCALE-sh.width/2),round((by+r*press*.32)*OUT_SCALE-sh.height/2)))
   for j,l in enumerate(chars):
    if t>=tap_time.get(l,1e6):continue
    x,y=letter_position(b,j,press)
    glyph(d,x,y,l,bubble_colors[(ord(l)-65)%len(bubble_colors)],bubble_letter_size(b))
  for event in popped[:]:
   at,x,y,r=event
   age=t-at
   if age>.40:
    popped.remove(event);continue
   for j,(dx,dy) in enumerate(((-.72,-.32),(.44,-.64),(.58,.25),(-.36,.48))):
    distance=r*.64+age*(95+j*12)
    px=x+dx*distance
    py=y+dy*distance+85*age**2
    star(d,px,py,2,(*ice,round(196*(1-age/.4))))
  mask=Image.new('L',im.size,0)
  ImageDraw.Draw(mask).rectangle((0,round(rim_top*OUT_SCALE),OUT_W,OUT_H),fill=255)
  visible=Image.new('RGBA',im.size)
  visible.paste(front,(0,0),mask)
  im=Image.alpha_composite(im,visible);d=VectorDraw(im)
  for j,at in enumerate(hits):
   age=u-at
   origin=sources.get(letters[j])
   if origin is None or not 0<=age<.55:continue
   sx,sy,letter_size=origin
   draw_letter_transfer(im,letters[j],(sx,sy),locks[j][:2],letter_size,age)
  # Rewards: 20 / 32 amber diamonds & golden beads -> bubble bounce & squash -> arc to HUD.
  reward_overlay = Image.new('RGBA', im.size)
  rd = VectorDraw(reward_overlay)
  reward_count = 20 if scene < 2 else 32
  collected = scene * 20
  sparkle = 0.0
  for j in range(reward_count):
   drop_at = 15.55 + j * (0.042 if scene < 2 else 0.028)
   age = u - drop_at
   if age >= 2.45:
    collected += 1
    sparkle = max(sparkle, max(0.0, 1.0 - (age - 2.45) / 0.28))
   if age < 0: continue
   spread = 17.5 if scene < 2 else 11.2
   fan_x = (j - (reward_count - 1) / 2.0) * spread + ((j % 5) - 2) * 11
   land_x = max(36.0, min(W - 36.0, 225 + fan_x))
   land_y = 556 + (j % 4) * 24
   ripple_age = age - 1.15
   if 0 <= ripple_age < 0.95:
    rp = ripple_age / 0.95
    p_fade = round(215 * (1 - rp) ** 1.4)
    for k in range(5):
     pa = k * 2 * pi / 5 + j * 0.7
     pr = 6 + (1 - (1 - rp) ** 2) * 28
     px_s = land_x + cos(pa) * pr
     py_s = land_y + sin(pa) * pr * 0.6 - 10 * rp
     mr = 2.6 * (1 - 0.4 * rp)
     rd.ellipse((px_s - mr, py_s - mr, px_s + mr, py_s + mr), fill=(255, 232, 162, p_fade))
   if age >= 2.45: continue
   vy0 = -210 - (j % 4) * 30
   half_g = (land_y - 290 - vy0 * 1.15) / (1.15 ** 2)
   sx0 = land_x + (land_x - 225) * 0.06
   bend = -52 if sx0 >= 225 else 52
   arc_dir = 1.0 if land_x >= 225 else -1.0
   def reward_pos(a_val):
    if a_val <= 0:
     return 225.0, 290.0
    if a_val < 1.15:
     q = a_val / 1.15
     return (225 + (land_x - 225) * q + arc_dir * 32 * sin(pi * q),
             290 + vy0 * a_val + half_g * (a_val ** 2))
    if a_val < 1.53:
     qb = (a_val - 1.15) / 0.38
     return (land_x + (land_x - 225) * 0.06 * qb,
             land_y - 24 * sin(pi * qb))
    qf = rotation_ease((a_val - 1.53) / 0.92)
    return (sx0 + (213 - sx0) * qf + bend * sin(pi * qf),
            land_y + (66 - land_y) * qf)
   xx, yy = reward_pos(age)
   if 1.15 <= age < 1.15 + 1.0 / FPS + 0.005 and pile:
    nearest = min(pile, key=lambda b: hypot(b['x'] - land_x, b['y'] - land_y))
    record_contact(nearest, t, 0.36)
   for k in range(8, 0, -1):
    ta = age - k * 0.020
    if ta > 0:
     bx, by = reward_pos(ta)
     s = 1.0 - k / 9.0
     r_dot = 3.0 + 4.8 * s
     alpha_dot = round(185 * s)
     rd.ellipse((bx - r_dot, by - r_dot, bx + r_dot, by + r_dot),
                fill=(255, 224, 145, alpha_dot),
                outline=(255, 246, 208, min(255, alpha_dot + 30)), width=1)
   r = 10.0 - 2.2 * (rotation_ease((age - 1.53) / 0.92) if age >= 1.53 else 0)
   if j % 2 == 0:
    poly = [(xx, yy - r), (xx + r * 0.74, yy), (xx, yy + r), (xx - r * 0.74, yy)]
    rd.polygon(poly, fill='#f0c465', outline='#5e3619', width=2)
    rd.line(((xx, yy - r * 0.7), (xx, yy + r * 0.7)), fill='#fff6d4', width=1)
   else:
    rd.ellipse((xx - r * 0.85, yy - r * 0.85, xx + r * 0.85, yy + r * 0.85), fill='#ffeab0', outline='#784620', width=2)
    rd.ellipse((xx - r * 0.45, yy - r * 0.50, xx - r * 0.05, yy - r * 0.10), fill='#ffffff')
  im = Image.alpha_composite(im, reward_overlay)
  d = VectorDraw(im)
  banner=title_banner('BUBBLE WORD DROP',27,OUT_SCALE,(68,36,14))
  im.alpha_composite(banner,(round(225*OUT_SCALE-banner.width/2),round(32*OUT_SCALE-banner.height/2)))
  x,y=213,66
  r=8+2.0*sparkle
  d.polygon([(x,y-r),(x+r*.76,y),(x,y+r),(x-r*.76,y)],fill='#e89a2c',outline='#58351e',width=1.6)
  d.line(((x,y-r*.68),(x,y+r*.68)),fill='#fff5c8',width=1.1)
  label(d,238,66,str(collected),18 if sparkle>.35 else 16,'#58351e')
  draw_hand_pointer(im,d,t,pile,sources,hand_state,OUT_SCALE)
  yield im.convert('RGB')
project_dir=Path(__file__).resolve().parents[1]
cache_dir=project_dir/'.render-cache'
cache_dir.mkdir(exist_ok=True)
dest=cache_dir/'video.mp4'
ff=imageio_ffmpeg.get_ffmpeg_exe()
command=[ff,'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{OUT_W}x{OUT_H}','-r',str(FPS),'-i','-','-i',str(project_dir/'assets/soundtrack.m4a'),'-map','0:v:0','-map','1:a:0','-c:v','libx264','-preset','veryfast','-threads','4','-crf','14','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(dest)]
with subprocess.Popen(command,stdin=subprocess.PIPE) as encoder:
 assert encoder.stdin is not None
 for index,frame in enumerate(render_frames(),1):
  encoder.stdin.write(frame.tobytes())
  if index%(FPS*10)==0:print(f'Rendered {index//FPS} / {D} seconds',flush=True)
 encoder.stdin.close()
 if encoder.wait():raise RuntimeError('MP4 encoding failed')
subprocess.run([ff,'-v','error','-xerror','-i',str(dest),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
dest.replace(project_dir/'video.mp4')
print(project_dir/'video.mp4')
