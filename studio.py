from pathlib import Path
import argparse
from html import escape
from urllib.parse import quote
import json
import re
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
PROJECTS=ROOT/'projects'

def read_title(folder):
    return json.loads((folder/'project.json').read_text())['title']

def folder_named(name):
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', name):
        raise SystemExit('文件夹名只使用英文字母、数字、连字符和下划线。')
    return PROJECTS/name

def refresh_index():
    cards=[]
    for folder in sorted(PROJECTS.iterdir(), reverse=True):
        if not (folder/'project.json').is_file():
            continue
        title=escape(folder.name,quote=True)
        relative='projects/'+quote(folder.name)
        cards.append(f'<article><video controls playsinline preload="metadata" src="{relative}/video.mp4" aria-label="{title}"></video><h2 title="{title}">{title}</h2><a href="{relative}/source/render.py">打开源脚本</a></article>')
    page=ROOT/'index.html'
    page.write_text('''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Bubble Motion Studio</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0c1426;color:#eef7ff;font:15px system-ui}main{width:min(1140px,100%);margin:auto;padding:32px 20px}
a{color:#b0d6ee}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:18px}
article{border:1px solid #314661;padding:10px;border-radius:12px;background:#18253b}video{display:block;width:100%;aspect-ratio:9/16;background:#0f1d33;border-radius:8px}
h2{font-size:16px;margin:10px 0 5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
</style><main><h1>Bubble Motion Studio</h1><section>'''+''.join(cards)+'''</section></main></html>''',encoding='utf-8')
    print(page)

def main():
    parser=argparse.ArgumentParser(description='预览、续改和复制泡泡视频项目的工具')
    actions=parser.add_subparsers(dest='action',required=True)
    actions.add_parser('index')
    actions.add_parser('list')
    render=actions.add_parser('render')
    render.add_argument('project')
    fork=actions.add_parser('fork')
    fork.add_argument('source')
    fork.add_argument('destination')
    fork.add_argument('--title')
    args=parser.parse_args()
    if args.action=='list':
        for folder in sorted(PROJECTS.iterdir(),reverse=True):
            if (folder/'project.json').is_file():
                print(folder.name,read_title(folder))
    elif args.action=='index':
        refresh_index()
    elif args.action=='render':
        folder=folder_named(args.project)
        if not (folder/'source/render.py').is_file():
            raise SystemExit('找不到项目源脚本。')
        subprocess.run([sys.executable,str(folder/'source/render.py')],cwd=folder,check=True)
    elif args.action=='fork':
        source=folder_named(args.source)
        destination=folder_named(args.destination)
        if not (source/'project.json').is_file():
            raise SystemExit('找不到源项目。')
        if destination.exists():
            raise SystemExit('这个变体文件夹已经存在。')
        shutil.copytree(source,destination,ignore=shutil.ignore_patterns('.render-cache','__pycache__'))
        (destination/'project.json').write_text(json.dumps({'title':args.title or args.destination},ensure_ascii=False),encoding='utf-8')
        refresh_index()

if __name__=='__main__':
    main()
