"""Progressive gaussian buffers. Two principal tangent vectors retain the SOG surface anisotropy."""
import argparse, json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

parser=argparse.ArgumentParser()
parser.add_argument('--web-only',action='store_true',help='Only generate the three web tiers; skip the full film buffer')
args=parser.parse_args()
src=Path('build');out=Path('web/data');info=json.loads((out/'objects.json').read_text())
pos,rgba,sc,q=[np.load(src/(key+'.npy'),mmap_mode='r') for key in ['aligned','rgba','scale','quat']]
labels=np.fromfile(out/'labels.u16','<u2');rot=np.array(info['rotation'])
assert len(pos)==len(labels)==info['count']
n=len(pos)
# Exponential race with a bounded importance term keeps small detail in each tier.
rng=np.random.default_rng(128)
alpha=rgba[:,3]/np.float32(255)
r=np.sqrt(np.minimum(sc[:,0],2)*np.minimum(sc[:,1],2))
importance=alpha**.95*np.minimum(1,(r/.38)**1.32)+.001
key=rng.exponential(size=n).astype('f4')/importance
idx=np.arange(n,dtype='u4');cuts=[900000,2800000,6200000];idx=idx[np.argpartition(key,cuts)]
np.save(src/'lod-index.npy',idx[:cuts[-1]])
# web records are also readable in the native film renderer
full=None if args.web_only else open(src/'film.bin','wb')
for lo,hi in zip([0]+cuts,cuts+[n]):
    if args.web_only and hi==n:break
    web=(out/f'{hi}.bin').open('wb') if hi!=n else None
    for a in range(lo,hi,200000):
        ii=idx[a:min(hi,a+200000)];quat=q[ii];v=(quat[:,:3]/255.-.5)*np.sqrt(2)
        mode=quat[:,3].astype(int)-252;d=np.sqrt(np.maximum(0,1-np.sum(v*v,axis=1)))
        wxyz=np.column_stack([d,v]);col=np.arange(4)[None,:];wxyz=np.where(col==mode[:,None],d[:,None],np.take_along_axis(wxyz,np.where(col<mode[:,None],col+1,col),1))
        R=rot@Rotation.from_quat(wxyz[:,[1,2,3,0]]).as_matrix()
        sizes=sc[ii];axis=np.argsort(-sizes,axis=1)[:,:2];basis=np.take_along_axis(R.transpose(0,2,1),axis[:,:,None],axis=1)
        vectors=basis*np.minimum(np.take_along_axis(sizes,axis,axis=1)[:,:,None],3.0)
        buf=np.empty((len(ii),8),'<f4');buf[:,:3]=pos[ii];buf[:,3]=labels[ii]
        buf.view('<f2')[:,8:14]=vectors.reshape(-1,6);buf.view('u1')[:,28:]=rgba[ii]
        if full:buf.tofile(full)
        if web:buf.tofile(web)
    if web:web.close()
    print(hi,flush=True)
if full:full.close()
