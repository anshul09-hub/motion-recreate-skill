"""python render.py <name> [scale 1] [fps 30]     draft: 1 30   final: 2 60 (a 1920x1080 page at scale 2 = true 4K)
Renders in chunks, four at a time, joins them, adds out/mix.wav if it exists, and refuses to call it done if the size or length is wrong."""
import sys, json, subprocess, pathlib
from concurrent.futures import ThreadPoolExecutor
name = sys.argv[1]; scale = sys.argv[2] if len(sys.argv) > 2 else '1'; fps = sys.argv[3] if len(sys.argv) > 3 else '30'
info = json.loads(subprocess.run(['node', 'render.mjs', 'info', '1'], capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1])
N = round(info['dur']*float(fps)); C = max(4, min(16, N//24)); P = pathlib.Path('out/parts'); P.mkdir(parents=True, exist_ok=True)
def part(k):
    a, b = N*k//C, N*(k+1)//C; f = P/f'{name}-{k:02d}.mp4'
    r = subprocess.Popen(['node', 'render.mjs', 'seq', scale, fps, str(a), str(b)], stdout=subprocess.PIPE)
    subprocess.run([sys.executable, 'blend.py', str(f), fps, str(a)], stdin=r.stdout, check=True, stdout=subprocess.DEVNULL); r.stdout.close()
    if r.wait(): raise SystemExit(f'part {k} failed')
    print(f'part {k+1}/{C}', flush=True); return f
with ThreadPoolExecutor(4) as ex: parts = list(ex.map(part, range(C)))
(P/f'{name}.txt').write_text(''.join(f"file '{p.name}'\n" for p in parts)); out = pathlib.Path(f'out/{name}.mp4'); snd = pathlib.Path('out/mix.wav')
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(P/f'{name}.txt')]+(['-i', str(snd), '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '320k'] if snd.exists() else [])+['-c:v', 'copy', '-movflags', '+faststart', str(out)], check=True)
s = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,nb_read_packets', '-of', 'json', str(out)], capture_output=True, text=True).stdout)['streams'][0]
want = [round(info['size'][0]*float(scale)), round(info['size'][1]*float(scale)), N]; got = [s['width'], s['height'], int(s['nb_read_packets'])]
print(out, got, 'sound' if snd.exists() else 'silent'); sys.exit(0 if got == want else f'WRONG: wanted {want}')
