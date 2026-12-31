"""Render the four demo shots, or a camera JSON exported by the viewer."""
import argparse
import json
import subprocess
from pathlib import Path
import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument('trajectory', nargs='?', type=Path)
parser.add_argument('--preview', action='store_true')
parser.add_argument('--output', type=Path)
args = parser.parse_args()
shots = ([json.loads(args.trajectory.read_text())] if args.trajectory
         else json.loads(Path('web/shots.json').read_text()))
output = args.output or Path('自定义运镜.mp4' if args.trajectory else '体育馆运镜示例.mp4')
if output.exists() and not args.preview:
    raise SystemExit('输出已存在，请通过 --output 指定新文件名')
w,h,fps = (640,360,1) if args.preview else (1920,1080,24)
frames = []
for shot in shots:
    keys = np.asarray(shot['keys'],dtype=float)
    seconds = float(shot['seconds'])
    if (keys.ndim!=2 or keys.shape[1]!=6 or not 2<=len(keys)<=500 or
        not np.isfinite(keys).all() or (keys[:,5]<1).any() or not 1<=seconds<=180):
        raise ValueError('请检查轨迹参数')
    steps = 3 if args.preview else round(seconds*fps)
    for t in np.linspace(0,1,steps):
        t = .45*t+.55*t*t*(3-2*t)
        if shot.get('interpolation','quadratic')=='quadratic' and len(keys)==3:
            a,b,c = keys
            q = (1-t)**2*a+2*t*(1-t)*b+t*t*c
        else:
            u = t*(len(keys)-1)
            i = min(int(u),len(keys)-2)
            q = keys[i]+(keys[i+1]-keys[i])*(u-i)
        frames.append(' '.join(str(round(x,6)) for x in q))
Path('build/frames').write_text(chr(10).join(frames)+chr(10))
cmd = ['ffmpeg','-loglevel','error','-y' if args.preview else '-n','-f','rawvideo',
       '-pix_fmt','rgb24','-s',f'{w}x{h}','-r',str(fps),'-i','-']
if args.preview:
    cmd += ['-vf',f'tile=3x{len(shots)}','build/story.jpg']
else:
    cmd += ['-vcodec','libx264','-crf','16','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(output)]
with open('build/frames') as data:
    render = subprocess.Popen(['build/film',str(w),str(h),str(6200000 if args.preview else 10500000)],
                              stdin=data,stdout=subprocess.PIPE)
    subprocess.run(cmd,stdin=render.stdout,check=True)
    if render.wait():
        raise RuntimeError('三维渲染失败')
