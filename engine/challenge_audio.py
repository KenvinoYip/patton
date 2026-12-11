from ctypes import *
from math import sin,exp,tau,cos,pi
def score(taps,duration=14,impact=None):
 sr=48000
 samples=(c_float*(sr*duration))()
 def tone(at,len_,freq,amp,decay=5,sweep=0,harm=.0):
  start=round(at*sr)
  for i in range(min(round(len_*sr),len(samples)-start)):
   t=i/sr
   phase=tau*(freq*t+sweep*t*t/2)
   env=min(1,t/.007)*exp(-decay*t/len_)*(1-t/len_)
   samples[start+i]+=amp*env*(sin(phase)+harm*sin(phase*2.02))
 chords=[(98,146.83,196,246.94,293.66),(82.41,130.81,196,246.94,329.63),(73.42,110,146.83,220,261.63),(87.31,130.81,174.61,220,261.63),(98,146.83,196,246.94,293.66)]
 for j in range(1+int(duration/5.5)):
  chord=chords[j%len(chords)]
  at=5.5*j-1.4
  for n,f in enumerate(chord):
   for i in range(max(0,round(at*sr)),min(len(samples),round((at+8)*sr))):
    t=i/sr; local=t-at
    attack=min(1,local/2.0);release=min(1,(8-local)/2.5)
    envelope=sin(pi/2*attack)**2*sin(pi/2*release)**2
    slow=.86+.14*sin(tau*(.17+n*.023)*t+n)
    samples[i]+=envelope*slow*(.044 if n<2 else .027)*(sin(tau*f*t+.3*sin(tau*.11*t+n))+.22*sin(tau*f*1.0017*t+n))
 for t in taps:
  tone(t,.094,460,.093,5,-1100,.12)
  tone(t+.50,.095,840,.039,5,-100,.10)
 hit=taps[-1]+.5 if impact is None else impact
 for moment in ([hit] if isinstance(hit,(int,float)) else hit):
  tone(moment,.70,68,.16,4,-24,.07)
  for i,f in enumerate((196,293.66,392,587.33)):
   tone(moment+i*.045,1.15,f,.049,2,0,.11)
 for i in range(len(samples)):
  t=i/sr
  samples[i]*=min(1,t/.22,max(0,(duration-t)/1.2))
 lib=CDLL('/Applications/ChatGPT.app/Contents/Resources/codex-cli/codex-resources/voice/lib/libopus.0.dylib')
 lib.opus_encoder_create.argtypes=[c_int32,c_int,c_int,POINTER(c_int)]
 lib.opus_encoder_create.restype=c_void_p
 lib.opus_encode_float.argtypes=[c_void_p,POINTER(c_float),c_int,POINTER(c_ubyte),c_int32]
 lib.opus_encode_float.restype=c_int
 lib.opus_encoder_destroy.argtypes=[c_void_p]
 err=c_int(); enc=lib.opus_encoder_create(sr,1,2049,byref(err))
 assert enc and err.value==0
 packets=[]
 buf=(c_ubyte*4000)()
 for i in range(0,len(samples),960):
  n=lib.opus_encode_float(enc,cast(byref(samples,i*4),POINTER(c_float)),960,buf,len(buf))
  assert n>0
  packets.append(bytes(buf[:n]))
 lib.opus_encoder_destroy(enc)
 return packets
