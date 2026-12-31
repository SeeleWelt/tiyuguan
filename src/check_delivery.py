"""Verify the SOG, robot model and compressed segmentation in a clone."""
import hashlib
import json
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'assets/manifest.json').read_text())
    problems = []
    total = 0
    for item in manifest['files']:
        path = root / item['path']
        if not path.is_file():
            problems.append(f"缺少 {item['path']}")
            continue
        if path.stat().st_size != item['size']:
            problems.append(f"文件大小不符 {item['path']}，请先运行 git lfs pull")
            continue
        digest = hashlib.sha256()
        with path.open('rb') as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b''):
                digest.update(chunk)
        if digest.hexdigest() != item['sha256']:
            problems.append(f"SHA-256 不符 {item['path']}")
        total += item['size']
    if problems:
        print('交付资源校验失败', file=sys.stderr)
        print('\n'.join(problems), file=sys.stderr)
        return 1
    print(f"交付资源校验通过，共 {len(manifest['files'])} 个文件，{total:,} 字节")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
