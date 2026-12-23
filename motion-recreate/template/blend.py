"""Average the shutter samples of each frame in linear light, add a breath of grain, encode. node render.mjs seq ... | python blend.py out.mp4 fps start"""
import sys,struct,subprocess,cv2,numpy as np
out,fps,start=sys.argv[1],sys.argv[2],int(sys.argv[3]); I=sys.stdin.buffer; p=None; lut=((np.arange(256)/255.)**2.2).astype(np.float32); f=start; acc=None; c=0
inv=(np.clip(np.linspace(0,1,65536),0,1)**(1/2.2)*255).astype(np.float32)
while True:
    h=I.read(8)
    if len(h)<8: break
    k,n=struct.unpack('<II',h); im=cv2.imdecode(np.frombuffer(I.read(n),np.uint8),1); L=cv2.LUT(im,lut); acc=L if acc is None else cv2.add(acc,L); c+=1
    if c<k: continue
    v=inv[(acc*(65535./k)).astype(np.uint16)]; H,W=v.shape[:2]; r=np.random.default_rng(f); g=cv2.resize(r.standard_normal((H//2,W//2)).astype(np.float32),(W,H),interpolation=cv2.INTER_LINEAR)*1.5+r.random((H,W),dtype=np.float32)-.5
    fr=np.clip(v+g[...,None]+.5,0,255).astype(np.uint8)
    if p is None: p=subprocess.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',fps,'-i','-','-c:v','libx264','-preset','veryfast','-crf','12','-vf','scale=out_color_matrix=bt709','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',out],stdin=subprocess.PIPE)
    p.stdin.write(fr.tobytes()); acc=None; c=0; f+=1
p.stdin.close(); p.wait(); print(out,f-start)
