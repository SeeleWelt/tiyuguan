"""Check every label, web tier and exported coordinate against the decoded scene."""
import hashlib
import json
from pathlib import Path
import numpy as np

folder = Path('web/data')
meta = json.loads((folder/'objects.json').read_text())
labels = np.fromfile(folder/'labels.u16', '<u2')
assert len(labels) == meta['count'] == 25682138
assert hashlib.sha256(labels).hexdigest() == meta['labelsSha256']
assert json.loads(Path('build/meta.json').read_text())['sha256']==meta['sha256']
counts = np.bincount(labels)
assert set(np.flatnonzero(counts)) == {o['id'] for o in meta['objects']}
for o in meta['objects']:
    assert counts[o['id']] == o['count'] and np.all(np.subtract(o['hi'],o['lo'])>0)
indices = np.load('build/lod-index.npy')
assert len(np.unique(indices)) == len(indices) == 6200000
positions = np.load('build/aligned.npy',mmap_mode='r')
rgba = np.load('build/rgba.npy',mmap_mode='r')
for start,end in [(0,900000),(900000,2800000),(2800000,6200000)]:
    data=np.fromfile(folder/f'{end}.bin','<f4').reshape(-1,8)
    index=indices[start:end]
    assert np.array_equal(data[:,:3],positions[index])
    assert np.array_equal(data[:,3],labels[index])
    assert np.array_equal(data.view('u1')[:,28:],rgba[index])
    assert np.isfinite(data.view('<f2')[:,8:14]).all()
    missing=set(np.unique(labels))-set(np.unique(labels[indices[:end]]))
    print(end,'missing objects',missing)
    assert not missing
print('Total',len(labels),'assigned',len(labels)-counts[136],'pending',counts[136])
