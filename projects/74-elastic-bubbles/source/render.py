from PIL import Image,ImageDraw,ImageFont,ImageFilter
from functools import lru_cache
from math import sin,cos,pi,exp,atan2,hypot,sqrt
from random import Random
from pathlib import Path
from array import array
import sys,subprocess,wave
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'engine'))
import imageio_ffmpeg
W,H,D,FPS=450,800,24,30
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
 # Tap ripple ring at fingertip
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
def title_banner(text,letter_h,scale,shadow_rgb=(8,22,42)):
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
bg=Image.new('RGB',(W,H))
bg.putdata([(int(7+21*exp(-((x-318)/185)**2-((y-245)/430)**2)),int(11+35*exp(-((x-192)/259)**2-((y-224)/355)**2)),int(31+69*exp(-((x-214)/318)**2-((y-323)/422)**2))) for y in range(H) for x in range(W)])
bg=bg.convert('RGBA')
def shell(r):
 with Image.open(SPRITES/'bubble.png') as image:
  art=image.convert('RGBA').resize((r*2,r*2),Image.Resampling.LANCZOS)
 canvas=Image.new('RGBA',(r*2+8,r*2+8))
 canvas.alpha_composite(art,(4,4))
 return canvas

W,H,D,FPS=450,800,60,60
taps=[1.5,4.0,8.05,11.10,15.0]
palette=[(114,210,206),(164,173,247),(233,169,111)]
shells={r:shell(r) for r in (61,70)}
def ease(t):
 t=clamp(t)
 return t*t*(3-2*t)
def tr(x,y,a,p):
 u,v=p
 return x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a)
def path(d,pts,c,w):
 d.line(pts+pts[:1],fill=c,width=w,joint='curve')
def bevel(d,cx,cy,a,pts,c):
 xy=[tr(cx,cy,a,p) for p in pts]
 wall=[(x+2,y+5) for x,y in xy]
 d.polygon(wall,fill=(7,14,25,251),outline=(155,122,77,213))
 for j,p in enumerate(xy):
  n=(j+1)%len(xy)
  d.polygon([p,xy[n],wall[n],wall[j]],fill=(49+j%3*7,70+j%3*9,83+j%3*7,255))
 d.polygon(xy,fill=(24,48,61,255))
 mx=sum(x for x,y in xy)/len(xy);my=sum(y for x,y in xy)/len(xy)
 inner=[(mx+(x-mx)*.86,my+(y-my)*.80) for x,y in xy]
 for j,q in enumerate(xy):
  n=(j+1)%len(xy)
  sheen=.77+.20*cos(a+j*2.399)
  d.polygon([q,xy[n],inner[n],inner[j]],fill=tuple(int(v*sheen) for v in c)+(255,))
 for j in range(len(inner)):
  n=(j+1)%len(inner)
  sheen=.31+.22*(1+cos(a+j*2.399))/2
  d.polygon([(mx,my),inner[j],inner[n]],fill=tuple(int(v*sheen)+11 for v in c)+(255,))
 path(d,xy,(202,218,203,213),1)
 path(d,inner,(*c,145),1)
 if len(pts)>0:
  for u in (-6,6):
   x,y=tr(cx,cy,a,(u,0))
   d.ellipse((x-2,y-2,x+2,y+2),fill=(228,193,127,235),outline=(60,49,41,255))
 return xy
rng=Random(37)
dust=[(rng.randrange(W),rng.randrange(110,755),rng.choice((1,1,2)),rng.random()*6) for _ in range(90)]
all_letters='KRATMFZNCQVYBLS'
timeline=[19*stage+time for stage in range(3) for time in taps]
removal={l:t+.29 for l,t in zip(all_letters,timeline)}
tap_time=dict(zip(all_letters,timeline))
bubble_layout=[
 # Large anchors and smaller gap fillers form three staggered rows.
 (53,734,41,'EIH'),(153,713,64,'KR'),(277,717,60,'AFC'),(393,726,50,'MN'),
 (40,647,34,'PJ'),(86,615,51,'DGU'),(213,608,52,'EO'),(336,621,48,'JW'),(411,634,35,'PX'),
 (53,537,38,'HI'),(155,524,43,'UG'),(294,519,43,'DP'),(393,535,43,'HE')]
refills={'KR':(139,56,'TZQ'),'MN':(322,50,'VYL'),'AFC':(217,56,'BS')}
spare_radius=43
available={letter for _,_,_,chars in bubble_layout for letter in chars}
for letter in all_letters:
 assert letter in available, f'Letter {letter} is not yet available'
 for old,(_,_,new) in refills.items():
  if letter in old and tap_time[letter]==max(tap_time[c] for c in old):
   available.update(new)
floor=774
rim_top=484
pile_shells={r:shell(r) for r in {row[2] for row in bubble_layout}|{row[1] for row in refills.values()}|{spare_radius}}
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
 reward=spring_wave(time-bubble.get('reward_hit',-100),.61,24,5.2)
 return max(-.29,min(.46,tap+impact+reward))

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
 ratio=.69 if len(bubble['letters'])<3 else .59
 return min(44,round(bubble['r']*ratio))

AA=3
VECTOR_HEIGHT=590
class VectorDraw:
 def __init__(self,image):
  self.draw=ImageDraw.Draw(image)
 def point(self,point):
  return tuple(round(v*AA) for v in point)
 def line(self,points,fill,width=1,joint=None):
  self.draw.line([self.point(p) for p in points],fill=fill,width=max(1,round(width*AA)),joint=joint)
 def polygon(self,points,fill,outline=None):
  self.draw.polygon([self.point(p) for p in points],fill=fill,outline=outline,width=AA)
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

def draw_letter_transfer(image,letter,source,target,letter_size,age):
 if not 0<=age<.55:return
 sx,sy=source
 tx,ty=target
 overlay=Image.new('RGBA',image.size)
 draw=ImageDraw.Draw(overlay)
 travel=.29
 if age<travel:
  p=clamp((age-.022)/(travel-.022))
  progress=rotation_ease(p)
  bend=(1 if tx<=sx else -1)*min(49,abs(ty-sy)*.15)
  points=[flight_position(source,target,max(0,progress-.29+i*.029),bend) for i in range(11)]
  for i,(start,end) in enumerate(zip(points,points[1:]),1):
   strength=(i/10)*(1-rotation_ease((p-.72)/.28))
   draw.line((start,end),fill=(149,221,247,round(175*strength)),width=round(2+9*strength))
   draw.line((start,end),fill=(239,250,255,round(238*strength)),width=round(1+3*strength))
   if i in (3,6,9) and progress>.09:
    x,y=end
    star(draw,x+(-1)**i*8,y,1+2*strength,(233,249,255,round(210*strength)))
  x,y=points[-1]
  stretch=1+.12*sin(pi*clamp(age/.11))
  size=round((letter_size+(TARGET_SIZE-letter_size)*progress**1.7)*stretch)
  glyph(draw,x,y,letter,gold,size)
 else:
  p=clamp((age-travel)/.26)
  opacity=rotation_ease(p/.30)*(1-rotation_ease((p-.32)/.68))
  if opacity:
   radius=3+3*ease(p)
   draw.ellipse((tx-radius,ty-radius,tx+radius,ty+radius),
                fill=(233,249,255,round(85*opacity)))
 image.alpha_composite(overlay)

TARGET_VERTICES=(
 ((1,2),(0,1),(0,2),(1,1),(0,0)),
 ((0,0),(0,1),(0,2),(0,3),(1,0)),
 ((0,0),(0,3),(0,1),(0,4),(0,2)),
)
TARGET_SIZE=22
REWARD_HUD=(213,66)
PATTERNS=(
 ((3,140,0,1),(3,140,pi,1),(6,101,0,1)),
 ((4,128,pi/4,1),(4,128,0,1),(8,87,pi/8,1)),
 ((5,122,pi/2,2),(5,122,-pi/2,2),(10,83,0,1)),
 ((12,151,pi/12,1),(6,127,0,1),(12,85,0,1)),
)
RING_COLORS=((112,215,206),(181,159,249),(245,177,117),(255,223,150))
RING_SAMPLES=120

def blend(a,b,progress):
 return a+(b-a)*progress

def color_blend(a,b,progress):
 return tuple(round(blend(x,y,progress)) for x,y in zip(a,b))

def outline_samples(spec):
 corners,radius,phase,step=spec
 vertices=[tr(0,0,phase+2*pi*j*step/corners,(radius,0)) for j in range(corners)]
 points=[]
 for j,(x,y) in enumerate(vertices):
  xx,yy=vertices[(j+1)%corners]
  for k in range(RING_SAMPLES//corners):
   progress=k*corners/RING_SAMPLES
   points.append((blend(x,xx,progress),blend(y,yy,progress)))
 return tuple(points)

OUTLINES=tuple(tuple(outline_samples(spec) for spec in pattern) for pattern in PATTERNS)

MORPH_START=taps[-1]+.45
MORPH_DURATION=2.7
REWARD_COUNTS=(11,15,23)
REWARD_LAND=.76
REWARD_BOUNCE_TIME=.47
REWARD_BOUNCE_HEIGHT=110
REWARD_FLIGHT_TIME=1.04
REWARD_DROPS=tuple(
 (stage*19+MORPH_START+MORPH_DURATION+.10+(i//3)*.19+(i%3)*.045,i,count)
 for stage,count in enumerate(REWARD_COUNTS) for i in range(count)
)

# Each pair uses overlapping eased phases and holds its final displacement.
MATCH_BEATS=(
 ((0, 0.58, 0.08, 0.035), (0.44, 1.58, 0.014, 0.225)),
 ((0, 1.55, 0, -0.255), (1.13, 1.18, 0.053, 0)),
 ((0, 0.63, 0.033, 0), (0.49, 1.73, 0.014, 0.234)),
 ((0, 1.63, -0.092, 0), (1.23, 0.86, 0, -0.202)),
 ((0, 0.66, 0.143, 0.036), (0.52, 1.77, 0, 0.303)),
)
MATCH_COLORS=((129,255,232),(158,222,255),(255,188,156),(206,183,255),(255,230,151))

def match_pose(time,arrivals,delay):
 spread=turn=0
 for hit,beats in zip(arrivals,MATCH_BEATS):
  for start,duration,scale,angle in beats:
   p=rotation_ease((time-hit-delay-start)/duration)
   spread+=scale*p
   turn+=angle*p
 return spread,turn

def light_curve(time,attack,release,duration):
 return rotation_ease(time/attack)*(1-rotation_ease((time-release)/(duration-release)))

def point_on_curve(points,distances,distance):
 from bisect import bisect_right
 index=min(bisect_right(distances,distance)-1,len(points)-2)
 delta=max(.001,distances[index+1]-distances[index])
 progress=(distance-distances[index])/delta
 a,b=points[index:index+2]
 return blend(a[0],b[0],progress),blend(a[1],b[1],progress)

def draw_match_light(light,halo,points,age,tone):
 if len(points)<3:return
 distances=[0.]
 for a,b in zip(points,points[1:]):
  distances.append(distances[-1]+hypot(b[0]-a[0],b[1]-a[1]))
 distance=distances[-1]
 if distance<1:return
 head=distance*.78*rotation_ease(age/1.24)
 brightness=light_curve(age,.10,.72,1.48)
 length=min(head,54)
 if length<=0 or brightness<=0:return
 previous=point_on_curve(points,distances,head-length)
 for i in range(1,13):
  q=i/12
  end=point_on_curve(points,distances,head-length+length*q)
  alpha=round(237*brightness*q**1.5)
  halo.line((previous,end),fill=(*tone,round(alpha*.81)),width=10)
  light.line((previous,end),fill=(*color_blend(tone,(252,252,255),q*.64),alpha),width=2.9)
  previous=end
 x,y=previous
 r=2.5+1.7*brightness
 light.ellipse((x-r,y-r,x+r,y+r),fill=(245,252,255,round(217*brightness)))

def reward_arc(x,y,lane,progress):
 tx,ty=REWARD_HUD
 reach=54+abs(lane)*32
 side=-1 if lane<0 else 1
 back=1-progress
 # Vertical departure, a wide turn, then a tangent into the HUD.
 a=(x+side*reach,y-160)
 b=(tx+side*(96+abs(lane)*49),ty+54)
 return (back**3*x+3*back**2*progress*a[0]+3*back*progress**2*b[0]+progress**3*tx,
         back**3*y+3*back**2*progress*a[1]+3*back*progress**2*b[1]+progress**3*ty)

def reward_fall(launch,t,index,count):
 age=t-launch
 lane=((index*4)%count-(count-1)/2)/((count-1)/2)
 progress=clamp(age/REWARD_LAND)
 x=225+lane*(28+155*ease(progress))+sin(pi*progress)*(9 if index%2 else -9)
 floor_y=729-9*(index%3)
 y=blend(318,floor_y,progress*progress)
 radius=(8+index%4)*(.66+.34*ease(age/.15))
 return x,y,radius,lane

def record_reward_hits(pile,t,contacts):
 for launch,index,count in REWARD_DROPS:
  if launch in contacts or not launch<=t<=launch+REWARD_LAND+1/FPS:continue
  x,y,radius,lane=reward_fall(launch,t,index,count)
  surfaces=[]
  for bubble in pile:
   squash=bubble_squash(bubble,t)
   r=bubble['r']
   dx=(x-bubble['x'])/(r*(1+.58*squash))
   if abs(dx)>.92:continue
   top=bubble['y']+r*.32*squash-r*(1-squash)*sqrt(1-dx*dx)
   surfaces.append((top,bubble))
  if surfaces:
   top,bubble=min(surfaces,key=lambda pair:pair[0])
   if y+radius>=top:
    contacts[launch]=(t,x,top-radius,radius,lane)
    # Combined impacts on one bubble should reinforce the squash without restarting it each frame.
    if t-bubble.get('reward_hit',-100)>.11:
     bubble['reward_hit']=t-1/(2*FPS)
    continue
  if t>=launch+REWARD_LAND:
   contacts[launch]=(t,x,y,radius,lane)

def draw_reward_shower(image,t,contacts):
 collected=0
 sparkle=0
 active=[]
 for launch,index,count in REWARD_DROPS:
  if t<launch:continue
  contact=contacts.get(launch)
  if contact is not None:
   arrival=contact[0]+REWARD_BOUNCE_TIME+REWARD_FLIGHT_TIME
   if t>=arrival:
    collected+=1
    sparkle=max(sparkle,1-(t-arrival)/.24)
    continue
  active.append((launch,index,count,contact))
 if not active:return collected,sparkle
 light=Image.new('RGBA',image.size)
 crystals=Image.new('RGBA',image.size)
 glow=ImageDraw.Draw(light)
 draw=ImageDraw.Draw(crystals)
 for launch,index,count,contact in active:
  x,y,radius,lane=reward_fall(launch,t,index,count)
  width_scale=1
  height_scale=1
  if contact is None:
   age=t-launch
   for k in range(1,4):
    if age<k*.032:continue
    tx,ty,_,_=reward_fall(launch,t-k*.032,index,count)
    star(draw,tx+(-1)**(k+index)*(k+2),ty,2.5-k*.45,(*gold,185-k*42))
  if contact is not None:
   hit,x0,y0,radius,lane=contact
   elapsed=t-hit
   x=x0
   y=y0
   if elapsed<.41:
    fade=1-ease(elapsed/.41)
    r=8+28*ease(elapsed/.41)
    glow.ellipse((x0-r,y0+radius-r*.26,x0+r,y0+radius+r*.26),fill=(255,183,71,round(145*fade)))
    for k in range(5):
     dx=(k-2)*elapsed*51
     dy=-sin(pi*elapsed/.41)*(9+(k%3)*7)
     star(draw,x0+dx,y0+radius+dy,2+fade,(*gold,round(220*fade)))
   apex=.57
   height=REWARD_BOUNCE_HEIGHT+7*(index%3)
   if elapsed<REWARD_BOUNCE_TIME:
    p=clamp(elapsed/REWARD_BOUNCE_TIME)
    flight=clamp((p-.09)/(apex-.09))
    y-=height*ease(flight)
    x+=lane*15*ease(flight)
    squeeze=1-ease(elapsed/.095)
    stretch=sin(pi*flight)
    width_scale=1+.37*squeeze-.18*stretch
    height_scale=1-.34*squeeze+.27*stretch
    y+=radius*(1-height_scale)*squeeze
   else:
    age=elapsed-REWARD_BOUNCE_TIME
    q=rotation_ease(age/REWARD_FLIGHT_TIME)
    sx,sy=x0+lane*15,y0-height
    x,y=reward_arc(sx,sy,lane,q)
    radius*=1-.63*ease((q-.60)/.40)
    motion=sin(pi*clamp(age/REWARD_FLIGHT_TIME))**.6
    tail=[reward_arc(sx,sy,lane,max(0,q-k*.018)) for k in range(9)]
    for i,(a,b) in enumerate(zip(tail,tail[1:])):
     opacity=round(176*motion*(1-i/8))
     glow.line((a,b),fill=(255,173,69,opacity),width=max(2,10-i))
     draw.line((a,b),fill=(255,232,164,opacity),width=max(1,3-i//3))
  aura=radius*1.7
  glow.ellipse((x-aura,y-aura,x+aura,y+aura),fill=(255,192,83,82))
  width=radius*(.58+.22*abs(cos((t-launch)*11+index)))*width_scale
  height=radius*height_scale
  points=[(x,y-height),(x+width,y),(x,y+height),(x-width,y)]
  draw.polygon(points,fill='#d69b42',outline='#fff0b3',width=1)
  draw.polygon((points[0],points[1],points[2],(x-1,y)),fill='#ffcf68')
  draw.line((points[3],points[1]),fill='#fff3cb',width=1)
 image.alpha_composite(light.filter(ImageFilter.GaussianBlur(6)))
 image.alpha_composite(crystals)
 return collected,sparkle

def circular_arc(cx,cy,radius,start,angle):
 return [tr(cx,cy,start+angle*i/18,(radius,0)) for i in range(19)]

def draw_spell_ring(draw,glow,cx,cy,t,twist,charge,color):
 brass=color_blend((255,161,66),color,.21)
 highlight=color_blend((255,224,151),color,.22)
 for radius,opacity in ((151,75),(158,40),(173,115),(184,89),(191,36)):
  draw.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),outline=(*brass,opacity),width=.75)
 orbit=.135*t+twist*.72
 for segment in range(12):
  angle=segment*pi/6+orbit
  sweep=cos(angle*3-t*2.4)**4
  opacity=round(126+45*sweep+56*charge)
  arc=circular_arc(cx,cy,177,angle+.037,.451)
  draw.line(arc,fill=(*highlight,opacity),width=1.25,joint='curve')
  if charge>.015 or sweep>.33:
   glow.line(arc,fill=(*brass,round(112*charge+42*sweep)),width=8,joint='curve')
  a=angle+.252
  marks=[
   tr(cx,cy,a-.036,(166,0)),tr(cx,cy,a,(171,0)),
   tr(cx,cy,a+.036,(166,0)),tr(cx,cy,a,(162,0)),
  ]
  path(draw,marks,(*brass,round(110+100*charge)),.9)
  x,y=tr(cx,cy,a,(187,0))
  draw.ellipse((x-1,y-1,x+1,y+1),fill=(*highlight,opacity))
 for mark in range(72):
  angle=mark*pi/36-orbit*.63
  inner=186 if mark%6==0 else 189
  draw.line((tr(cx,cy,angle,(inner,0)),tr(cx,cy,angle,(192,0))),fill=(*brass,100),width=.7)
 for segment in range(6):
  angle=segment*pi/3-orbit*.47
  arc=circular_arc(cx,cy,155,angle,.34)
  draw.line(arc,fill=(*brass,round(139+66*charge)),width=1,joint='curve')

def render_frames(reward_contacts):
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
  hits=taps
  land=[hit+.29 for hit in hits]
  morph_start=MORPH_START
  morph=rotation_ease((u-morph_start)/MORPH_DURATION)
  c=color_blend(palette[scene],palette[min(scene+1,2)],morph)
  im=bg.copy()
  fx=Image.new('RGBA',(W*AA,VECTOR_HEIGHT*AA));d=VectorDraw(fx)
  halo=Image.new('RGBA',fx.size);g=VectorDraw(halo)
  for x,y,r,b in dust:
   d.ellipse((x-r,y-r,x+r,y+r),fill=(*c,int(28+18*sin(t*2+b))))
  cx,cy=225,285
  spread,twist=match_pose(u,land,0)
  charge=max(light_curve(u-hit,.16,.62,1.52) for hit in land)
  charge=max(charge,.72*sin(pi*morph))
  draw_spell_ring(d,g,cx,cy,t,twist*(1-morph),charge,c)
  stages=('KRATM','FZNCQ','VYBLS')
  ring_paths=[]
  for j,(start,end) in enumerate(zip(OUTLINES[scene],OUTLINES[scene+1])):
   progress=rotation_ease((u-morph_start-j*.17)/(MORPH_DURATION-j*.17))
   turn=twist*(1-progress)+.24*sin(pi*progress)
   scale=1.07+spread*(1-progress)*1.15
   col=color_blend(RING_COLORS[scene],RING_COLORS[scene+1],progress)
   points=[]
   for (x,y),(xx,yy) in zip(start,end):
    point=(blend(x,xx,progress)*scale,blend(y,yy,progress)*scale)
    points.append(tr(cx,cy,turn,point))
   ring_paths.append(points)
   path(g,points,(*col,84),8)
  # Draw the continuous paths before highlights and foreground letters.
  for j,points in enumerate(ring_paths):
   progress=rotation_ease((u-morph_start-j*.17)/(MORPH_DURATION-j*.17))
   col=color_blend(RING_COLORS[scene],RING_COLORS[scene+1],progress)
   path(d,points,(*col,255),1.8)
  hub=[tr(cx,cy,pi*j/4,(31,0)) for j in range(8)]
  d.polygon(hub,fill=(25,39,60,255)); path(d,hub,(*gold,218),1.5)
  core=morph if scene==2 else 0
  if core:
   for j in range(8):
    a=j*pi/4+core*pi/4
    x,y=tr(cx,cy,a,(22+28*core,0))
    star(d,x,y,3+4*core,(*gold,230))
   star(d,cx,cy,5+13*core,(*gold,250))
  for r in (21,15,8):
   d.ellipse((cx-r,cy-r,cx+r,cy+r),outline=(*gold,215-r*3),width=2)
  for j in range(8):
   x,y=tr(cx,cy,j*pi/4,(24,0))
   d.ellipse((x-1,y-1,x+1,y+1),fill=(*gold,230))
  locks=[]
  for ring,vertex in TARGET_VERTICES[scene]:
   corner_count=PATTERNS[scene][ring][0]
   x,y=ring_paths[ring][vertex*RING_SAMPLES//corner_count]
   angle=atan2(y-cy,x-cx)
   locks.append(tr(x,y,angle,(5,0)))
  letters=stages[scene]
  sheen=Image.new('RGBA',fx.size)
  light=VectorDraw(sheen)
  for j,at in enumerate(land):
   age=u-at
   if not -.10<=age<1.49:continue
   x,y=locks[j]
   tone=MATCH_COLORS[j]
   wake=light_curve(age+.10,.19,.27,.84)
   if wake:
    r=13+10*ease((age+.10)/.65)
    g.ellipse((x-r,y-r,x+r,y+r),fill=(*tone,round(188*wake)))
    r=3+2.8*wake
    light.ellipse((x-r,y-r,x+r,y+r),fill=(*tone,round(213*wake)))
   if age<0:continue
   for index,points in enumerate(ring_paths):
    delay=index*.065
    if age<=delay:continue
    reference=OUTLINES[scene][index]
    start=min(range(len(reference)),key=lambda k:hypot(cx+reference[k][0]-x,cy+reference[k][1]-y))
    direction=1 if (j+index)%2==0 else -1
    segment=[points[(start+k*direction)%len(points)] for k in range(len(points)//2+9)]
    draw_match_light(light,g,segment,age-delay,tone)
  fx.alpha_composite(sheen)
  # Composite letters after the rotating geometry, light trails and sparks.
  for j,(x,y) in enumerate(locks):
   opacity=1-ease(max(0,u-land[j])/.34)
   if opacity<=.25:continue
   art=letter_sprite(letters[j],TARGET_SIZE*AA).copy()
   art.putalpha(art.getchannel('A').point(lambda value:round(value*opacity)))
   px,py=round(x*AA-art.width/2),round(y*AA-art.height/2)
   shadow=Image.new('RGBA',art.size,(10,20,39))
   shadow.putalpha(art.getchannel('A'))
   for dx,dy in ((-2,0),(2,0),(0,-2),(0,2)):
    fx.alpha_composite(shadow,(px+dx,py+dy))
   fx.alpha_composite(art,(px,py))
  vector=Image.alpha_composite(halo.filter(ImageFilter.GaussianBlur(8*AA)),fx)
  im.alpha_composite(vector.resize((W,VECTOR_HEIGHT),Image.Resampling.LANCZOS),(0,0))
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
  record_reward_hits(pile,t,reward_contacts)
  front=Image.new('RGBA',im.size)
  d=ImageDraw.Draw(front)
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
   front.alpha_composite(sh,(round(bx-sh.width/2),round(by+r*press*.32-sh.height/2)))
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
  ImageDraw.Draw(mask).rectangle((0,rim_top,W,H),fill=255)
  visible=Image.new('RGBA',im.size)
  visible.paste(front,(0,0),mask)
  im=Image.alpha_composite(im,visible);d=ImageDraw.Draw(im)
  for j,at in enumerate(hits):
   age=u-at
   origin=sources.get(letters[j])
   if origin is None or not 0<=age<.55:continue
   sx,sy,letter_size=origin
   draw_letter_transfer(im,letters[j],(sx,sy),locks[j][:2],letter_size,age)
  collected,sparkle=draw_reward_shower(im,t,reward_contacts)
  banner=title_banner('BUBBLE WORD DROP',27,1,(8,22,42))
  im.alpha_composite(banner,(round(225-banner.width/2),round(32-banner.height/2)))
  x,y=REWARD_HUD
  if sparkle>0:
   hud_glow=Image.new('RGBA',im.size)
   halo_radius=11+6*sparkle
   ImageDraw.Draw(hud_glow).ellipse((x-halo_radius,y-halo_radius,x+halo_radius,y+halo_radius),fill=(255,202,94,round(138*sparkle)))
   im.alpha_composite(hud_glow.filter(ImageFilter.GaussianBlur(5)))
  r=8+2.2*sparkle
  d.polygon([(x,y-r),(x+r*.76,y),(x,y+r),(x-r*.76,y)],fill='#e6bd65',outline='#fff0b6')
  label(d,236,66,str(collected),18 if sparkle>.35 else 16,'#ffe3a4')
  draw_hand_pointer(im,d,t,pile,sources,hand_state,1)
  yield im.convert('RGB')
SFX_SAMPLE_RATE=48000
SFX_MIX=(
 '[1:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=duration=60,'
 'acompressor=threshold=0.15:ratio=2.2:attack=22:release=280,volume=0.76,'
 'afade=t=out:st=58:d=2[music];'
 '[2:a]volume=2.0[effects];'
 '[music][effects]amix=inputs=2:duration=first:normalize=0,'
 'alimiter=limit=0.90:level=0:latency=1[mix]'
)

MATCH_TAIL=3.3

def bubble_contact():
 # A damped membrane and a small breath of filtered air, kept close and dry.
 noise=Random(74)
 slow=fast=0
 samples=[]
 for i in range(round(.145*SFX_SAMPLE_RATE)):
  t=i/SFX_SAMPLE_RATE
  grain=noise.uniform(-1,1)
  fast+=.19*(grain-fast)
  slow+=.019*(grain-slow)
  attack=1-exp(-t/.005)
  release=1-ease((t-.09)/.055)
  membrane=(.092*sin(2*pi*164*t)+.029*sin(2*pi*294*t))*exp(-t/.028)
  air=.083*(fast-slow)*exp(-t/.037)
  samples.append(attack*release*(membrane+air))
 return samples

def match_chime(t,note):
 if t<0:return 0
 attack=1-exp(-t/.029)
 body=.72*sin(2*pi*note*t)*exp(-t/.92)
 resonance=.22*sin(2*pi*note*1.503*t)*exp(-t/.66)
 shimmer=.06*sin(2*pi*note*2.02*t)*exp(-t/.12)
 return .115*attack*(body+resonance+shimmer)

def add_reward_cues(samples,contacts):
 # A few staggered notes per wave read as one shower against the score.
 for launch,index,count in REWARD_DROPS:
  if index%3 or launch not in contacts:continue
  hit,_,_,_,lane=contacts[launch]
  note=(783.991,880,987.767,1046.502)[(index//3)%4]
  for start,duration,upward in ((launch,.38,False),(hit+REWARD_BOUNCE_TIME,.57,True)):
   offset=round(start*SFX_SAMPLE_RATE)
   pan=lane*.32
   left,right=sqrt((1-pan)/2),sqrt((1+pan)/2)
   for i in range(min(round(duration*SFX_SAMPLE_RATE),D*SFX_SAMPLE_RATE-offset)):
    t=i/SFX_SAMPLE_RATE
    q=t/duration
    envelope=ease(q/.16)*(1-ease((q-.27)/.73))
    if upward:
     phase=2*pi*(note*.66*t+note*.49*t*t/duration)
     value=.039*envelope*(.78*sin(phase)+.22*sin(phase*2.006))
    else:
     phase=2*pi*(note*1.18*t-note*.23*t*t/duration)
     value=.026*envelope*(.76*sin(phase)+.24*sin(phase*1.51))
    frame=(offset+i)*2
    samples[frame]+=left*value
    samples[frame+1]+=right*value

def write_interaction_audio(path,contacts):
 samples=array('f',[0.0])*(SFX_SAMPLE_RATE*D*2)
 click=bubble_contact()
 notes=(523.251,587.330,659.255,587.330,783.991)
 for index,letter in enumerate(all_letters):
  offset=round(tap_time[letter]*SFX_SAMPLE_RATE)
  for i,value in enumerate(click):
   frame=(offset+i)*2
   samples[frame]+=value*.88
   samples[frame+1]+=value*.88
  note=notes[index%len(taps)]
  offset=round(removal[letter]*SFX_SAMPLE_RATE)
  for i in range(round(MATCH_TAIL*SFX_SAMPLE_RATE)):
   t=i/SFX_SAMPLE_RATE
   decay=1-ease((t-1.55)/(MATCH_TAIL-1.55))
   direct=match_chime(t,note)*.65
   frame=(offset+i)*2
   samples[frame]+=(direct+.22*match_chime(t-.071,note)+.12*match_chime(t-.188,note)+.055*match_chime(t-.41,note))*decay
   samples[frame+1]+=(direct+.22*match_chime(t-.098,note)+.12*match_chime(t-.237,note)+.055*match_chime(t-.49,note))*decay
 add_reward_cues(samples,contacts)
 pcm=array('h',(round(sample*32767) for sample in samples))
 if sys.byteorder!='little':pcm.byteswap()
 with wave.open(str(path),'wb') as output:
  output.setparams((2,2,SFX_SAMPLE_RATE,0,'NONE','not compressed'))
  output.writeframes(pcm.tobytes())

FINAL_VIDEO_FILTER='scale=1080:1920:flags=lanczos,setsar=1'

project_dir=Path(__file__).resolve().parents[1]
cache_dir=project_dir/'.render-cache'
cache_dir.mkdir(exist_ok=True)
dest=cache_dir/'video.mp4'
sfx=cache_dir/'interaction-sfx.wav'
score=project_dir/'assets/background-music.mp3'
silent=cache_dir/'picture.mp4'
contacts={}
ff=imageio_ffmpeg.get_ffmpeg_exe()
command=[ff,'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
         '-c:v','libx264','-preset','veryfast','-threads','3','-crf','15','-pix_fmt','yuv420p',str(silent)]
with subprocess.Popen(command,stdin=subprocess.PIPE) as encoder:
 assert encoder.stdin is not None
 for index,frame in enumerate(render_frames(contacts),1):
  encoder.stdin.write(frame.tobytes())
  if index%(FPS*10)==0:print(f'Rendered {index//FPS} / {D} seconds',flush=True)
 encoder.stdin.close()
 if encoder.wait():raise RuntimeError('MP4 encoding failed')
if len(contacts)!=sum(REWARD_COUNTS):raise RuntimeError('Some reward impacts were not recorded')
write_interaction_audio(sfx,contacts)
subprocess.run([ff,'-v','error','-y','-i',str(silent),'-i',str(score),'-i',str(sfx),
                '-filter_complex',SFX_MIX,'-map','0:v:0','-map','[mix]',
                '-vf',FINAL_VIDEO_FILTER,'-c:v','libx264','-preset','veryfast','-crf','16','-threads','5','-pix_fmt','yuv420p',
                '-c:a','aac','-b:a','192k','-movflags','+faststart',str(dest)],check=True)
subprocess.run([ff,'-v','error','-xerror','-i',str(dest),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
dest.replace(project_dir/'video.mp4')
print(project_dir/'video.mp4')
