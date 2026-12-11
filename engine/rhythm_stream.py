import io,struct
def u(n):return n.to_bytes(max(1,(n.bit_length()+7)//8),'big')
def vint(n):
 size=next(i for i in range(1,9) if n<(1<<(7*i))-1)
 return ((1<<(7*size))|n).to_bytes(size,'big')
def e(i,b):return u(i)+vint(len(b))+b
def num(i,n):return e(i,u(n))
def string(i,v):return e(i,v.encode())
def save(path,frames,fps=18,audio=None,*,frame_count,dimensions):
 head=e(0x1A45DFA3,num(0x4286,1)+num(0x42F7,1)+num(0x42F2,4)+num(0x42F3,8)+string(0x4282,'webm')+num(0x4287,2)+num(0x4285,2))
 info=e(0x1549A966,num(0x2AD7B1,1000000)+string(0x4D80,'Bubble Studio')+string(0x5741,'Bubble Studio')+e(0x4489,struct.pack('>d',1000*frame_count/fps)))
 w,h=dimensions
 video=e(0xE0,num(0xB0,w)+num(0xBA,h))
 track=e(0xAE,num(0xD7,1)+num(0x73C5,1)+num(0x83,1)+num(0x23E383,round(1e9/fps))+string(0x86,'V_VP8')+video)
 if audio:
  headopus=b'OpusHead'+struct.pack('<BBHIhB',1,1,312,48000,0,0)
  track+=e(0xAE,num(0xD7,2)+num(0x73C5,2)+num(0x83,2)+string(0x86,'A_OPUS')+e(0x63A2,headopus)+num(0x56AA,6500000)+num(0x56BB,80000000)+e(0xE1,e(0xB5,struct.pack('>d',48000))+num(0x9F,1)))
 tracks=e(0x1654AE6B,track)
 chunks=[]
 def finish_cluster(blocks,second):
  if audio:
   for j,packet in enumerate(audio[second*50:(second+1)*50]):
    blocks.append((j*20,e(0xA3,b'\x82'+struct.pack('>hB',j*20,128)+packet)))
  return e(0x1F43B675,num(0xE7,second*1000)+b''.join(b for _,b in sorted(blocks,key=lambda pair:pair[0])))

 for i,im in enumerate(frames):
  if i%fps==0:
   if i:chunks.append(finish_cluster(blocks,i//fps-1))
   blocks=[]
  b=io.BytesIO();im.save(b,format='WEBP',quality=87)
  riff=b.getvalue(); index=12
  while index<len(riff):
   kind,size=struct.unpack_from('<4sI',riff,index)
   if kind==b'VP8 ':break
   index+=8+size+(size%2)
  assert kind==b'VP8 '
  ms=round(i%fps*1000/fps)
  blocks.append((ms,e(0xA3,b'\x81'+struct.pack('>hB',ms,128)+riff[index+8:index+8+size])))
 chunks.append(finish_cluster(blocks,(frame_count-1)//fps))
 with open(path,'wb') as f:f.write(head+e(0x18538067,info+tracks+b''.join(chunks)))
