# PyInstaller 打包配置：  .venv\Scripts\python.exe -m PyInstaller build.spec --noconfirm
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

macos = sys.platform == "darwin"

hiddenimports = collect_submodules('yt_dlp_ejs') + ['curl_cffi', 'zxingcpp']
# app/fonts：界面英文字体 VDSans / VDSerif（Hanken Grotesk、Source Serif 4 子集，OFL 授权）；界面图标用 QtSvg 渲染
datas = [('app/icon.ico', 'app'), ('app/fonts', 'app/fonts'), ('app/xunlei_web.js', 'app')]
datas += collect_data_files('yt_dlp_ejs')
# AI 助手说明书：软件准备对话文件夹时从这里复制过去（link_agent/workspace.py）
datas += [('skills/link-downloader/' + name, os.path.dirname('skills/link-downloader/' + name))
          for name in ('SKILL.md', 'agents/openai.yaml')]
if macos:
    datas += [('app/icon.icns', 'app')]

# 记下自带的 yt-dlp 版本：在线更新过的内核只有比它新时才用（app/core_update.py）
os.makedirs('build', exist_ok=True)
with open('build/ytdlp_version.txt', 'w', encoding='utf-8') as _f:
    _f.write(yt_dlp.version.__version__)
datas.append(('build/ytdlp_version.txt', '.'))

# 记下自带的依赖库版本：在线更新内核前核对新内核的要求（app/core_update.py 的 dep_conflicts）
import json  # noqa: E402
from importlib import metadata as _md  # noqa: E402
_deps = {}
for _name in ('curl-cffi', 'websockets', 'requests', 'urllib3', 'certifi', 'brotli', 'mutagen', 'pycryptodomex'):
    try:
        _deps[_name] = _md.version(_name)
    except _md.PackageNotFoundError:
        pass
with open('build/bundled_deps.json', 'w', encoding='utf-8') as _f:
    json.dump(_deps, _f)
datas.append(('build/bundled_deps.json', '.'))

for _name in ('common.txt', 'manifest.json'):
    _p = os.path.join('notices', _name)
    if os.path.isfile(_p):
        datas.append((_p, 'notices'))

# AI 助手（MCP）：由 Codex / Claude Code 启动的入口 agent_main.py，和主程序放在同一个 .app 的 Contents/MacOS
mcp_datas = []
for _name in ('mcp', 'mcp-types', 'yt-dlp', 'yt-dlp-ejs', 'pydantic', 'jsonschema', 'opentelemetry-api'):
    try:
        mcp_datas += copy_metadata(_name)
    except Exception:
        pass
# AI 助手解析 YouTube 时和主界面共用同一套 yt-dlp-ejs 脚本
mcp_datas += collect_data_files('yt_dlp_ejs')
mcp_hidden = ['anyio._backends._asyncio', 'yt_dlp_ejs.yt.solver',
              'yt_dlp.extractor.youtube.jsc._builtin.deno'] + collect_submodules('yt_dlp_ejs')
mcp_excludes = ['tkinter', 'unittest', 'pydoc', 'PySide6', 'shiboken6', 'zxingcpp']
m = Analysis(['agent_main.py'], pathex=['.'], datas=mcp_datas, excludes=mcp_excludes,
             hiddenimports=mcp_hidden)

excludes = ['tkinter', 'unittest', 'pydoc', 'PySide6.QtNetwork', 'PySide6.QtQml', 'PySide6.QtQuick',
            'PySide6.QtSql', 'PySide6.QtTest', 'PySide6.QtXml', 'PySide6.QtOpenGL', 'PySide6.QtPdf',
            'PySide6.QtDBus', 'PySide6.QtConcurrent', 'PySide6.QtPrintSupport',
            # 只有 AI 助手用得到的：环境里装着，别被顺手收进主程序
            'cryptography', 'typing_extensions', 'win32evtlogutil', 'win32evtlog', 'mcp', 'pydantic']

binaries = [('pan/bin/pan-engine.exe', '.')]
if macos:
    binaries = [('pan/bin/pan-engine', '.')]
    media_env = os.environ.get('LINKDOWNLOADER_MEDIA_DIR', '').strip()
    if media_env:
        media = Path(media_env).resolve()
        for name in ('ffmpeg', 'ffprobe'):
            if (media / name).is_file():
                binaries.append((str(media / name), 'ffmpeg'))
        if (media / 'deno').is_file():
            binaries.append((str(media / 'deno'), 'runtime'))
    datas += [('LICENSE', '.'), ('使用说明-macOS.md', '.')]
    # 某些 Python 构建在创建 SSLContext 时会载入随发行版提供的拒信清单。
    # PyInstaller 只自动收集 Python 模块，清单需要放在冻结后 ssl 模块所在的目录。
    import ssl
    rejected_cas = Path(ssl.__file__).with_name('codex-rejected-cas.pem')
    if rejected_cas.is_file():
        datas.append((str(rejected_cas), '.'))

a = Analysis(['main.py'], pathex=['.'], hiddenimports=hiddenimports, datas=datas, binaries=binaries, excludes=excludes)
pyz = PYZ(a.pure)
mcp_pyz = PYZ(m.pure)
icon = 'build/LinkDownloader.icns' if macos else 'app/icon.ico'
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='LinkDownloader' if macos else '链接解析下载器',
          icon=icon, console=False, upx=False, target_arch='arm64' if macos else None)
mcp = EXE(mcp_pyz, m.scripts, [], exclude_binaries=True, name='LinkDownloaderMCP', icon=icon,
          console=False, upx=False, target_arch='arm64' if macos else None)
coll = COLLECT(exe, mcp, a.binaries, a.datas, m.binaries, m.datas, name='链接解析下载器', upx=False)
if macos:
    from app import APP_NAME, APP_VERSION

    bundle = BUNDLE(
        coll, name=APP_NAME + '.app', icon=icon,
        bundle_identifier='io.github.moyerzhang.linkdownloader.macos',
        version=APP_VERSION,
        info_plist={
            'CFBundleDisplayName': APP_NAME,
            'CFBundleName': APP_NAME,
            'CFBundleShortVersionString': APP_VERSION,
            'LSMinimumSystemVersion': '15.0',
            'NSHighResolutionCapable': True,
        },
    )
