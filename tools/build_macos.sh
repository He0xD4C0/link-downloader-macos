#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")/.."
if [[ $(uname -sm) != 'Darwin arm64' ]]; then
    echo '请在 Apple 芯片的 Mac 上运行这个构建脚本。' >&2
    exit 1
fi

# LINKDOWNLOADER_MEDIA_DIR（包含 ffmpeg、ffprobe、deno）现在是可选的：
# - 设置时：必须包含可执行 ffmpeg、ffprobe；deno 存在则一并内置，缺失只提示（运行时首次使用会下载）。
# - 未设置时：沿用原版行为，不内置媒体工具，使用系统 FFmpeg 并由 runtime_update 获取 Deno。
if [[ -n "${LINKDOWNLOADER_MEDIA_DIR:-}" ]]; then
    export LINKDOWNLOADER_MEDIA_DIR
    for helper in ffmpeg ffprobe; do
        if [[ ! -x "$LINKDOWNLOADER_MEDIA_DIR/$helper" ]]; then
            echo "找不到可执行组件 $LINKDOWNLOADER_MEDIA_DIR/$helper" >&2
            exit 1
        fi
    done
    if [[ ! -x "$LINKDOWNLOADER_MEDIA_DIR/deno" ]]; then
        echo "提示：$LINKDOWNLOADER_MEDIA_DIR/deno 不存在，跳过内置 Deno（首次解析 YouTube 时会自动下载）。" >&2
    fi
fi

CGO_ENABLED=0 "${LINKDOWNLOADER_GO:-go}" -C pan build -tags nowebtorrent,purego_utp,nosqlite \
    -trimpath -ldflags '-s -w' -o bin/pan-engine ./cmd/pan-engine

PY="${LINKDOWNLOADER_PYTHON:-}"
if [[ -z "$PY" ]]; then
    if [[ -x .venv/bin/python ]]; then PY=.venv/bin/python; else PY=python3; fi
fi

mkdir -p build
icon='图标设计/星芒落点/图标_1024.png'
if [[ -f "$icon" ]]; then
    mkdir -p build/LinkDownloader.iconset
    for size in 16 32 128 256 512; do
        sips -z "$size" "$size" "$icon" --out "build/LinkDownloader.iconset/icon_${size}x${size}.png" >/dev/null
        twice=$((size * 2))
        sips -z "$twice" "$twice" "$icon" --out "build/LinkDownloader.iconset/icon_${size}x${size}@2x.png" >/dev/null
    done
    # ICNS 使用 PNG 帧。直接组装可避免系统图标服务对构建目录的限制。
    "$PY" - <<'PYICON'
from pathlib import Path
import struct

directory = Path('build/LinkDownloader.iconset')
frames = [
    (b'icp4', '16x16'), (b'icp5', '32x32'), (b'ic07', '128x128'),
    (b'ic08', '256x256'), (b'ic09', '512x512'), (b'ic11', '16x16@2x'),
    (b'ic12', '32x32@2x'), (b'ic13', '128x128@2x'), (b'ic14', '256x256@2x'),
    (b'ic10', '512x512@2x'),
]
chunks = bytearray()
for kind, size in frames:
    png = (directory / f'icon_{size}.png').read_bytes()
    chunks.extend(struct.pack('>4sI', kind, len(png) + 8))
    chunks.extend(png)
Path('build/LinkDownloader.icns').write_bytes(struct.pack('>4sI', b'icns', len(chunks) + 8) + chunks)
PYICON
elif [[ -f app/icon.icns ]]; then
    cp app/icon.icns build/LinkDownloader.icns
fi

"$PY" -m PyInstaller --noconfirm "$@" build.spec
