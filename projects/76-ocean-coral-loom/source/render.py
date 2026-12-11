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
def bubble_dot(d,x,y,r,col):
 a=col[3] if len(col)>3 else 220
 d.ellipse((x-r,y-r,x+r,y+r),fill=(col[0],col[1],col[2],max(20,a//4)),outline=(col[0],col[1],col[2],a),width=1)
 if r>=2.2:
  d.ellipse((x-r*.48,y-r*.52,x-r*.10,y-r*.14),fill=(245,253,255,min(255,a+20)))
def star(d,x,y,r,col):
 bubble_dot(d,x,y,max(1.5,r*.65),col)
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
def title_banner(text,letter_h,scale,shadow_rgb=(8,28,52)):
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
def ocean_bg():
 pixels=[]
 for y in range(OUT_H):
  ly=y/OUT_SCALE
  depth=ly/H
  caustic_fade=max(0,1-ly/460)**1.3
  for x in range(OUT_W):
   lx=x/OUT_SCALE
   caustic=(sin(lx*.042+ly*.018+sin(ly*.025)*1.4)*sin(lx*.023-ly*.021+1.1))*.5+.5
   ray1=exp(-((lx-135-ly*.26)/72)**2)*max(0,1-ly/580)
   ray2=exp(-((lx-265-ly*.18)/95)**2)*max(0,1-ly/620)
   ray3=exp(-((lx-355-ly*.12)/58)**2)*max(0,1-ly/480)
   rays=.75*ray1+.65*ray2+.5*ray3
   r=int(max(6,min(255, 28*(1-depth)**1.4 + 26*rays + 14*caustic*caustic_fade + 6)))
   g=int(max(24,min(255, 132*(1-depth*.68) + 48*rays + 26*caustic*caustic_fade + 22)))
   b=int(max(48,min(255, 174*(1-depth*.52) + 46*rays + 28*caustic*caustic_fade + 42)))
   pixels.append((r,g,b))
 canvas=Image.new('RGB',(OUT_W,OUT_H))
 canvas.putdata(pixels)
 return canvas.convert('RGBA')

bg=ocean_bg()
rng=Random(37)
dust=[(rng.randrange(14,W-14),rng.randrange(40,H-20),rng.uniform(2.0,5.2),rng.uniform(14,34),rng.random()*6.28) for _ in range(52)]
kelp_fronds=[
 (14,588,185,14,(12,92,98,135),0.2),
 (32,588,145,11,(18,122,120,120),1.4),
 (436,588,195,15,(12,92,98,135),2.5),
 (416,588,142,10,(18,122,120,120),3.7),
 (12,484,110,9,(16,104,118,110),0.9),
 (438,484,115,9,(16,104,118,110),2.1),
]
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
def silky_choreography(base_angle, role_sign, since, land):
 """Alternating fast-and-slow two-beat choreography for calm underwater rhythm."""
 # Match 1: Big dramatic expansion (0.65s) -> Gentle sway poise (1.80s)
 a0 = since - land[0]
 p0_a = rotation_ease(a0 / .65)
 p0_b = rotation_ease((a0 - .50) / 1.80)
 # Match 2: Counter-sway (1.40s) + Water-wave pulse (no second outward expansion)
 a1 = since - land[1]
 p1_a = rotation_ease(a1 / 1.40)
 # Match 3: Crisp 5-petal stretch (0.60s) -> Petal breath & poise (1.80s)
 a2 = since - land[2]
 p2_a = rotation_ease(a2 / .60)
 p2_b = rotation_ease((a2 - .48) / 1.80)
 # Match 4: Unhurried inward gather (1.75s) -> Crisp coil (0.75s)
 a3 = since - land[3]
 p3_a = rotation_ease(a3 / 1.75)
 p3_b = rotation_ease((a3 - 1.35) / .75)
 # Match 5: Crisp grand bloom (0.60s) -> Slow tranquil spiral drift (1.85s)
 a4 = since - land[4]
 p4_a = rotation_ease(a4 / .60)
 p4_b = rotation_ease((a4 - .45) / 1.85)

 wave5 = cos(5 * (base_angle - pi / 2))
 rad_off = (32.0 * p0_a
            + 22.0 * wave5 * p2_a + 6.0 * p2_b
            - 22.0 * p3_a
            + 40.0 * p4_a)
 twist_off = (0.14 * p0_b
              + role_sign * 0.24 * p1_a
              - 0.14 * p2_b
              - role_sign * 0.16 * p3_b
              + 0.20 * p4_b)
 scale_mul = (1.0
              + 0.18 * p0_a
              + 0.15 * wave5 * p2_a + 0.06 * p2_b
              - 0.11 * p3_a
              + 0.22 * p4_a)
 return rad_off, twist_off, scale_mul
def ease(t):
 t=clamp(t)
 return t*t*(3-2*t)
def tr(x,y,a,p):
 u,v=p
 return x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a)
def path(d,pts,c,w):
 d.line(pts+pts[:1],fill=c,width=w,joint='curve')
OCEAN_PALETTES = (
 ((18,128,146),(72,226,204),(255,122,102)),
 ((82,122,208),(118,218,242),(248,236,218)),
 ((38,168,196),(236,134,196),(255,204,118)),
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
    angle=2*pi*j/count+band*.13
    yield angle,petal(radius,twist),band,(12,10,8)[band]
 elif layer == 1:
  for j in range(8):
   angle=j*pi/4
   # Three nested chevrons form an eight-point wooden iris.
   for band,radius in enumerate((147,124,91)):
    points=((radius-35,-.25),(radius,0),(radius-35,.25),(radius-61,.16),(radius-49,0),(radius-61,-.16),(radius-35,-.25))
    yield angle,points,band,(13,11,9)[band]
 else:
  for j in range(6):
   angle=j*pi/3
   # Broad curled vanes make the innermost mechanism read as a turbine.
   for band in range(2):
    points=tuple((38+105*i/22, .92*(i/22)**1.35-.38+band*.14) for i in range(23))
    yield angle,points,band,(23,10)[band]
   yield angle,((43,-.1),(73,-.20),(90,.13),(68,.29),(43,-.1)),2,9

PARTS=tuple(tuple(mechanism_parts(layer)) for layer in range(3))

def socket_glass():
 art=shell(32)
 highlight=Image.new('RGBA',art.size)
 ImageDraw.Draw(highlight).ellipse((5,5,art.width-6,art.height-6),fill=(12,48,74,185))
 return Image.alpha_composite(highlight,art)

@lru_cache(maxsize=64)
def socket_sprite(size,opacity):
 art=SOCKET_GLASS.resize((size,size),Image.Resampling.LANCZOS)
 art.putalpha(art.getchannel('A').point(lambda value:round(value*opacity/8)))
 return art

SOCKET_GLASS=socket_glass()

def clamp_rgb(rgb, scale=1.0, add=0):
 return tuple(max(0, min(255, round(v * scale + add))) for v in rgb)

def draw_scallop_shell(d, g, cx, cy, angle, size, tone, alpha, open_amt=0.0, breath=0.0):
 a_int = round(255 * alpha)
 if a_int <= 4: return
 # Smooth rounded pearl-scallop shell with gentle breathing swell & nacre shimmer
 size_b = size * (1.0 + 0.06 * breath)
 fan = 0.78 + 0.08 * open_amt + 0.06 * breath
 pts = [tr(cx, cy, angle, (size_b * 0.10, -size_b * 0.16)), tr(cx, cy, angle, (size_b * 0.10, size_b * 0.16))]
 inner_pts = [tr(cx, cy, angle, (size_b * 0.16, 0))]
 steps = 32
 for i in range(steps + 1):
  frac = i / steps - 0.5
  theta = frac * fan * 2.0
  # Smooth rounded dome envelope + 7 gentle convex scallop flutes
  dome = cos(frac * pi * 0.52)
  flute = 0.94 + 0.06 * abs(sin(i / steps * 7 * pi))
  rad = size_b * dome * flute
  pts.append(tr(cx, cy, angle + theta, (rad, 0)))
  inner_pts.append(tr(cx, cy, angle + theta, (rad * 0.68, 0)))
 # Reverse order so hinge connects cleanly
 poly = [tr(cx, cy, angle, (size_b * 0.08, -size_b * 0.14))] + pts[2:] + [tr(cx, cy, angle, (size_b * 0.08, size_b * 0.14))]
 rib_col = (*clamp_rgb(tone, 0.72), round(140 * alpha))
 body = (*tone, a_int)
 nacre = (*clamp_rgb(tone, 1.14, 18), round((198 + 42 * breath) * alpha))
 rim = (*clamp_rgb(tone, 1.20, 26), a_int)
 d.polygon([(x + 1.5, y + 3) for x, y in poly], fill=(8, 32, 54, round(95 * alpha)))
 d.polygon(poly, fill=body, outline=rim)
 d.polygon(inner_pts, fill=nacre)
 g.polygon(inner_pts, fill=(*tone, round((24 + 34 * breath) * alpha)))
 for k in range(1, 7):
  frac = k / 7 - 0.5
  p0 = tr(cx, cy, angle, (size_b * 0.18, 0))
  p1 = tr(cx, cy, angle + frac * fan * 1.85, (size_b * 0.84, 0))
  d.line((p0, p1), fill=rib_col, width=1.1)
 hx, hy = tr(cx, cy, angle, (size_b * 0.14, 0))
 d.ellipse((hx - 3.6, hy - 3.6, hx + 3.6, hy + 3.6), fill=(255, 250, 238, a_int), outline=rib_col)

def bezier_quad(p0, p1, p2, steps=8):
 return [((1 - t)**2 * p0[0] + 2 * (1 - t) * t * p1[0] + t**2 * p2[0],
          (1 - t)**2 * p0[1] + 2 * (1 - t) * t * p1[1] + t**2 * p2[1])
         for t in (i / steps for i in range(steps + 1))]

def draw_coral_branch(d, p0, p1, p2, w_start, w_end, body, shadow, hi):
 pts = bezier_quad(p0, p1, p2, 8)
 n = len(pts) - 1
 for i in range(n):
  t = i / n
  w = w_start + (w_end - w_start) * t
  a, b = pts[i], pts[i + 1]
  d.line(((a[0] + 1.5, a[1] + 2.5), (b[0] + 1.5, b[1] + 2.5)), fill=shadow, width=w + 1.4, joint='curve')
  d.line((a, b), fill=body, width=w, joint='curve')
  if i % 2 == 1 and w > 3:
   d.ellipse((a[0] - w * 0.28, a[1] - w * 0.28, a[0] + w * 0.28, a[1] + w * 0.28), fill=hi)
 tip = pts[-1]
 r_tip = max(2.2, w_end * 0.68)
 d.ellipse((tip[0] - r_tip, tip[1] - r_tip, tip[0] + r_tip, tip[1] + r_tip), fill=hi)
 return pts

def draw_branching_coral(d, g, cx, cy, angle, size, tone, alpha, sway=0.0):
 a_int = round(255 * alpha)
 if a_int <= 4: return []
 shadow = (8, 34, 56, round(95 * alpha))
 body = (*tone, a_int)
 hi = (*clamp_rgb(tone, 1.20, 30), a_int)
 base = (cx, cy)
 # Organic curving main stem + sweeping left/right antler branches
 trunk_ctrl = tr(cx, cy, angle + 0.18 + sway * 0.4, (size * 0.28, 0))
 trunk_end = tr(cx, cy, angle - 0.06 + sway * 0.7, (size * 0.56, 0))
 pts_main = draw_coral_branch(d, base, trunk_ctrl, trunk_end, 7.2, 3.8, body, shadow, hi)
 # Left sweeping curve
 l_ctrl = tr(*trunk_ctrl, angle - 0.52 + sway, (size * 0.26, 0))
 l_end = tr(*trunk_ctrl, angle - 0.85 + sway * 1.3, (size * 0.52, 0))
 draw_coral_branch(d, trunk_ctrl, l_ctrl, l_end, 5.0, 2.4, body, shadow, hi)
 # Right sweeping curve
 r_ctrl = tr(*trunk_end, angle + 0.46 + sway, (size * 0.22, 0))
 r_end = tr(*trunk_end, angle + 0.82 + sway * 1.2, (size * 0.44, 0))
 draw_coral_branch(d, trunk_end, r_ctrl, r_end, 4.6, 2.2, body, shadow, hi)
 # Upper fork
 u_ctrl = tr(*trunk_end, angle - 0.28 + sway * 1.1, (size * 0.20, 0))
 u_end = tr(*trunk_end, angle - 0.44 + sway * 1.4, (size * 0.38, 0))
 draw_coral_branch(d, trunk_end, u_ctrl, u_end, 4.0, 2.0, body, shadow, hi)
 # Tiny secondary bud
 b_ctrl = tr(*l_ctrl, angle - 0.30 + sway, (size * 0.14, 0))
 b_end = tr(*l_ctrl, angle - 0.12 + sway * 1.3, (size * 0.28, 0))
 draw_coral_branch(d, l_ctrl, b_ctrl, b_end, 3.2, 1.8, body, shadow, hi)
 for tip in (l_end, r_end, u_end, b_end):
  g.ellipse((tip[0] - 5.5, tip[1] - 5.5, tip[0] + 5.5, tip[1] + 5.5), fill=(*tone, round(85 * alpha)))
 return pts_main + [u_end]

def draw_starfish(d, cx, cy, angle, radius, tone, alpha):
 a_int = round(255 * alpha)
 if a_int <= 4: return
 # Smooth 50-point plump rounded starfish contour (rounded arm tips & curved valleys)
 pts = []
 inner_pts = []
 for k in range(50):
  th = 2 * pi * k / 50
  lobe = (0.5 + 0.5 * cos(5 * th)) ** 1.35
  r = radius * (0.44 + 0.56 * lobe)
  pts.append(tr(cx, cy, angle + th, (r, 0)))
  inner_pts.append(tr(cx, cy, angle + th, (r * 0.62, 0)))
 dark_rim = (*clamp_rgb(tone, 0.72), a_int)
 body = (*tone, a_int)
 puff = (*clamp_rgb(tone, 1.15, 22), round(220 * alpha))
 d.polygon([(x + 1.5, y + 3) for x, y in pts], fill=(8, 30, 52, round(105 * alpha)))
 d.polygon(pts, fill=body, outline=dark_rim)
 d.polygon(inner_pts, fill=puff)
 # Tapered pearl-like dots along each plump arm + central rosette
 for i in range(5):
  a = angle + i * 2 * pi / 5
  for frac, dr in ((0.26, 2.2), (0.48, 1.9), (0.68, 1.5), (0.83, 1.1)):
   px, py = tr(cx, cy, a, (radius * frac, 0))
   d.ellipse((px - dr, py - dr, px + dr, py + dr), fill=(255, 248, 232, round(225 * alpha)))
 d.ellipse((cx - 3.6, cy - 3.6, cx + 3.6, cy + 3.6), fill=(255, 236, 182, a_int))

def draw_anemone(d, g, cx, cy, angle, size, tone, alpha, t_phase):
 a_int = round(255 * alpha)
 if a_int <= 4: return
 tip_col = (*clamp_rgb(tone, 1.20, 35), a_int)
 mid_col = (*tone, round(210 * alpha))
 for k in (-2, -1, 0, 1, 2):
  spread = k * 0.24
  wiggle = sin(t_phase + k * 0.9) * 0.14
  p0 = (cx, cy)
  p1 = tr(cx, cy, angle + spread * 0.7 + wiggle * 0.5, (size * 0.52, 0))
  p2 = tr(cx, cy, angle + spread + wiggle, (size * (0.95 - abs(k) * 0.08), 0))
  d.line((p0, p1, p2), fill=mid_col, width=4.2 - abs(k) * 0.5, joint='curve')
  d.ellipse((p2[0] - 2.6, p2[1] - 2.6, p2[0] + 2.6, p2[1] + 2.6), fill=tip_col)
  g.ellipse((p2[0] - 5, p2[1] - 5, p2[0] + 5, p2[1] + 5), fill=(*tone, round(80 * alpha)))

def draw_jellyfish(d, g, cx, cy, angle, size, tone, alpha, t_phase):
 a_int = round(255 * alpha)
 if a_int <= 4: return
 # Breathing umbrella pulsation: widens & contracts organically
 swim = sin(t_phase * 2.5)
 w_mul = 1.0 + 0.14 * swim
 h_mul = 1.0 - 0.12 * swim
 # Outer translucent dome with scalloped skirt edge
 bell_pts = []
 for i in range(13):
  theta = -pi / 2 + pi * i / 12
  u = cos(theta) * size * 0.56 * h_mul
  v = sin(theta) * size * 0.68 * w_mul
  bell_pts.append(tr(cx, cy, angle, (u, v)))
 # Scalloped lower rim closing the bell
 for i in range(5, 0, -1):
  frac = i / 6 * 2 - 1
  scallop_u = -size * (0.04 + 0.05 * (i % 2))
  bell_pts.append(tr(cx, cy, angle, (scallop_u, frac * size * 0.64 * w_mul)))
 hi = (*clamp_rgb(tone, 1.25, 38), round(225 * alpha))
 d.polygon(bell_pts, fill=(*tone, round(105 * alpha)), outline=hi)
 g.polygon(bell_pts, fill=(*tone, round(72 * alpha)))
 # Inner glowing bioluminescent core dome
 core_pts = []
 for i in range(9):
  theta = -pi / 2 + pi * i / 8
  u = cos(theta) * size * 0.34 * h_mul + size * 0.06
  v = sin(theta) * size * 0.38 * w_mul
  core_pts.append(tr(cx, cy, angle, (u, v)))
 d.polygon(core_pts, fill=(*clamp_rgb(tone, 1.18, 28), round(145 * alpha)))
 # Glowing crescent highlight on top of the translucent umbrella
 arc_pts = [tr(cx, cy, angle, (cos(-0.55 + 0.22 * i) * size * 0.45 * h_mul,
                               sin(-0.55 + 0.22 * i) * size * 0.50 * w_mul))
            for i in range(6)]
 d.line(arc_pts, fill=(245, 253, 255, round(185 * alpha)), width=2.0, joint='curve')
 # 2 thicker ruffled oral arms + 4 delicate trailing tentacles
 for k, width, length, amp in ((-1, 1.5, 0.92, 0.16), (-0.45, 2.8, 0.68, 0.12),
                               (0.0, 1.4, 1.05, 0.18), (0.45, 2.8, 0.68, 0.12), (1, 1.5, 0.92, 0.16)):
  pts = []
  for s in range(7):
   frac = s / 6
   u = -size * 0.05 - frac * size * length
   v = k * size * 0.36 * w_mul + sin(t_phase * 2.5 - frac * 3.8 + k * 1.4) * size * amp * frac
   pts.append(tr(cx, cy, angle, (u, v)))
  t_alpha = round((195 if width > 2 else 155) * alpha)
  d.line(pts, fill=(*clamp_rgb(tone, 1.18, 30), t_alpha), width=width, joint='curve')

def draw_nautilus(d, cx, cy, angle, size, tone, alpha):
 a_int = round(255 * alpha)
 if a_int <= 4: return
 pts = []
 for i in range(18):
  th = i * 0.38
  r = size * 0.14 * exp(0.115 * th)
  pts.append(tr(cx, cy, angle + th, (r, 0)))
 d.polygon(pts, fill=(*tone, a_int), outline=(*clamp_rgb(tone, 1.18, 26), a_int))
 for i in range(4, 16, 3):
  d.line(((cx, cy), pts[i]), fill=(*clamp_rgb(tone, 0.52), round(180 * alpha)), width=1.2)
 d.ellipse((cx - 2.5, cy - 2.5, cx + 2.5, cy + 2.5), fill=(255, 245, 212, a_int))

def pearl_pin(draw, x, y, radius):
 draw.ellipse((x-radius+1,y-radius+2,x+radius+1,y+radius+2),fill=(8,26,44,220))
 draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill='#5ec7cf',outline='#b88e4e')
 draw.ellipse((x-radius*.62,y-radius*.65,x+radius*.48,y+radius*.45),fill='#e6fbff')
 draw.line(((x-radius*.35,y+1),(x+radius*.35,y-1)),fill='#ffffff')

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
  motion=ease((t-4.29)/1.0)
  standoff=10*motion
  layer_palette=[(92,226,214),(162,188,255),(252,174,142)]
  c=layer_palette[scene]
  for bx0,by0,bh,bw,kcol,kphase in kelp_fronds:
   pts=[]
   for step in range(9):
    frac=step/8
    sway=sin(t*1.4+kphase+frac*2.4)*11*frac
    pts.append((bx0+sway,by0-bh*frac))
   d.line(pts,fill=kcol,width=bw,joint='curve')
   for step in range(2,8,2):
    lx,ly=pts[step]
    side=1 if step%4==2 else -1
    leaf=[(lx,ly),(lx+side*14,ly-10),(lx+side*8,ly-20)]
    d.polygon(leaf,fill=kcol)
  draw_branching_coral(d,g,28,582,-pi/2+.22,52,(22,126,134),0.55,sway=.05*sin(t*1.3))
  draw_branching_coral(d,g,422,582,-pi/2-.22,54,(22,126,134),0.55,sway=-.05*sin(t*1.3))
  for x0,y0,r,speed,phase in dust:
   yy=(y0-t*speed)%(VECTOR_HEIGHT-12)+6
   xx=x0+sin(t*1.6+phase)*5
   bubble_dot(d,xx,yy,r,(195,246,255,175))
  for third in range(3):
   r=54+38*third
   teeth=12+third*6
   shape=[]
   for tooth in range(teeth*4):
    ca=tooth*2*pi/(teeth*4)+motion*(third-1)*.44
    rr=r+(4 if tooth%4 in (1,2) else 0)
    shape.append(tr(cx,cy,ca,(rr,0)))
   path(d,shape,(68,142,158,108),2)
  for spoke in range(8):
   a=spoke*pi/4
   r_end=144+standoff
   # Option A: Graceful symmetrical S-curved bioluminescent water-vein filaments
   for sign in (-1, 1):
    p0=tr(cx,cy,a,(28,0))
    p1=tr(cx,cy,a+sign*.16,(74+standoff*.4,0))
    p2=tr(cx,cy,a-sign*.08,(106+standoff*.7,0))
    p3=tr(cx,cy,a,(r_end,0))
    curve=bezier_quad(p0,p1,p2,6)+bezier_quad(p2,p3,p3,4)[1:]
    g.line(curve,fill=(110,224,242,48),width=4,joint='curve')
    d.line(curve,fill=(165,242,252,115),width=1.4,joint='curve')
   x,y=tr(cx,cy,a,(r_end,0))
   pearl_pin(d,x,y,2.8)
  for radius in (156,162,178,182):
   d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),outline=(*c,64),width=1)
  for j in range(40):
   angle=j*pi/20
   d.line((tr(cx,cy,angle,(174,0)),tr(cx,cy,angle,(181,0))),fill=(124,205,216,135))
  for j in range(10):
   x,y=tr(cx,cy,j*pi/5,(167,0))
   pearl_pin(d,x,y,3)
  stages=('KRATM','FZNCQ','VYBLS')
  active_ribbons=[]
  anchor_pts=[(cx,cy,0.0)]*5
  for layer in range(3):
   since=t-layer*19
   if since<-2.10:continue
   spent=since-(land[4]+.22)
   if spent>2.50:continue
   emerge=1.0 if layer==0 else ease((since+2.10)/2.05)
   spinup=.14*rotation_ease((since-4.4)/1.9)+.10*rotation_ease((since-11.42)/1.55)
   cadence=[(since-hit) for hit in land]
   lock_pts=[tr(cx,cy,pi/2+2*pi*j/5+spinup,((114,97,84)[layer],0)) for j in range(5)]
   shade=layer_palette[layer]
   ribbons=[]
   def layer_transform(j, base_angle, base_r, role_sign=1):
    sector=min(range(5),key=lambda s:abs(sin((base_angle-(pi/2+2*pi*s/5))/2)))
    stagger=(sector%5)*.16
    local_fall=max(0.0,spent-stagger)
    dissolve=ease(local_fall/1.80)
    shrink=(.22+.78*emerge)*(1-.50*dissolve)
    alpha=emerge*(1-ease(local_fall/1.65))
    age=cadence[sector]
    open_amt=rotation_ease(age/.75)
    rad_off,twist_off,scale_mul=silky_choreography(base_angle,role_sign,since,land)
    spread=(6*open_amt+58*dissolve+rad_off)*shrink
    unfurl=(1-emerge)*.22+dissolve*.25+twist_off
    px,py=tr(cx,cy-28*dissolve,base_angle+unfurl,(base_r*shrink+spread,0))
    return px,py,shrink*scale_mul,alpha,sector,open_amt,twist_off,dissolve
   if layer==0:
    # Layer 0: Inner Scallop Shells (r=66) + Outer Organic Branching Corals (r=96)
    for j in range(10):
     angle=pi/2+2*pi*j/10+spinup*.75
     ca=angle+pi/10
     cx0,cy0,shrink,alpha,sector,open_amt,rebound,dissolve=layer_transform(j,ca,96,-1)
     if alpha>.02:
      coral_tone=(255,122,102) if j%2==0 else (72,226,204)
      cpts=draw_branching_coral(d,g,cx0,cy0,ca+rebound*.7+dissolve*.4,80*shrink,coral_tone,alpha,sway=rebound+.06*sin(t*1.7+j))
      if cpts:ribbons.append((cpts,coral_tone,3,sector,0))
     sx0,sy0,shrink,alpha,sector,open_amt,rebound,dissolve=layer_transform(j,angle,66,1)
     if alpha>.02:
      sa=angle+.22*open_amt+rebound+dissolve*.5
      shell_tone=(248,228,214) if j%2==0 else (188,242,245)
      draw_scallop_shell(d,g,sx0,sy0,sa,58*shrink,shell_tone,alpha,open_amt,breath=.5+.5*sin(t*2.1+j*.62))
      if layer==scene and j%2==0:
       ax,ay=tr(sx0,sy0,sa,(30*shrink,0))
       anchor_pts[j//2]=(ax,ay,sa)
   elif layer==1:
    # Layer 1: Inner Sea Anemones (r=68) + Outer 5-Arm Starfish (r=110)
    for j in range(10):
     angle=pi/2+2*pi*j/10-spinup*.85
     ax,ay,shrink,alpha,sector,open_amt,rebound,dissolve=layer_transform(j,angle,68,-1)
     if alpha>.02:
      atone=(166,148,246) if j%2==0 else (102,222,242)
      draw_anemone(d,g,ax,ay,angle+.25*open_amt+rebound+dissolve*.35,70*shrink,atone,alpha,t*2.1+j)
      ribbons.append(([(ax,ay),tr(ax,ay,angle+rebound,(64*shrink,0))],atone,3,sector,0))
    for j in range(5):
     angle=pi/2+2*pi*j/5+spinup*.65
     sx0,sy0,shrink,alpha,sector,open_amt,rebound,dissolve=layer_transform(j,angle,110,1)
     if alpha>.02:
      draw_starfish(d,sx0,sy0,angle+.4*open_amt+rebound+dissolve*.6,35*shrink,(255,186,112) if j%2==0 else (246,144,158),alpha)
      if layer==scene:
       anchor_pts[j]=(sx0,sy0,angle)
   else:
    # Layer 2: 5-Fold Inner Nautilus Spirals (r=66) + Outer Translucent Jellyfish (r=108)
    for j in range(5):
     angle=pi/2+2*pi*j/5+spinup
     jx,jy,shrink,alpha,sector,open_amt,rebound,dissolve=layer_transform(j,angle,108,1)
     if alpha>.02:
      ja=angle+rebound*.8+dissolve*.4
      jtone=(244,136,204) if j%2==0 else (106,242,255)
      draw_jellyfish(d,g,jx,jy,ja,54*shrink,jtone,alpha,t+j)
      ribbons.append(([(cx,cy),(jx,jy)],jtone,3,sector,0))
      if layer==scene:
       bx,by=tr(jx,jy,ja,(13*shrink,0))
       anchor_pts[j]=(bx,by,ja)
     na=angle+pi/5-spinup*.5
     nx0,ny0,shrink,alpha,sector,open_amt,rebound,dissolve=layer_transform(j,na,66,-1)
     if alpha>.02:
      draw_nautilus(d,nx0,ny0,na+rebound+dissolve*.5,35*shrink,(255,212,138) if j%2==0 else (142,224,235),alpha)
   if layer==scene:
    active_ribbons=ribbons
   # Gentle rising sea-foam bubbles as the layer dissolves away
   if 0<spent<1.65:
    for b_idx in range(12):
     ba=2*pi*b_idx/12+spent*1.1
     br=55+spent*82+(b_idx%3)*18
     bx,by=tr(cx,cy-spent*38,ba,(br,0))
     fade_b=max(0,1-spent/1.65)
     bubble_dot(d,bx,by,2.5+(b_idx%3)*1.2,(*shade,round(210*fade_b)))
   if .90<spent<1.65:
    bounce=spent-.90
    rr=15+bounce*210
    d.ellipse((cx-rr,476-rr*.18,cx+rr,476+rr*.18),outline=(*shade,int(240*(1-bounce/.75))),width=3)
    d.ellipse((cx-rr*.68,476-rr*.12,cx+rr*.68,476+rr*.12),outline=(210,248,255,int(180*(1-bounce/.75))),width=2)
  spin=.34*rotation_ease((u-4.45)/1.64)+.32*rotation_ease((u-11.5)/1.24)
  for j in range(8):
   a=j*pi/4+t*.12
   px,py=tr(cx,cy,a,(20,0))
   draw_scallop_shell(d,g,px,py,a,18,(196,244,248),0.92,breath=.5+.5*sin(t*2.3+j*.78))
  core=ease((t-(38+land[4]))/.84)
  if core:
   for j in range(8):
    a=j*pi/4+core*pi/4
    x,y=tr(cx,cy,a,(24+30*core,0))
    pearl_pin(d,x,y,6.5)
   g.ellipse((cx-26*core,cy-26*core,cx+26*core,cy+26*core),fill=(165,248,255,150))
  for r in (21,15,9):
   d.ellipse((cx-r,cy-r,cx+r,cy+r),outline=(176,246,255,220-r*3),width=2)
  d.ellipse((cx-8,cy-8,cx+8,cy+8),fill=(228,252,255,245),outline=(140,230,245,255))
  d.ellipse((cx-4,cy-5,cx,cy-1),fill=(255,255,255,255))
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
   if not 0<=age<1.25:continue
   x,y,angle=locks[j]
   big=j==4
   tone=[(125,255,232),(168,218,255),(255,196,162),(206,184,255),(255,236,168)][j]
   strength=max(0,1-age/.38)
   if strength:
    g.ellipse((x-22,y-22,x+22,y+22),fill=(*tone,round(220*strength)))
    star(d,x,y,5+15*strength,(*tone,round(250*strength)))
   # Concentric Ripple Effect (slowly expanding & fading) + Bioluminescent Spotlight
   for r_idx in range(3):
    rage=age-r_idx*.15
    if 0<=rage<1.25:
     rp=rage/1.25
     rr=12+(1-(1-rp)**2)*(155 if big else 120)
     ralpha=round(205*(1-rp)**1.5)
     d.ellipse((x-rr,y-rr,x+rr,y+rr),outline=(*tone,ralpha),width=max(1.0,2.4-r_idx*.6))
   if age<.75:
    spot_r=46+24*ease(age/.4)
    g.ellipse((x-spot_r,y-spot_r,x+spot_r,y+spot_r),fill=(*tone,round(58*(1-age/.75))))
   # 5-Stage Symmetrical Visual Signatures
   if j==0 and age<.95:
    # Tap 0: Gentle symmetrical breathing ring from center pearl
    rr=24+age*155
    d.ellipse((cx-rr,cy-rr,cx+rr,cy+rr),outline=(*tone,round(170*(1-age/.95))),width=2)
   elif j==1 and age<1.45:
    # Tap 1: Water-wave pulse rings expanding smoothly from center + glowing outer arcs
    for r_i in range(2):
     rage=age-r_i*.22
     if 0<=rage<1.20:
      rp=rage/1.20
      rr=26+(1-(1-rp)**2)*155
      ralpha=round(195*(1-rp)**1.5)
      g.ellipse((cx-rr,cy-rr,cx+rr,cy+rr),outline=(*tone,round(ralpha*.55)),width=6)
      d.ellipse((cx-rr,cy-rr,cx+rr,cy+rr),outline=(220,250,255,ralpha),width=2-r_i)
    fade_a=round(165*(1-age/1.45))
    for k in range(5):
     ang=pi/2+2*pi*k/5+spin+age*.35
     p0=tr(cx,cy,ang,(154,0)); p1=tr(cx,cy,ang+.32,(154,0))
     g.line((p0,p1),fill=(*tone,fade_a),width=7,joint='curve')
   elif j==2 and age<1.10:
    # Tap 2: 5-fold symmetrical water-vein rays from center to all 5 lock directions
    fade_a=round(200*(1-age/1.10))
    q_ray=ease(age/.45)
    for k in range(5):
     ang=pi/2+2*pi*k/5+spin
     p0=tr(cx,cy,ang,(24,0)); p1=tr(cx,cy,ang,(24+120*q_ray,0))
     g.line((p0,p1),fill=(*tone,fade_a),width=7)
     d.line((p0,p1),fill=(235,252,255,fade_a),width=1.8)
   elif j==3 and age<1.10:
    # Tap 3: 10-point pearl halo gathering inward smoothly
    fade_a=round(210*(1-age/1.10))
    halo_r=154-24*rotation_ease(age/.85)
    for k in range(10):
     px,py=tr(cx,cy,k*pi/5+spin*.5+age*.3,(halo_r,0))
     bubble_dot(d,px,py,3.5,(*tone,fade_a))
   elif j==4 and age<1.25:
    # Tap 4: 10-fold finale bloom & expanding double center ripples
    fade_a=round(225*(1-age/1.25))
    for r_i in range(2):
     rr=20+(age-r_i*.12)*165
     if rr>20:
      d.ellipse((cx-rr,cy-rr,cx+rr,cy+rr),outline=(*tone,fade_a),width=2.5)
    for k in range(10):
     tip=tr(cx,cy,k*pi/5+age*.4,(32+125*ease(age/.85),0))
     bubble_dot(d,*tip,3.2+2*(1-age/1.25),(*tone,fade_a))
   # Bioluminescent pulse races along the unlocked sector's coral/shell ribbons.
   for pts,_,_,sector,band in active_ribbons:
    if (not big and sector!=j) or (big and band!=0):continue
    if len(pts)<3:continue
    q=ease(age/(.72+band*.10))*(len(pts)-1)
    idx=min(len(pts)-2,int(q))
    p=q-idx
    tip=(pts[idx][0]+(pts[idx+1][0]-pts[idx][0])*p,pts[idx][1]+(pts[idx+1][1]-pts[idx][1])*p)
    beam=pts[:idx+1]+[tip]
    opacity=int(230*max(0,1-age/1.25))
    g.line(beam,fill=(*tone,opacity),width=12,joint='curve')
    d.line(beam,fill=(235,252,255,opacity),width=2.5,joint='curve')
    if age<.95:star(d,*tip,5,(*tone,235))
   # Each broken latch throws pearlescent shell shards and bubble sparks outward.
   for k in range(30 if big else 19):
    direction=angle+(k%9-4)*.34+(pi if k%5==0 else 0)
    speed=55+(k*29)%190
    px=x+cos(direction)*age*speed
    py=y+sin(direction)*age*speed+130*age**2
    fade=clamp(1-age/(.47+(k%7)*.10))
    if fade<=0:continue
    tip=(px-cos(direction)*10*fade,py-sin(direction)*10*fade)
    d.line((tip,(px,py)),fill=(*tone,round(246*fade)),width=1.2)
    if k%3==0:
     fragment=[tr(px,py,k+age*9,(a*fade,b*fade)) for a,b in ((-5,-2),(5,-1),(2,3))]
     d.polygon(fragment,fill=(130+k%4*26,210+k%3*15,232,round(245*fade)))
   if big:
    for k in range(10):
     turn=k*2*pi/10
     tip=tr(cx,cy+110*age**2,turn,(30+125*age,0))
     star(d,*tip,2+4*(1-age/1.25),(*tone,round(235*(1-age/1.25))))
  vector=Image.alpha_composite(halo.filter(ImageFilter.GaussianBlur(8*AA)),fx)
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
  # Rewards: Clear parabolic fall -> bounce & squash -> arc to HUD with soft tapered comet trail.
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
   # Slow-fading concentric water ripples at landing point
   ripple_age = age - 1.15
   if 0 <= ripple_age < 1.25:
    for r_i in range(2):
     ra = ripple_age - r_i * 0.16
     if 0 <= ra < 1.10:
      rp = ra / 1.10
      rr = 8 + (1 - (1 - rp) ** 2) * 44
      ralpha = round(185 * (1 - rp) ** 1.6)
      rd.ellipse((land_x - rr, land_y - rr * 0.45, land_x + rr, land_y + rr * 0.45),
                 outline=(175, 248, 255, ralpha), width=2 - r_i)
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
   # Tightly spaced, tapered translucent bubble-bead chain matching reference (tail -> head)
   for k in range(8, 0, -1):
    ta = age - k * 0.020
    if ta > 0:
     bx, by = reward_pos(ta)
     s = 1.0 - k / 9.0
     r_dot = 3.0 + 4.8 * s
     alpha_dot = round(185 * s)
     rd.ellipse((bx - r_dot, by - r_dot, bx + r_dot, by + r_dot),
                fill=(175, 244, 255, alpha_dot),
                outline=(230, 252, 255, min(255, alpha_dot + 30)), width=1)
   r = 10.0 - 2.2 * (rotation_ease((age - 1.53) / 0.92) if age >= 1.53 else 0)
   if j % 2 == 0:
    poly = [(xx, yy - r), (xx + r * 0.74, yy), (xx, yy + r), (xx - r * 0.74, yy)]
    rd.polygon(poly, fill='#6ee2f5', outline='#0d4a6e', width=2)
    rd.line(((xx, yy - r * 0.7), (xx, yy + r * 0.7)), fill='#ffffff', width=1)
   else:
    rd.ellipse((xx - r * 0.85, yy - r * 0.85, xx + r * 0.85, yy + r * 0.85), fill='#fff5d8', outline='#1b6a8a', width=2)
    rd.ellipse((xx - r * 0.45, yy - r * 0.50, xx - r * 0.05, yy - r * 0.10), fill='#ffffff')
  im = Image.alpha_composite(im, reward_overlay)
  d = VectorDraw(im)
  banner=title_banner('BUBBLE WORD DROP',27,OUT_SCALE,(8,28,52))
  im.alpha_composite(banner,(round(225*OUT_SCALE-banner.width/2),round(32*OUT_SCALE-banner.height/2)))
  x,y=213,66
  r=8+2.0*sparkle
  d.polygon([(x,y-r),(x+r*.76,y),(x,y+r),(x-r*.76,y)],fill='#6ee2f5',outline='#0d4a6e',width=1.6)
  d.line(((x,y-r*.68),(x,y+r*.68)),fill='#ffffff',width=1.1)
  label(d,238,66,str(collected),18 if sparkle>.35 else 16,'#e8f9ff')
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
