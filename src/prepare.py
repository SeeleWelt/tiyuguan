"""Build the viewer locally from the single SOG model and saved segmentation."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def prepare(rebuild=False, standalone=False):
    os.chdir(ROOT)
    expected = json.loads((ROOT / 'assets/scene/runtime.json').read_text())
    valid = all((ROOT / name).is_file() and
                (ROOT / name).stat().st_size == info['size'] and
                digest(ROOT / name) == info['sha256']
                for name, info in expected.items())
    if not valid or rebuild:
        try:
            import numpy as np
            import scipy
            from PIL import Image
        except ImportError as error:
            raise SystemExit('请先安装生成依赖：python3 -m pip install -r requirements.txt') from error
        source = ROOT / 'assets/source/体育馆.sog'
        meta = json.loads((ROOT / 'assets/scene/objects.json').read_text())
        if not source.is_file() or digest(source) != meta['sha256']:
            raise SystemExit('原始 SOG 不完整，请先运行 git lfs pull')
        build = ROOT / 'build'
        data = ROOT / 'web/data'
        build.mkdir(exist_ok=True)
        data.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / 'assets/scene/objects.json', data / 'objects.json')
        with gzip.open(ROOT / 'assets/scene/labels.u16.gz', 'rb') as compressed:
            with (data / 'labels.u16').open('wb') as labels:
                shutil.copyfileobj(compressed, labels)
        if digest(data / 'labels.u16') != meta['labelsSha256']:
            raise SystemExit('分割标签摘要不符')
        print('正在从 SOG 生成查看器预览，首次启动需要几分钟…', flush=True)
        subprocess.run([sys.executable, 'src/decode.py', str(source)], check=True)
        positions = np.load(build / 'xyz.npy', mmap_mode='r')
        rotation = np.asarray(meta['rotation'], dtype='f4')
        aligned = np.lib.format.open_memmap(build / 'aligned.npy', mode='w+',
                                          dtype='f4', shape=positions.shape)
        for start in range(0, len(positions), 500000):
            rows = slice(start, start + 500000)
            aligned[rows] = np.einsum('ij,kj->ik', positions[rows], rotation)
            aligned[rows] += np.asarray(meta['translation'], dtype='f4')
        aligned.flush()
        del aligned, positions
        subprocess.run([sys.executable, 'src/pack.py', '--web-only'], check=True)
        for name, info in expected.items():
            if digest(ROOT / name) != info['sha256']:
                raise SystemExit('生成资源摘要不符：' + name)
    if standalone:
        subprocess.run([sys.executable, 'src/standalone.py'], check=True)
    print('查看器资源已就绪', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rebuild', action='store_true')
    parser.add_argument('--standalone', action='store_true')
    args = parser.parse_args()
    prepare(args.rebuild, args.standalone)
