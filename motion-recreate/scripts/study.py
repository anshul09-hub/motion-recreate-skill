"""Get a reference and lay it out so it can be read frame by frame.
  python study.py get  <link or file> <project>            -> <project>/ref/ref.mp4 + overview sheets + DNA.md
  python study.py zoom <project> <from s> <to s> [cols]    -> every frame of that stretch, time-stamped
  python study.py still <project> <t> [t ...]              -> full-size frames
  python study.py beats <project>                          -> tempo, beat length, and how far each cut sits from the beat"""
import sys, json, subprocess, pathlib, shutil
import cv2, numpy as np
HERE = pathlib.Path(__file__).parent

def sheet(ims, cols, out):
    while len(ims) % cols: ims.append(np.zeros_like(ims[0]))
    cv2.imwrite(str(out), np.vstack([np.hstack(ims[k:k+cols]) for k in range(0, len(ims), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 88])

def grab(v, a, b, step, w):
    """Frames from a to b (seconds), one every `step` frames, stamped with their real time."""
    c = cv2.VideoCapture(str(v)); fps = c.get(5); i = int(round(a*fps)); c.set(1, i); out = []
    while i/fps < b:
        ok, f = c.read()
        if not ok: break
        if (i-int(round(a*fps))) % step == 0:
            h = round(f.shape[0]*w/f.shape[1]); f = cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA)
            cv2.putText(f, f'{i/fps:.2f}', (7, 22), 0, .6, (0,0,0), 4, cv2.LINE_AA); cv2.putText(f, f'{i/fps:.2f}', (7, 22), 0, .6, (80,255,80), 1, cv2.LINE_AA); out.append(f)
        i += 1
    return out

def get(src, proj):
    d = pathlib.Path(proj)/'ref'; d.mkdir(parents=True, exist_ok=True); ref = d/'ref.mp4'
    if src.startswith('http'):
        subprocess.run(['yt-dlp', '--js-runtimes', 'node', '-f', 'bv*[height<=1080]+ba/b[height<=1080]/b', '--merge-output-format', 'mp4', '--recode-video', 'mp4', '--write-info-json', '-o', str(d/'ref.%(ext)s'), src], check=True)
    elif pathlib.Path(src).suffix.lower() == '.mp4': shutil.copy(src, ref)
    else: subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', src, '-c:v', 'libx264', '-crf', '14', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '256k', str(ref)], check=True)
    c = cv2.VideoCapture(str(ref)); fps, n = c.get(5), c.get(7); dur = n/fps; W, H = c.get(3), c.get(4)
    w, cols, rows = (420, 6, 6) if W > H else (270, 9, 4)
    f = grab(ref, 0, dur, max(1, round(fps/2)), w); per = cols*rows
    for k in range(0, len(f), per): sheet(f[k:k+per], cols, d/f'overview-{k//per+1}.jpg')
    print(f'{W:.0f}x{H:.0f} {fps:.3f} fps {dur:.2f} s, {-(-len(f)//per)} overview sheet(s) in {d}')
    subprocess.run([sys.executable, str(HERE/'extract.py'), str(ref), str(d)], check=True); beats(proj)

def zoom(proj, a, b, cols=0):
    v = pathlib.Path(proj)/'ref/ref.mp4'; c = cv2.VideoCapture(str(v)); wide = c.get(3) > c.get(4); step = 2 if c.get(5) > 45 else 1
    f = grab(v, a, b, step, 480 if wide else 270); cols = cols or (5 if wide else 9); per = cols*(7 if wide else 4)
    for k in range(0, len(f), per):
        o = v.parent/f'zoom-{a:.2f}-{b:.2f}-{k//per+1}.jpg'; sheet(f[k:k+per], cols, o); print(o)

def still(proj, ts):
    v = pathlib.Path(proj)/'ref/ref.mp4'
    for t in ts:
        o = v.parent/f'still-{t:.2f}.png'; subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', str(t), '-i', str(v), '-frames:v', '1', str(o)], check=True); print(o)

def beats(proj):
    import librosa
    d = pathlib.Path(proj)/'ref'
    sr = 22050; r = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(d/'ref.mp4'), '-vn', '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'], capture_output=True)
    y = np.frombuffer(r.stdout, np.float32)
    if not len(y): print('no sound track in this reference: set your own tempo', r.stderr.decode()[-200:]); return
    if np.abs(y).max() < 1e-3: print('silent reference: set your own tempo'); return
    o = librosa.onset.onset_strength(y=y, sr=sr, hop_length=128); o = np.minimum(o/np.percentile(o, 99), 1); hz = sr/128; T = len(o)/hz
    # one steady grid over the whole piece: the beat length and start whose lines land on the most sound
    def fit(B):
        k = np.arange(int(T/B)-1); ph = np.arange(0, B, .008); s = o[np.minimum(((ph[:, None]+k*B)*hz).round().astype(int), len(o)-1)].mean(1); return s.max(), ph[s.argmax()]
    Bs = np.arange(.33, .80, .0004); sc = [fit(B) for B in Bs]; i = int(np.argmax([s for s, _ in sc])); B, p = float(Bs[i]), float(sc[i][1])
    if B > .667: B /= 2  # half-speed reading of a fast track
    cuts = json.loads((d/'dna.json').read_text())['cuts']; h = B/2; off = [round(1000*float((c-p+h/2) % h-h/2)) for c in cuts]
    r = {'bpm': round(60/B, 1), 'beat_s': round(B, 4), 'first_beat': round(p, 3), 'grid_strength': round(float(sc[i][0]/o.mean()), 1), 'cut_ms_from_nearest_half_beat': off,
         'cuts_within_50ms': f'{sum(abs(x) <= 50 for x in off)}/{len(off)}', 'chance_alone': round(min(1, .1/h), 2)}
    (d/'beats.json').write_text(json.dumps(r, indent=1)); print(json.dumps(r))

if __name__ == '__main__':
    m, *a = sys.argv[1:] or ['help']
    if m == 'get': get(a[0], a[1])
    elif m == 'zoom': zoom(a[0], float(a[1]), float(a[2]), int(a[3]) if len(a) > 3 else 0)
    elif m == 'still': still(a[0], [float(x) for x in a[1:]])
    elif m == 'beats': beats(a[0])
    else: print(__doc__)
