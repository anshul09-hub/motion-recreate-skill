"""python mix.py   reads cues.json, writes out/mix.wav at -14 LUFS (YouTube's level).
cues.json: {"music":"<file>","music_from":26.316,"music_db":-3,"dur":9.04,"fade":0.9,"duck":[[from,to,level],...],"cues":[["sub-hit-deep",1.64,-6],["riser-breath",2.5,-14,"end"],...]}
A cue is [file name in the sfx folder, without its ending, or a full path, time of the picture move, loudness dB, "end" if the sound must finish on that time]."""
import json, subprocess, pathlib, numpy as np, soundfile as sf, librosa
SR = 48000; J = json.loads(pathlib.Path('cues.json').read_text(encoding='utf-8')); K = pathlib.Path('sfx'); n = int(J['dur']*SR); fx = np.zeros((2, n)); pathlib.Path('out').mkdir(exist_ok=True)
def load(p, offset=0, duration=None):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(offset)]+(['-t', str(duration)] if duration else [])+['-i', str(p), '-vn', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True)
    if not r.stdout: raise SystemExit(f'cannot read sound: {p} {r.stderr.decode()[-200:]}')
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).T.copy()
m = np.zeros((2, n))
if J.get('music'):
    y = load(J['music'], offset=J.get('music_from', 0), duration=J['dur']+.1)[:, :n]; m[:, :y.shape[1]] = y; m *= 10**(J.get('music_db', -3)/20)
    f = int(J.get('fade', .9)*SR); m[:, -f:] *= np.cos(np.linspace(0, np.pi/2, f)); m[:, :96] *= np.linspace(0, 1, 96)
    for a, b, l in J.get('duck', []): i, j = int(a*SR), int(b*SR); m[:, i:j] *= np.linspace(1, l, j-i)
for name, t, db, *e in J['cues']:
    p = K/f'{name}.wav'; s = load(p if p.exists() else name); s = s/np.abs(s).max()*10**(db/20); i = int(t*SR)-(s.shape[1] if e else 0); j = max(0, -i); i = max(0, i); L = min(n-i, s.shape[1]-j)
    if L > 0: fx[:, i:i+L] += s[:, j:j+L]
sf.write('out/raw.wav', (m+fx).T, SR)
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', 'out/raw.wav', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.84:level=false', '-ar', '48000', 'out/mix.wav'], check=True)
r = subprocess.run(['ffmpeg', '-hide_banner', '-i', 'out/mix.wav', '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr; print([l.strip() for l in r.splitlines() if 'I:' in l or 'Peak:' in l][-2:])
if J.get('music') and J.get('beat'):
    B = J['beat']; o = librosa.onset.onset_detect(y=m.mean(0), sr=SR, units='time'); print('music hits off the beat, ms:', [round(1000*(x-round(x/B*2)/2*B)) for x in o][:24])
