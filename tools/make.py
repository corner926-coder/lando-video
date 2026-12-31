import sys,wave,subprocess,math,os
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from piper import PiperVoice
from piper.config import SynthesisConfig
W,H,FPS=1080,1920,30
A='/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf'
B='/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf'
F=lambda p,s:ImageFont.truetype(p,s)
RED,GRN,YEL,WH=(255,72,72),(70,230,140),(255,214,40),(255,255,255)
# usage: make.py spec.json out.mp4 [--sheet sheet.png]
import json,glob
spec=json.load(open(sys.argv[1])); OUT=sys.argv[2]; SHEET=sys.argv[4] if '--sheet' in sys.argv else None
COL=dict(red=RED,green=GRN,yellow=YEL,cyan=(70,200,255),pink=(255,90,190),orange=(255,140,40))
HOT=set(spec.get('hot',[])); STYLE=spec.get('background','storm')
S=[((c['tag'],COL[c['color']],c['title'],[tuple(r) for r in c.get('rows',[])],c.get('strike',False)),[tuple(l) for l in c['lines']]) for c in spec['scenes']]
v=PiperVoice.load(os.environ['VOICE'])
SR=v.config.sample_rate; au=[];words=[];scenes=[];t=0
def trim(x):
    i=np.where(np.abs(x)>.012)[0]; return x[max(0,i[0]-300):i[-1]+900]
for g,ls in S:
    s0=t
    for sp,cap in ls:
        x=trim(np.concatenate([c.audio_float_array for c in v.synthesize(sp,SynthesisConfig(length_scale=.86))]))
        x=x/np.abs(x).max()*.85; d=len(x)/SR; ws=cap.split(); L=[len(w)+2.2 for w in ws]; tt=t
        for w,l in zip(ws,L):
            e=tt+d*l/sum(L); words.append((tt,e,w)); tt=e
        gap=np.zeros(int(SR*.13)); au+= [x,gap]; t+=d+len(gap)/SR
    scenes.append((s0,t,g))
t+=.5; n=int(t*FPS); a=np.concatenate(au+[np.zeros(int(SR*.6))]); 
T=np.arange(len(a))/SR; rng=np.random.default_rng(1); mus=np.zeros(len(a)); b=60/100
for k in range(int(t/b)):
    i=int(k*b*SR); m=min(int(.3*SR),len(a)-i); q=np.arange(m)/SR
    mus[i:i+m]+=np.sin(2*np.pi*(48*q+7*(1-np.exp(-q*30))))*np.exp(-q*11)*.16
for s0,_,_ in scenes[2:]:
    i=int((s0-.15)*SR); m=int(.32*SR); q=np.linspace(0,1,m); z=np.convolve(rng.normal(size=m),np.ones(9)/9,'same'); mus[i:i+m]+=z*np.sin(np.pi*q)**2*.22
a=np.clip(a+mus,-1,1)
w=wave.open('a.wav','wb');w.setparams((1,2,SR,0,'NONE',''));w.writeframes((a*32000).astype('<i2').tobytes());w.close()
# background: storm-edge bands, tinted per scene
yy,xx=np.mgrid[0:H//4,0:W//4].astype(np.float32)
CL=[]
def clipframes():
    # spec['clips']: gameplay files, one per scene in order (cycled), cropped to 9:16 and darkened
    fs=spec.get('clips',[])
    for k,(s0,s1,_) in enumerate(scenes):
        if not fs: CL.append(None); continue
        r=subprocess.run(['ffmpeg','-v','error','-stream_loop','-1','-i',fs[k%len(fs)],'-t',str(s1-s0+1),'-vf','fps=30,scale=540:960:force_original_aspect_ratio=increase,crop=540:960,eq=brightness=-0.24','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE,check=True).stdout
        CL.append(np.frombuffer(r,np.uint8).reshape(-1,960,540,3))
def bg(tm,col):
    i=max(k for k,s in enumerate(scenes) if s[0]<=tm+1e-6)
    if CL and CL[i] is not None:
        c=CL[i]; return Image.fromarray(c[min(len(c)-1,int((tm-scenes[i][0])*30))]).resize((W,H),Image.BICUBIC)
    if STYLE=='grid':
        z=np.maximum(np.cos((xx+tm*9)/8.5),np.cos((yy+tm*14)/8.5)); k=np.clip((z-.86)/.14,0,1)*np.clip(yy/480,.15,1)
        return Image.fromarray((np.array([14,18,34])+k[...,None]*np.array(col)*.4).clip(0,255).astype('uint8')).resize((W,H),Image.BICUBIC)
    if STYLE=='rays':
        z=np.sin(np.arctan2(yy-620,xx-135)*14+tm*.9); k=np.clip(z*3,0,1)*np.clip(np.hypot(xx-135,yy-620)/600,.1,1)
        return Image.fromarray((np.array([24,14,36])+k[...,None]*np.array(col)*.3).clip(0,255).astype('uint8')).resize((W,H),Image.BICUBIC)
    r=np.hypot(xx-135-30*math.sin(tm*.5),yy-560+tm*4)
    z=np.sin(r/15-tm*2.2)+.6*np.sin(r/41+tm*.8+xx/38)
    k=np.clip((z+1.6)/3.2,0,1)**2.2*np.clip(yy/480*.6+.35,0,1)
    base=np.array([17,14,38],np.float32); c=np.array(col,np.float32)*.42
    return Image.fromarray((base+k[...,None]*(c+np.array([22,14,60]))).clip(0,255).astype('uint8')).resize((W,H),Image.BICUBIC)
def ease(x): x=min(max(x,0),1); return 1-(1-x)**3
def fit(txts,p,mx,mw):
    s=mx
    while max(F(p,s).getlength(q) for q in txts)>mw: s-=4
    return s
def arrow(d,x,y,up,c):
    p=[(x,y+58),(x+30,y),(x+60,y+58)] if up else [(x,y),(x+30,y+58),(x+60,y)]
    d.polygon(p,fill=c)
def frame(tm):
    i=max(k for k,s in enumerate(scenes) if s[0]<=tm+1e-6); s0,s1,(tag,c,ti,rows,strike)=scenes[i]
    q=tm-s0; same=i>0 and scenes[i-1][2][2]==ti
    im=bg(tm,c); d=ImageDraw.Draw(im); e=1 if same or i==0 and tm<.01 else ease(q/.28); ox=int((1-e)*-700)
    f=F(B,54); tw=f.getlength(tag); d.rectangle((80+ox,250,80+ox+tw+56,344),fill=c); d.text((108+ox,297),tag,font=f,fill=(17,14,38),anchor='lm')
    sz=fit(ti,A,250,900); y=375
    for l in ti:
        d.text((78+ox,y),l,font=F(A,sz),fill=WH); y+=int(sz*1.16)
    if strike:
        z=ease((q+(9 if same else 0)-.45)/.25)
        if z>0:
            my=375+sz*1.16*len(ti)-sz*.46
            d.rectangle((70,my,70+z*(F(A,sz).getlength(ti[-1])+20),my+16),fill=RED)
    y=max(y+70,890)
    for k,(r,u) in enumerate(rows):
        z=ease((q-.35-k*.32)/.25)
        if z<=0: continue
        x=80+int((1-z)*120); d.line((80,y+92,80+920*z,y+92),fill=(120,112,160),width=3)
        d.text((x,y+40),r,font=F(B,56),fill=WH,anchor='lm'); arrow(d,930,y+10+int((1-z)*30*u),u>0,c); y+=122
    for k,(p,z,wd) in enumerate(words):
        if p<=tm<z+.13 and not(k+1<len(words) and words[k+1][0]<=tm):
            pop=.86+.14*ease((tm-p)/.1); hot=wd in HOT
            d.text((W//2,1470),wd,font=F(A,int(min(170,fit([wd],A,170,900))*pop)),fill=YEL if hot else WH,anchor='mm',stroke_width=12,stroke_fill=(10,8,24))
    return im
clipframes()
if SHEET:
    ims=[frame(s1-.25).resize((360,640)) for _,s1,_ in scenes]; q=Image.new('RGB',(360*len(ims),640))
    for k,m in enumerate(ims): q.paste(m,(360*k,0))
    q.save(SHEET); print('sheet',round(t,1),'s'); sys.exit()
p=subprocess.Popen(f'ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s {W}x{H} -r {FPS} -i - -i a.wav -af aresample=48000,loudnorm=I=-14:TP=-1.5 -c:v libx264 -crf 18 -preset veryfast -pix_fmt yuv420p -c:a aac -b:a 160k -ar 48000 -shortest -movflags +faststart tmp.mp4'.split(),stdin=subprocess.PIPE)
for k in range(n): p.stdin.write(frame(k/FPS).tobytes())
p.stdin.close(); assert p.wait()==0; os.rename('tmp.mp4',OUT); print('ok',t)
