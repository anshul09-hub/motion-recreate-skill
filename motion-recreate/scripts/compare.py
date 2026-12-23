"""The remake beside the reference, move for move.
python compare.py <project> <mine.mp4> <ref from s> <ref to s> [mine from s] [mine to s]
Writes qa/compare.jpg (12 matched moments: reference on top, mine under it) and qa/side-by-side.mp4 (silent).
Different lengths are matched by share of the move, so a remake on another tempo still lines up."""
import sys, pathlib, subprocess, cv2, numpy as np
proj, mine, a, b, *r = sys.argv[1:]; a, b = float(a), float(b); q = pathlib.Path(proj)/'qa'; q.mkdir(exist_ok=True); ref = pathlib.Path(proj)/'ref/ref.mp4'
c = cv2.VideoCapture(mine); m0 = float(r[0]) if r else 0.; m1 = float(r[1]) if len(r) > 1 else c.get(7)/c.get(5)
def at(v, t, w=430):
    c = cv2.VideoCapture(str(v)); c.set(1, max(0, min(c.get(7)-1, round(t*c.get(5))))); ok, f = c.read(); f = cv2.resize(f, (w, round(f.shape[0]*w/f.shape[1])), interpolation=cv2.INTER_AREA)
    cv2.putText(f, f'{t:.2f}', (6, 20), 0, .55, (0,0,0), 4, cv2.LINE_AA); cv2.putText(f, f'{t:.2f}', (6, 20), 0, .55, (80,255,80), 1, cv2.LINE_AA); return f
rows = []
for k in range(0, 12, 4):
    s = [(i+.5)/12 for i in range(k, k+4)]; rows += [np.hstack([at(ref, a+x*(b-a)) for x in s]), np.hstack([at(mine, m0+x*(m1-m0)) for x in s]), np.full((10, 1720, 3), 255, np.uint8)]
W = min(x.shape[1] for x in rows); cv2.imwrite(str(q/'compare.jpg'), np.vstack([x[:, :W] for x in rows]))
k = (m1-m0)/(b-a)
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', str(a), '-t', str(b-a), '-i', str(ref), '-ss', str(m0), '-t', str(m1-m0), '-i', mine, '-filter_complex',
    f'[0:v]setpts=(PTS-STARTPTS)*{k},fps=60,scale=-2:720[l];[1:v]setpts=PTS-STARTPTS,fps=60,scale=-2:720[m];[l][m]hstack', '-an', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', str(q/'side-by-side.mp4')], check=True)
print(q/'compare.jpg', q/'side-by-side.mp4')
