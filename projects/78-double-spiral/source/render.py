from array import array
from functools import lru_cache
from math import cos, exp, hypot, pi, sin
from pathlib import Path
from random import Random
import subprocess
import sys
import wave

from PIL import Image, ImageDraw, ImageFilter

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT.parents[1] / 'engine'))
import imageio_ffmpeg

W, H, FPS, LENGTH = 450, 800, 60, 13
CX, CY = 225, 520
TARGETS = 'KMXRTA'
TAPS = ((1.48, 7, 'X'), (2.63, 16, 'T'), (4.05, 4, 'K'),
        (5.45, 19, 'R'), (7.05, 14, 'A'), (9.07, 9, 'M'))
FLIGHT = .44
TRAY_X = (21, 235)
TRAY_Y, TRAY_WIDTH = 88, 194
SLOTS = [(x+39+58*i,TRAY_Y+34) for x in TRAY_X for i in range(3)]
PILE_TOP, FLOOR = 255, 774
LETTERS = list('GUHFTCNJAOPKZEXVBMSDRLQW')
rng = Random(77)
def spiral_arm(phase):
    path=[]
    for step in range(241):
        q=step/240
        angle=phase+q*4.8
        radius=45+139*q
        path.append((CX+radius*cos(angle), CY+1.16*radius*sin(angle),q))
    distances=[0.]
    for a,b in zip(path,path[1:]):
        distances.append(distances[-1]+hypot(b[0]-a[0],b[1]-a[1]))
    arm=[]
    for slot in range(10):
        distance=distances[-1]*slot/9
        index=min(range(len(path)),key=lambda i:abs(distances[i]-distance))
        x,y,q=path[index]
        radius=round(26+10*q+2.4*cos(slot*pi))
        arm.append((max(radius+4,min(W-radius-4,x)),y,radius))
    return arm

BUBBLES=spiral_arm(.64)+spiral_arm(.64+pi)
MATCHES = {index:(time,ch) for time,index,ch in TAPS}
for index,(_,ch) in MATCHES.items():
    LETTERS[index] = ch

def clamp(t):
    return max(0.,min(1.,t))

def ease(t):
    t=clamp(t)
    return t*t*(3-2*t)

def blend(a,b,t):
    return a+(b-a)*t

@lru_cache(maxsize=384)
def sprite(name, height):
    with Image.open(PROJECT/'assets'/name) as source:
        image=source.convert('RGBA')
    if name!='bubble.png':
        image=image.crop(image.getbbox())
    return image.resize((round(image.width*height/image.height),height),Image.Resampling.LANCZOS)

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
   sp=sprite(f'Letter_{ch}_Color.png',round(h*b_scale))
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

def glyph(image,ch,x,y,h,opacity=1,unmatched=False):
    name=f'Alphabet_{ch}_1.png' if unmatched else f'Letter_{ch}_Color.png'
    art=sprite(name,max(1,round(h)))
    if opacity<1:
        art=art.copy()
        art.putalpha(art.getchannel('A').point(lambda a:round(a*opacity)))
    image.alpha_composite(art,(round(x-art.width/2),round(y-art.height/2)))

def background():
    image=Image.new('RGBA',(W,H))
    image.putdata([(round(8+21*exp(-((x-160)/210)**2-y/470)),
                    round(33+106*exp(-((x-180)/280)**2-y/465)),
                    round(63+109*exp(-((x-200)/320)**2-y/700)),255)
                   for y in range(H) for x in range(W)])
    rays=Image.new('RGBA',image.size)
    draw=ImageDraw.Draw(rays)
    for x in (0,78,164,242):
        draw.polygon(((x,0),(x+25,0),(x+218,725),(x+84,565)),fill=(88,211,255,17))
    image.alpha_composite(rays)
    return image

BACKGROUND=background()
DUST=[(rng.randrange(W),rng.randrange(H),rng.uniform(.7,2.5)) for _ in range(37)]

@lru_cache(maxsize=2)
def ui_asset(name, width):
    with Image.open(PROJECT/'assets'/name) as source:
        image=source.convert('RGBA')
    image=image.crop(image.getbbox())
    return image.resize((width,round(width*image.height/image.width)),Image.Resampling.LANCZOS)

def draw_trays(image,t):
    ui=Image.new('RGBA',image.size)
    banner=title_banner('BUBBLE WORD DROP',27,1)
    ui.alpha_composite(banner,(round((W-banner.width)/2),round(32-banner.height/2)))
    grid=ui_asset('MSSK-1793614052362.png',187)
    ui.alpha_composite(grid,(round((W-grid.width)/2),174))
    for group,x in enumerate(TRAY_X):
        completed=max(at+FLIGHT for at,_,ch in TAPS if TARGETS.index(ch)//3==group)
        full=ease((t-completed)/.19)*(1-ease((t-completed-.26)/.65))
        ui.alpha_composite(ui_asset('fishpot1.png',TRAY_WIDTH),(x,TRAY_Y))
        for n in range(3):
            index=group*3+n
            sx,sy=SLOTS[index]
            ch=TARGETS[index]
            hit=next(at+FLIGHT for at,_,target in TAPS if target==ch)
            glyph(ui,ch,sx,sy,32,unmatched=t<hit)
        if full:
            sweep=x+TRAY_WIDTH*ease((t-completed)/.58)
            stars(ui,sweep,TRAY_Y+34,t-completed,full)
    image.alpha_composite(ui)

def stars(image,x,y,age,strength):
    d=ImageDraw.Draw(image)
    for i in range(7):
        a=i*2.399
        r=8+age*(40+i*7)
        px=x+cos(a)*r
        py=y+sin(a)*r
        size=(1.3+i%3)*strength
        c=(225,253,255,round(237*strength))
        d.polygon([(px,py-size*2),(px+size*.45,py),(px,py+size*2),(px-size*.45,py)],fill=c)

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

def droplet_step(bubbles,dt,time=None):
 for b in bubbles:
  if b.get('held'):continue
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
    a_mobility=0 if a.get('held') else 1
    b_mobility=0 if b.get('held') else 1
    if not a_mobility+b_mobility:continue
    correction=(reach-dist)/(a_mobility+b_mobility)
    a['x']-=nx*correction*a_mobility;a['y']-=ny*correction*a_mobility
    b['x']+=nx*correction*b_mobility;b['y']+=ny*correction*b_mobility
    speed=(b['vx']-a['vx'])*nx+(b['vy']-a['vy'])*ny
    if speed<-88 and abs(ny)>.31:
     strength=min(.43,abs(speed)*.00135)
     record_contact(a,time,strength)
     record_contact(b,time,strength*.82)
    if speed<0:
     impulse=-speed*.53
     a['vx']-=nx*impulse*a_mobility;a['vy']-=ny*impulse*a_mobility
     b['vx']+=nx*impulse*b_mobility;b['vy']+=ny*impulse*b_mobility
   r=a['r']
   if a['x']<r+4:a['x']=r+4;a['vx']=max(0,a['vx'])
   if a['x']>W-r-4:a['x']=W-r-4;a['vx']=min(0,a['vx'])
   if a['y']>FLOOR-r:
    speed=a['vy']
    if speed>86:record_contact(a,time,min(.48,speed*.00146))
    a['y']=FLOOR-r
    a['vy']=-max(0,speed)*(.15 if speed>86 else .10)

def spawn_bubble(index,x,y,r,ch):
    return dict(index=index,x=x,y=y,r=r,ch=ch,vx=0.,vy=0.)

def idle_pose(bubble,t):
    x,y,r=bubble['x'],bubble['y'],bubble['r']
    distance=hypot(x-CX,y-CY)
    start=.13+.13*(bubble['index']//10)+.23*(distance/240)
    u=max(0,t-start)
    travel=1-exp(-8*u)*cos(12.2*u)
    size=ease(u/.19)*(1+.25*exp(-5*u)*sin(17*u))
    press=.14*exp(-5*u)*sin(14*u)
    return blend(CX,x,travel),blend(CY,y,travel),r*size,press,bubble['ch']

def refill_lane(pile,r,source_x):
    def clearance(x):
        surface=min((b['y']-b['r'] for b in pile
                     if abs(x-b['x'])<.8*(b['r']+r)), default=FLOOR)
        return surface-.35*abs(source_x-x)
    return max(range(r+5,W-r-4,13),key=clearance)

def simulate():
    pile=[spawn_bubble(i,x,y,r,LETTERS[i]) for i,(x,y,r) in enumerate(BUBBLES)]
    for b in pile:b['held']=True
    origins={}
    pending=[]
    settled=0.
    for f in range(FPS*LENGTH):
        t=f/FPS
        for at,index,ch in TAPS:
            if index not in origins and t>=at:
                b=next(b for b in pile if b['index']==index)
                origins[index]=(b['x'],b['y'],b['r'])
        for b in pile[:]:
            match=MATCHES.get(b['index'])
            if match and t>=match[0]+.16:
                pile.remove(b)
                nearby=sorted((other for other in pile if other.get('held')),
                              key=lambda other:hypot(other['x']-b['x'],other['y']-b['y']))
                for neighbor in nearby[:2]:
                    neighbor['held']=False
                    neighbor['vx']=(b['x']-neighbor['x'])*.8
                    neighbor['vy']=46
                    record_contact(neighbor,t,.19)
                pending.append((t+.23,b))
                settled=t+1.45
        for event in pending[:]:
            when,old=event
            if t<when:continue
            pending.remove(event)
            radius=old['r']
            x=refill_lane(pile,radius,old['x'])
            bubble=spawn_bubble(len(BUBBLES)+old['index'],x,PILE_TOP-radius-8,radius,'NQJZUV'[old['index']%6])
            bubble['vy']=83
            pile.append(bubble)
            settled=t+1.35
        if t<settled:
            for substep in range(4):
                droplet_step(pile,1/(FPS*4),t+substep/(FPS*4))
        poses=[]
        for b in sorted(pile,key=lambda bubble:bubble['y']):
            if t<1.25:
                poses.append((idle_pose(b,t),True))
                continue
            match=MATCHES.get(b['index'])
            tap=match[0] if match else -100
            pressure=spring_wave(t-tap,.38,25,5.8)
            pressure+=spring_wave(t-b.get('impact_at',-100),b.get('impact_strength',0),23,5.2)
            poses.append(((b['x'],b['y'],b['r'],max(-.23,min(.41,pressure)),b['ch']),t<tap or match is None))
        yield t,poses,origins

def draw_bubble(image,pose,letter=True):
    x,y,r,press,ch=pose
    if r<2:return
    shell=sprite('bubble.png',max(1,round(r*2)))
    shell=shell.resize((max(1,round(shell.width*(1+.55*press))),max(1,round(shell.height*(1-press)))),Image.Resampling.BICUBIC)
    image.alpha_composite(shell,(round(x-shell.width/2),round(y-shell.height/2)))
    if letter:
        glyph(image,ch,x,y,round(r*.98*(1-.42*press)))

def draw_flights(image,t,origins):
    fx=Image.new('RGBA',image.size)
    d=ImageDraw.Draw(fx)
    for at,index,ch in TAPS:
        age=t-at
        if not 0<=age<FLIGHT+.48:continue
        tx,ty=SLOTS[TARGETS.index(ch)]
        if index not in origins:continue
        sx,sy,r=origins[index]
        if age<FLIGHT:
            q=ease(age/FLIGHT)
            def point(progress):
                return blend(sx,tx,progress)+(-1 if tx>sx else 1)*39*sin(pi*progress),blend(sy,ty,progress)
            tail=[point(max(0,q-i*.031)) for i in range(12)]
            for i,(a,b) in enumerate(zip(tail,tail[1:])):
                alpha=round(195*(1-i/12)*ease(q/.12))
                d.line((a,b),fill=(113,228,255,alpha),width=max(1,7-i//2))
                d.line((a,b),fill=(237,255,255,alpha),width=max(1,3-i//4))
            glyph(fx,ch,*tail[0],blend(r*.98,31,q))
        else:
            elapsed=age-FLIGHT
            stars(fx,tx,ty,elapsed,1-ease(elapsed/.48))
    image.alpha_composite(fx)

def frame(t,poses,origins):
    image=BACKGROUND.copy()
    d=ImageDraw.Draw(image)
    for x,y,r in DUST:
        y=(y-t*(7+r*2))%H
        d.ellipse((x-r,y-r,x+r,y+r),outline=(119,210,247,146))
    pile=Image.new('RGBA',image.size)
    for pose,show_letter in poses:
        draw_bubble(pile,pose,show_letter)
    image.alpha_composite(pile.crop((0,PILE_TOP,W,H)),(0,PILE_TOP))
    draw_trays(image,t)
    draw_flights(image,t,origins)
    return image.convert('RGB')

def audio(path):
    rate=48000
    data=array('f',[0])*(rate*LENGTH)
    def cue(start,duration,frequency,gain,decay,bend=0):
        offset=round(start*rate)
        for i in range(min(round(duration*rate),len(data)-offset)):
            t=i/rate
            amp=ease(t/.008)*exp(-t/decay)*ease((duration-t)/.09)
            phase=2*pi*(frequency*t+bend*t*t)
            data[offset+i]+=gain*amp*(sin(phase)+.19*sin(phase*2.01))
    for start,notes in ((0,(147,220,294)),(3.7,(131,196,294)),(7.5,(147,220,330))):
        for note in notes:
            for i in range(min(round(4.9*rate),len(data)-round(start*rate))):
                t=i/rate
                data[round(start*rate)+i]+=.031*ease(t/.7)*ease((4.9-t)/1.1)*sin(2*pi*note*t)
    for i in range(6):
        cue(.23+i*.084,.14,220+i*34,.085,.034,-155)
    for i,(at,_,_) in enumerate(TAPS):
        cue(at,.13,203,.122,.028,-310)
        cue(at+FLIGHT,.74,(660,784,587,740,880,988)[i],.10,.19)
    for at in (7.49,9.51):
        for i,n in enumerate((784,988,1175)):
            cue(at+i*.073,.92,n,.079,.25)
    pcm=array('h',(round(max(-1,min(1,x))*32767) for x in data))
    if sys.byteorder!='little':pcm.byteswap()
    with wave.open(str(path),'wb') as file:
        file.setparams((1,2,rate,0,'NONE','not compressed'))
        file.writeframes(pcm.tobytes())

def main():
    cache=PROJECT/'.render-cache'
    cache.mkdir(exist_ok=True)
    soundtrack=cache/'sound.wav'
    output=cache/'video.mp4'
    audio(soundtrack)
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    cmd=[ff,'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-',
         '-i',str(soundtrack),'-vf','scale=1080:1920:flags=lanczos','-c:v','libx264','-threads','5',
         '-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(output)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for t,poses,origins in simulate():
            proc.stdin.write(frame(t,poses,origins).tobytes())
        proc.stdin.close()
        if proc.wait():raise RuntimeError('Encoding failed')
    subprocess.run([ff,'-v','error','-xerror','-i',str(output),'-f','null','-'],check=True)
    output.replace(PROJECT/'video.mp4')

if __name__=='__main__':
    main()
