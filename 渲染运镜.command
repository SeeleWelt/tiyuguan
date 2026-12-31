#!/bin/zsh
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ ! -f build/film.bin ]]; then
  echo '请先按 README.md 生成场景数据。'
  exit 1
fi
if [[ ! -x build/film || src/film.cpp -nt build/film ]]; then
  clang++ -std=c++17 -O3 -ffast-math src/film.cpp -o build/film
fi
trajectory="${1:-}"
if [[ -z "$trajectory" ]]; then
  trajectory=$(osascript -e 'POSIX path of (choose file with prompt "选择网页导出的体育馆运镜 JSON")')
fi
output="体育馆运镜-$(date +%Y%m%d-%H%M%S).mp4"
python3 src/movie.py "$trajectory" --output "$output"
echo "已生成 $output"
