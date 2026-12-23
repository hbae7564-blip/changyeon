#!/usr/bin/env python3
"""다른 AI·다른 사람에게 넘길 참조용 압축파일을 만든다.  →  dist/saju-app-for-ai.zip

  node build.js && python3 -I tools/make_zip.py

카카오톡으로 보내기 좋도록 node_modules·잠금파일·기존 zip 은 뺀다. 압축 안에는 최상위 폴더 `saju-app/` 하나만 생긴다.
"""
import os, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'dist', 'saju-app-for-ai.zip')
TOP = 'saju-app'
SKIP_DIRS = {'node_modules', '.git'}
SKIP_FILES = {'package-lock.json', '.DS_Store'}

files = []
for base, dirs, names in os.walk(ROOT):
    dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
    for n in sorted(names):
        if n in SKIP_FILES or n.endswith('.zip'):
            continue
        files.append(os.path.join(base, n))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for f in files:
        rel = os.path.relpath(f, ROOT).replace(os.sep, '/')
        info = zipfile.ZipInfo.from_file(f, TOP + '/' + rel)
        info.date_time = (2026, 12, 23, 0, 0, 0)          # 매번 같은 결과가 나오도록 고정
        info.compress_type = zipfile.ZIP_DEFLATED
        with open(f, 'rb') as fh:
            z.writestr(info, fh.read(), compresslevel=9)
print('만들었습니다:', OUT, '(%d개 파일, %.1f KB)' % (len(files), os.path.getsize(OUT) / 1024))
