"""Unpack SOG v2, keeping original vertex order. Base colour is used for previews."""
import hashlib, io, json, sys, zipfile
from pathlib import Path
import numpy as np
from PIL import Image


build = Path('build')
build.mkdir(exist_ok=True)
source = Path(sys.argv[1])
fingerprint = hashlib.sha256(source.read_bytes()).hexdigest()
if fingerprint != '2973ebfdd770545808e360a73c68ff8a819c39a041b91b1ba3a8159f2b2d7963':
    raise ValueError('体育馆场景规则与源文件不匹配')
z = zipfile.ZipFile(source)
meta = json.loads(z.read('meta.json'))
assert meta['version']==2
n = meta['count']
(build/'meta.json').write_text(json.dumps(dict(meta,sha256=fingerprint)))
def img(name):
    with Image.open(io.BytesIO(z.read(name+'.webp'))) as im:
        return np.asarray(im.convert('RGBA')).reshape(-1,4)[:n]
lo,hi = img('means_l'),img('means_u')
x = np.empty((n,3),'f4')
for i,(a,b) in enumerate(zip(meta['means']['mins'],meta['means']['maxs'])):
    v=a+(hi[:,i].astype('f8')*256+lo[:,i])*((b-a)/65535)
    x[:,i]=np.sign(v)*np.expm1(abs(v))
del lo,hi
print(np.percentile(x,[0,1,10,50,90,99,100],axis=0))
np.save(build/'xyz.npy',x)
c=img('sh0');color=np.empty_like(c)
color[:,:3]=np.clip(127.5+np.array(meta['sh0']['codebook'],dtype='f4')[c[:,:3]]*71.935,0,255)
color[:,3]=c[:,3];np.save(build/'rgba.npy',color)
print('centers ready')
scales=np.exp(np.array(meta['scales']['codebook'],dtype='f4')[img('scales')[:,:3]])
np.save(build/'scale.npy',scales);print('scale',np.percentile(scales[::30],[10,50,95,99],axis=0))
q=img('quats');assert q[:,3].min()>=252
np.save(build/'quat.npy',q)
