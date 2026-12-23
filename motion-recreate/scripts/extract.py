"""Measure how a video MOVES: cuts, camera, moving pieces, speed curves, rhythm against the sound.
Usage: python extract.py <video> <outdir> [--start s] [--end s]
Writes <outdir>/dna.json (everything) and <outdir>/DNA.md (the readable version). Never copies any picture."""
import sys, json, argparse, subprocess, pathlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np, cv2
from scipy.optimize import least_squares, linear_sum_assignment

W = 960  # analysis width; positions are stored 0..1 so the output is size-free

def probe(p):
    r = json.loads(subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries',
        'stream=width,height,avg_frame_rate','-show_entries','format=duration','-of','json',p],capture_output=True,text=True).stdout)
    s = r['streams'][0]; a, b = s['avg_frame_rate'].split('/')
    return s['width'], s['height'], float(a)/float(b), float(r['format']['duration'])

def frames(p, h, start, end, fps):
    cmd = ['ffmpeg','-v','error']+(['-ss',str(start)] if start else [])+['-i',p]+(['-t',str(end-start)] if end else [])
    cmd += ['-vf',f'fps={fps},scale={W}:{h}','-f','rawvideo','-pix_fmt','bgr24','-']
    pr = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = W*h*3; out = []
    while True:
        b = pr.stdout.read(n)
        if len(b) < n: break
        out.append(np.frombuffer(b, np.uint8).reshape(h, W, 3))
    return out

# ---------- cuts ----------
def find_cuts(F):
    small = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2HSV), (48, 27)).astype(np.int16) for f in F]
    d = np.array([0]+[np.abs(small[i]-small[i-1]).mean() for i in range(1, len(F))])
    cuts = []
    for i in range(1, len(F)):
        near = np.r_[d[max(1, i-6):i], d[i+1:i+7]]
        base = np.median(near) if len(near) else 0
        # a cut is one loud frame among quiet ones; fast motion is loud on both sides
        if d[i] > 9 and d[i] > 3.0*base+3 and (not cuts or i-cuts[-1] > 2): cuts.append(i)
    return cuts, d

# ---------- one shot: camera + pieces ----------
def backdrop(f):
    b = np.concatenate([f[:6].reshape(-1,3), f[-6:].reshape(-1,3), f[:, :6].reshape(-1,3), f[:, -6:].reshape(-1,3)])
    m = np.median(b, 0); return m, float(np.mean(np.abs(b-m).max(1) < 26))

def edge(p, val):
    """Where a profile crosses half brightness, between pixels, from both ends."""
    k = val/2; on = np.flatnonzero(p >= k)
    if not len(on): return 0.0, float(len(p))
    a, b = on[0], on[-1]
    l = a-(p[a]-k)/(p[a]-p[a-1]) if a > 0 and p[a] > p[a-1] else float(a)
    r = b+(p[b]-k)/(p[b]-p[b+1]) if b < len(p)-1 and p[b] > p[b+1] else float(b)
    return float(l)+.5, float(r)+.5

def shot_job(a):
    S, i0, fps = a
    cv2.setNumThreads(1); G = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA) for f in S]
    h, w = G[0].shape
    cam, moving = [[0,0,1,0]], [0.0]
    for k in range(1, len(S)):
        dx = dy = r = 0.0; s = 1.0
        p = cv2.goodFeaturesToTrack(G[k-1], 260, 0.01, 7)
        if p is not None and len(p) >= 12:
            q, st, _ = cv2.calcOpticalFlowPyrLK(G[k-1], G[k], p, None, winSize=(21,21), maxLevel=3)
            ok = st.ravel() == 1; a_, b_ = p[ok][:,0], q[ok][:,0]
            if len(a_) >= 10:
                M, inl = cv2.estimateAffinePartial2D(a_, b_, ransacReprojThreshold=1.2)
                # the camera only counts when most of the picture agrees and it is spread over the frame
                if M is not None and inl.mean() > .55 and np.ptp(a_[inl.ravel()==1][:,0]) > .45*w and np.ptp(a_[inl.ravel()==1][:,1]) > .4*h:
                    s = float(np.hypot(M[0,0], M[1,0])); r = float(np.degrees(np.arctan2(M[1,0], M[0,0])))
                    c = M @ np.array([w/2, h/2, 1]); dx, dy = (c[0]-w/2)/w, (c[1]-h/2)/h
        cam.append([dx, dy, s, r]); moving.append(float((cv2.absdiff(G[k], G[k-1]) > 14).mean()))
    c = np.array(cam); h, w = S[0].shape[:2]
    camera = {'x': np.cumsum(c[:,0]).round(4).tolist(), 'y': np.cumsum(c[:,1]).round(4).tolist(),
              'zoom': np.cumprod(c[:,2]).round(4).tolist(), 'rot': np.cumsum(c[:,3]).round(2).tolist()}
    # pieces: whatever stands apart from a flat backdrop, followed frame to frame
    flat = np.mean([backdrop(f)[1] for f in S[::max(1, len(S)//8)]]); tracks, live = [], []
    if flat > .7:
        ker = cv2.getStructuringElement(cv2.MORPH_RECT, (max(3, w//40)|1, 5))
        for k, f in enumerate(S):
            bg, _ = backdrop(f)
            df = np.abs(f.astype(np.int16)-bg).max(2).astype(np.uint8); m = (df > 28).astype(np.uint8)
            n, lab, st, ce = cv2.connectedComponentsWithStats(cv2.morphologyEx(m, cv2.MORPH_CLOSE, ker))
            bx = []
            for j in range(1, n):
                x, y, bw, bh, ar = st[j]
                if ar < w*h*.0006 or (bw > .97*w and bh > .97*h): continue
                own = lab[y:y+bh, x:x+bw] == j; val = float(np.median(df[y:y+bh, x:x+bw][own])); px = m[y:y+bh, x:x+bw]
                x0, x1, y0, y1 = max(0, x-3), min(w, x+bw+3), max(0, y-3), min(h, y+bh+3); q = df[y0:y1, x0:x1].astype(np.float32)
                l, r = edge(np.percentile(q, 97, axis=0), val); t_, b_ = edge(np.percentile(q, 97, axis=1), val)
                l, r, t_, b_ = l+x0, r+x0, t_+y0, b_+y0
                bx.append(((l+r)/2/w, (t_+b_)/2/h, (r-l)/w, (b_-t_)/h, val/255, float(px.mean())))
            bx = sorted(bx, key=lambda b: -b[2]*b[3])[:14]
            if live and bx:
                cost = np.array([[abs(t['b'][-1][0]-b[0])+abs(t['b'][-1][1]-b[1])+.6*(abs(t['b'][-1][2]-b[2])+abs(t['b'][-1][3]-b[3])) for b in bx] for t in live])
                R, C = linear_sum_assignment(cost); used = set()
                for r_, c_ in zip(R, C):
                    if cost[r_, c_] < .22: live[r_]['b'].append(bx[c_]); live[r_]['f'].append(k); used.add(c_)
                bx = [b for j, b in enumerate(bx) if j not in used]
            for b in bx:
                t = {'b': [b], 'f': [k]}; tracks.append(t); live.append(t)
            live = [t for t in live if k-t['f'][-1] <= 2]
    pieces = []
    for t in tracks:
        if len(t['f']) < max(4, fps*.12): continue
        b = np.array(t['b']); pieces.append({'from': i0+t['f'][0], 'frames': [i0+x for x in t['f']],
            'x': b[:,0].round(4).tolist(), 'y': b[:,1].round(4).tolist(), 'w': b[:,2].round(4).tolist(),
            'h': b[:,3].round(4).tolist(), 'light': b[:,4].round(3).tolist(), 'solid': round(float(np.median(b[:,5])), 2)})
    ms = []
    for key, eps in (('zoom', .0016), ('x', .0012), ('y', .0012), ('rot', .06)):
        for m in moves_of(camera[key], fps, eps, 'camera '+key): m['at'] += i0; ms.append(m)
    for pi, p in enumerate(pieces):
        for key, eps in (('x', .0014), ('y', .0014), ('w', .002), ('h', .002)):
            for m in moves_of(p[key], fps, eps, {'x':'slide x','y':'slide y','w':'width','h':'height'}[key]):
                m['at'] += p['from']; m['piece'] = pi; ms.append(m)
    return {'moves': ms, 'start': i0, 'end': i0+len(S), 'flat': round(float(flat), 2), 'camera': camera, 'moving': np.round(moving, 4).tolist(), 'pieces': pieces}

# ---------- curves ----------
def bez(t, x1, y1, x2, y2):
    u = np.linspace(0, 1, 160); x = 3*(1-u)**2*u*x1+3*(1-u)*u*u*x2+u**3; y = 3*(1-u)**2*u*y1+3*(1-u)*u*u*y2+u**3
    return np.interp(t, x, y)

def fit_curve(p):
    """p = progress 0..1 on evenly spaced frames. Returns cubic-bezier + error."""
    t = np.linspace(0, 1, len(p)); best = None
    for g in ([.25,.1,.25,1], [.7,0,.3,1], [.1,.9,.2,1], [.6,0,.9,.3], [.3,1.4,.6,1]):
        r = least_squares(lambda q: bez(t, *q)-p, g, bounds=([0,-1,0,-1],[1,2.5,1,2.5]))
        if best is None or r.cost < best.cost: best = r
    e = float(np.sqrt(np.mean(best.fun**2))); return [round(float(v), 2) for v in best.x], round(e, 3)

def name_curve(p):
    t = np.linspace(0, 1, len(p)); over = float(max(0, p.max()-1)); mid = float(np.interp(.5, t, p))
    v = np.abs(np.diff(p)); pk = (int(v.argmax())+.5)/len(v)
    kind = 'overshoot' if over > .04 else 'even speed' if abs(mid-.5) < .06 and v.max() < 1.6*v.mean() else \
        'fast in, soft stop' if mid > .62 else 'slow build, hard exit' if mid < .38 else 'slow-fast-slow'
    return kind, round(over, 3), round(float(pk), 2)

def moves_of(v, fps, eps, what):
    """Split one value over time into its moves (still -> moving -> still)."""
    v = np.asarray(v, float)
    if len(v) < 5: return []
    s = np.convolve(np.pad(v, 1, 'edge'), [.25,.5,.25], 'valid'); sp = np.abs(np.diff(s)); on = sp > max(eps*.25, .008*sp.max())
    out, i = [], 0
    while i < len(on):
        if not on[i]: i += 1; continue
        j = i
        while j+1 < len(on) and (on[j+1] or (j+2 < len(on) and on[j+2])): j += 1
        a, b = i, j+1; seg = v[a:b+1]; d = seg[-1]-seg[0]
        if b-a >= 3 and abs(d) > eps*6:
            p = (seg-seg[0])/d; c, e = fit_curve(p); k, o, pk = name_curve(p)
            out.append({'what': what, 'at': a, 'len': b-a, 'by': round(float(d), 3), 'curve': c, 'err': e, 'kind': k, 'overshoot': o, 'peak': pk})
        i = b+1
    return out

# ---------- sound ----------
def onsets(p, start, end):
    cmd = ['ffmpeg','-v','error']+(['-ss',str(start)] if start else [])+['-i',p]+(['-t',str(end-start)] if end else [])+['-ac','1','-ar','22050','-f','f32le','-']
    x = np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, np.float32)
    if len(x) < 22050 or np.abs(x).max() < 1e-3: return None, None
    H = 220; n = (len(x)-1024)//H; win = np.hanning(1024)
    S = np.log1p(20*np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, 1024)[::H][:n]*win, axis=1)))
    fl = np.maximum(0, np.diff(S, axis=0)).sum(1); fl = fl/(fl.max()+1e-9)
    loc = np.convolve(fl, np.ones(43)/43, 'same'); pk = [i for i in range(2, len(fl)-2) if fl[i] == fl[i-2:i+3].max() and fl[i] > loc[i]*1.6+.04]
    ac = np.correlate(fl-fl.mean(), fl-fl.mean(), 'full')[len(fl)-1:]; lo, hi = int(60/180*22050/H), int(60/80*22050/H)
    bpm = 60*22050/H/(lo+int(ac[lo:hi].argmax())) if len(ac) > hi else None
    return [round((i+1)*H/22050+512/22050, 3) for i in pk], bpm and round(bpm, 1)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('out'); ap.add_argument('--start', type=float, default=0); ap.add_argument('--end', type=float)
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    w, h, fps, dur = probe(a.video); fps = min(fps, 60); H = round(W*h/w/2)*2
    F = frames(a.video, H, a.start, a.end, fps); cuts, diff = find_cuts(F); edges = [0]+cuts+[len(F)]
    jobs = [(F[x:y], x, fps) for x, y in zip(edges, edges[1:]) if y > x]
    order = sorted(range(len(jobs)), key=lambda k: -len(jobs[k][0]))
    with ProcessPoolExecutor(8) as ex: done = dict(zip(order, ex.map(shot_job, [jobs[k] for k in order])))
    shots = [done[k] for k in range(len(jobs))]
    ons, bpm = onsets(a.video, a.start, a.end)
    allm = []
    for n, s in enumerate(shots):
        ms = s['moves']
        for m in ms: m['shot'] = n; m['sec'] = round(m['len']/fps, 3); m['t'] = round(m['at']/fps, 3)
        s['moves'] = sorted(ms, key=lambda m: m['at']); allm += s['moves']
    def near(ts):
        if not ons or not len(ts): return None
        o = np.array(ons); return round(float(np.mean([np.abs(o-t).min() <= .05 for t in ts])), 2)
    # what random timing would score against the same sound, so "on the beat" means something
    T = len(F)/fps; rnd = near(np.random.default_rng(0).uniform(0, T, 2000)) if ons else None
    good = [m for m in allm if m['err'] < .08]; secs = np.array([m['sec'] for m in good]) if good else np.array([0])
    kinds = {}; [kinds.__setitem__(m['kind'], kinds.get(m['kind'], 0)+1) for m in good]
    mv = np.concatenate([s['moving'] for s in shots])
    still = float((mv < .004).mean()); sl = np.diff(edges)/fps
    stats = {'seconds': round(T, 2), 'fps': round(fps, 3), 'size': [w, h], 'shots': len(shots), 'shot_len': {'shortest': round(float(sl.min()), 2), 'middle': round(float(np.median(sl)), 2), 'longest': round(float(sl.max()), 2)},
        'moves': len(good), 'move_len': {q: round(float(np.percentile(secs, v)), 2) for q, v in (('short', 10), ('middle', 50), ('long', 90))}, 'kinds': kinds, 'still_share': round(still, 2),
        'bpm_guess': bpm, 'cuts_on_sound': near([c/fps for c in cuts]), 'moves_start_on_sound': near([m['t'] for m in good]), 'random_on_sound': rnd}
    dna = {'source': pathlib.Path(a.video).name, 'stats': stats, 'cuts': [round(c/fps, 3) for c in cuts], 'energy': mv.round(4).tolist(), 'onsets': ons, 'shots': shots}
    (out/'dna.json').write_text(json.dumps(dna))
    L = [f"# Motion DNA of {dna['source']}", '', 'Measured from the frames. No picture, colour or word of the source is in here.', '', '```json', json.dumps(stats, indent=1), '```', '', '## Shot by shot', '']
    for n, s in enumerate(shots):
        g = sorted([m for m in s['moves'] if m['err'] < .08], key=lambda m: -abs(m['by']))[:6]; g.sort(key=lambda m: m['at'])
        L.append(f"**{n+1}. {s['start']/fps:.2f}-{s['end']/fps:.2f}s** ({(s['end']-s['start'])/fps:.2f}s, {len(s['pieces'])} pieces)")
        for m in g: L.append(f"- {m['t']:.2f}s {m['what']} {m['by']:+.2f} over {m['sec']:.2f}s, {m['kind']}, cubic-bezier({', '.join(map(str, m['curve']))}), fit error {m['err']}")
        if not g: L.append('- nothing measured cleanly here (too short, or a busy picture): look at the frames')
        L.append('')
    (out/'DNA.md').write_text('\n'.join(L), encoding='utf-8'); print(json.dumps(stats, indent=1))

if __name__ == '__main__': main()
