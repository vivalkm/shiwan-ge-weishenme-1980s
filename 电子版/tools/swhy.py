#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《十万个为什么》电子化流水线的唯一入口。在 电子版/ 目录下运行：

  python3 tools/swhy.py next [--tier low|strong] [--batch N]   只告诉你下一步做什么
  python3 tools/swhy.py status                                 各册进度
  python3 tools/swhy.py setup | ocr --vol V | build | illus --vol V | audit --vol V [--preflight]
  python3 tools/swhy.py tasks {proof|annotate|notes} --vol V [--refresh|--force]
  python3 tools/swhy.py submit {proof|annotate|notes} --vol V --n 22[,23,...]
  python3 tools/swhy.py review list|accept ID|reject ID          （强模型/人工）
  python3 tools/swhy.py approve notes --vol V --n 22              （强模型/人工）
  python3 tools/swhy.py reset {proof|annotate|notes} --vol V --n 22（强模型/人工）
  python3 tools/swhy.py sample {proof|annotate} --vol V [--k 10]  抽查已合入结果（强模型/人工）
  python3 tools/swhy.py smoke                                    发布前检查在线阅读器文件
"""
import argparse, importlib.util, json, shutil, subprocess, sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
TOOLS = APP / 'tools'
WORK = APP / '.work'
sys.path.insert(0, str(TOOLS))
PY = sys.executable
READER_BOOTSTRAP = (
    'data/manifest.js', 'data/concepts.js', 'data/catalog.js', 'data/illus.js',
    'assets/public-modern-notes.js', 'assets/public-title-corrections.js',
    'assets/public-text-corrections.js', 'assets/public-search-guards.js',
    'assets/app.js', 'assets/app.css',
)


def run(script, *args):
    r = subprocess.run([PY, str(TOOLS / script), *args], cwd=APP)
    return r.returncode


def mtime(p):
    p = Path(p)
    return p.stat().st_mtime if p.exists() else 0


def conf():
    return json.loads((TOOLS / 'pipeline.json').read_text(encoding='utf-8'))


# ---------------- 环境 ----------------
def missing_deps():
    miss = []
    for b in ('pdftoppm', 'pdfimages', 'pdfinfo', 'swiftc'):
        if not shutil.which(b):
            miss.append(b)
    for m in ('numpy', 'PIL'):
        if importlib.util.find_spec(m) is None:
            miss.append(m)
    if not (WORK / 'bin' / 'ocr').exists():
        miss.append('.work/bin/ocr')
    if not (WORK / 'vendor' / 'pypinyin').exists():
        miss.append('.work/vendor/pypinyin')
    return miss


def cmd_setup(_):
    WORK.mkdir(exist_ok=True)
    if not (WORK / 'bin' / 'ocr').exists() and shutil.which('swiftc'):
        (WORK / 'bin').mkdir(parents=True, exist_ok=True)
        subprocess.run(['swiftc', '-O', str(TOOLS / 'ocr.swift'), '-o', str(WORK / 'bin' / 'ocr')], check=True)
    if not (WORK / 'vendor' / 'pypinyin').exists():
        subprocess.run([PY, '-m', 'pip', 'install', '--quiet', '--target', str(WORK / 'vendor'), 'pypinyin'], check=True)
    m = missing_deps()
    if m:
        print('仍缺少：' + '、'.join(m))
        print('poppler 用 `brew install poppler`；swiftc 需安装 Xcode 命令行工具；numpy/Pillow 用 `pip3 install --user numpy pillow`')
        return 1
    print('环境就绪')
    return 0


# ---------------- 状态判断 ----------------
def B():
    import build
    return build


def stem_of(vol):
    return next(s for s in B().all_stems() if B().vol_key(s) == vol)


def vol_js(vol):
    return APP / 'data' / 'vols' / f'{vol}.js'


def build_inputs(vol):
    stem = stem_of(vol)
    files = [WORK / 'ocr' / stem / 'meta.json', TOOLS / 'build.py', TOOLS / 'concepts.json', TOOLS / 'pipeline.json']
    files += list((APP / 'corrections' / vol).glob('*.json'))
    return max(mtime(f) for f in files)


def build_fresh(vol):
    return vol_js(vol).exists() and mtime(vol_js(vol)) >= build_inputs(vol)


def illus_done(vol):
    f = APP / 'data' / 'illus.js'
    return f.exists() and f'"{stem_of(vol)}"' in f.read_text() and (APP / 'assets' / 'illus' / vol).exists()


def audit_result(vol):
    f = WORK / 'audit' / f'{vol}.json'
    # 只看本册的数据与本册插图缓存；data/illus.js 是全局汇总，其他册更新不应让本册质检显示过期
    newest = max(mtime(vol_js(vol)), mtime(WORK / 'illus' / f'{vol}.json'))
    if not f.exists() or mtime(f) < newest:
        return None
    return json.loads(f.read_text())


def smoke_fresh():
    files = [Path(__file__), TOOLS / 'pipeline.json', APP / 'index.html', APP / 'data' / 'search.js']
    files += [APP / ref for ref in READER_BOOTSTRAP] + list((APP / 'data').rglob('*.js'))
    return all(f.is_file() for f in files) and mtime(WORK / 'smoke.ok') >= max(mtime(f) for f in files)


def task_progress(kind, vol):
    import tasks as T
    nums = T.task_numbers(kind, vol)
    st = [T.read_state(kind, vol, n)['status'] for n in nums]
    return {'total': len(nums), 'done': st.count('done'), 'escalated': st.count('escalated'),
            'pending': st.count('pending')}


# ---------------- next ----------------
def say(kind, *lines, code=0):
    print(f'{kind}: {lines[0]}')
    for l in lines[1:]:
        print(l)
    return code


def task_msg(kind, vol, nums):
    import tasks as T
    lines = []
    for n in nums:
        lines.append(f'  - 读 {T.task_dir(kind, vol) / f"{n:03d}.md"}，把结果写到 {T.result_path(kind, vol, n)}')
    lines.append('全部写完后运行：')
    lines.append(f'python3 tools/swhy.py submit {kind} --vol {vol} --n {",".join(map(str, nums))}')
    lines.append('校验报错就按提示修改结果文件后重新 submit；连续 3 次不过会自动转人工，继续 next 即可。')
    return lines


def cmd_next(a):
    import tasks as T
    miss = missing_deps()
    if miss:
        return say('RUN', 'python3 tools/swhy.py setup', f'（缺少：{"、".join(miss)}）')
    strong = a.tier == 'strong'
    for vol in conf()['volumes']:
        stem = stem_of(vol)
        meta = WORK / 'ocr' / stem / 'meta.json'
        m = json.loads(meta.read_text()) if meta.exists() else {}
        if not (m.get('complete') and m.get('dpi', 0) >= conf()['min_dpi']):
            return say('RUN', f'python3 tools/swhy.py ocr --vol {vol}',
                       '（耗时约 2～6 分钟，把命令超时设为 600 秒；中断了就重跑同一命令，会自动续跑）')
        # 已生成且未完成的任务优先（避免每提交一篇就重建一次）
        for kind in ('proof', 'annotate') + (('notes',) if strong else ()):
            if kind in conf().get('skip_kinds', []):
                continue
            p = T.pending(kind, vol)
            if p:
                return say('TASK', f'{kind} 任务，{vol} 还剩 {len(p)} 篇。本批：', *task_msg(kind, vol, p[:a.batch]))
        if not build_fresh(vol):
            return say('RUN', 'python3 tools/swhy.py build')
        if not illus_done(vol):
            return say('RUN', f'python3 tools/swhy.py illus --vol {vol}', '（约 1 分钟）')
        rep = audit_result(vol)
        if rep is None:
            return say('RUN', f'python3 tools/swhy.py audit --vol {vol}')
        if rep['status'] == 'FAIL':
            bad = [f'  - {i["name"]}={i["value"]}：{i["hint"]}' for i in rep['items'] if not i['ok']]
            if not strong:
                return say('STOP', f'{vol} 质检未通过，低阶模型不要继续。请告诉用户：需要强模型运行 '
                           f'`python3 tools/swhy.py next --tier strong` 处理。', *bad, code=3)
            return say('TASK', f'（强模型）修复 {vol} 的构建规则直到 audit 通过。', *bad,
                       '参考技能 references/reviewer.md「质检失败」一节；只改 tools/build.py 规则，改完运行 build 与 audit。')
        if not T.task_numbers('proof', vol):
            return say('RUN', f'python3 tools/swhy.py tasks proof --vol {vol}')
        if 'annotate' not in conf().get('skip_kinds', []) and not T.task_numbers('annotate', vol):
            return say('RUN', f'python3 tools/swhy.py tasks annotate --vol {vol}')
        if strong:
            items = T.review_items(vol)
            if items:
                f, x = items[0]
                return say('TASK', f'（强模型/人工）审核 {vol} 待审项 {len(items)} 条，当前：{x["id"]}',
                           f'  详情：{f}', '  判断后运行 `python3 tools/swhy.py review accept <ID>` 或 `review reject <ID>`')
            if not T.task_numbers('notes', vol):
                return say('RUN', f'python3 tools/swhy.py tasks notes --vol {vol}')
            corr = APP / 'corrections' / vol / 'notes.json'
            drafts = [n for n, xs in (json.loads(corr.read_text()) if corr.exists() else {}).items()
                      if any(x.get('status') == 'draft' for x in xs)]
            if drafts:
                return say('TASK', f'（人工）审阅 {vol} 的 {len(drafts)} 篇草稿补注：核对来源链接与表述后运行',
                           f'python3 tools/swhy.py approve notes --vol {vol} --n {",".join(sorted(drafts, key=int))}',
                           f'  草稿在 {corr}')
    if not smoke_fresh():
        return say('RUN', 'python3 tools/swhy.py smoke')
    return say('DONE', '发布清单内的册已全部完成：在线阅读器数据已通过静态自检。'
               '新增册需由用户在 tools/pipeline.json 的 volumes 里加入。')


# ---------------- status ----------------
def cmd_status(_):
    import tasks as T
    print(f'发布清单：{conf()["volumes"]}')
    print('册        OCR        构建  插图  质检   校对(完成/转人工/总)  标注        补注(已上线)  待审')
    for stem in B().all_stems():
        vol = B().vol_key(stem)
        if vol not in conf()['volumes'] and not a_all:
            continue
        meta = WORK / 'ocr' / stem / 'meta.json'
        m = json.loads(meta.read_text()) if meta.exists() else {}
        ocr = f'{m.get("dpi", "-")}dpi{"✓" if m.get("complete") else "…"}'
        rep = audit_result(vol) if vol_js(vol).exists() else None
        pr, an = task_progress('proof', vol), task_progress('annotate', vol)
        nf = APP / 'corrections' / vol / 'notes.json'
        notes = json.loads(nf.read_text()) if nf.exists() else {}
        appr = sum(1 for xs in notes.values() if any(x.get('status') == 'approved' for x in xs))
        print(f'{vol:<8}  {ocr:<9}  {"✓" if build_fresh(vol) else "旧" if vol_js(vol).exists() else "-":<4}  '
              f'{"✓" if illus_done(vol) else "-":<4}  {(rep or {}).get("status", "-"):<5}  '
              f'{pr["done"]}/{pr["escalated"]}/{pr["total"]:<14}  {an["done"]}/{an["total"]:<9}  '
              f'{appr:<12}  {len(T.review_items(vol))}')
    return 0


a_all = False


# ---------------- smoke ----------------
def cmd_smoke(_):
    import re

    errs = []

    def load(ref, name, kind):
        try:
            lhs, _, rhs = (APP / ref).read_text(encoding='utf-8').partition('=')
            value = json.loads(rhs.strip().removesuffix(';'))
            if lhs.strip() == f'window.{name}' and isinstance(value, kind):
                return value
        except (OSError, ValueError):
            pass
        errs.append(f'阅读器数据缺失或格式不符：{ref}')
        return kind()

    try:
        html = (APP / 'index.html').read_text(encoding='utf-8')
    except OSError:
        html = ''
        errs.append('缺文件 index.html')
    for ref in READER_BOOTSTRAP:
        if ref not in html:
            errs.append(f'index.html 未引用 {ref}')
        if not (APP / ref).is_file():
            errs.append(f'缺文件 {ref}')

    man = load('data/manifest.js', 'SWHY_MANIFEST', dict)
    cat = load('data/catalog.js', 'SWHY_CATALOG', dict)
    ill = load('data/illus.js', 'SWHY_ILLUS', dict)
    concepts = load('data/concepts.js', 'SWHY_CONCEPTS', dict)
    load('data/search.js', 'SWHY_SEARCH', list)
    if not isinstance(concepts.get('concepts'), list):
        errs.append('概念目录缺失')
    declared = {'《十万个为什么》' + v: v for v in conf()['volumes']}
    want = {stem for stem, vol in declared.items() if vol_js(vol).is_file()}
    built = man.get('builtIds')
    if not isinstance(built, list) or any(not isinstance(stem, str) for stem in built):
        built = []
    if not built or len(set(built)) != len(built) or set(built) != want:
        errs.append('manifest 已发布册与发布清单中的阅读器数据不一致')
    for stem in built:
        if stem not in declared:
            continue
        vol = declared[stem]
        v = load(f'data/vols/{vol}.js', f'SWHY_VOL[{json.dumps(stem, ensure_ascii=False)}]', dict)
        if stem not in cat or v.get('meta', {}).get('id') != stem or not v.get('toc') or not v.get('articles'):
            errs.append(f'{vol} 阅读器正文或目录不完整')
        for a in v.get('articles', []):
            paras, pinyin = a.get('paras'), a.get('py')
            if not paras:
                errs.append(f'{vol} 第 {a["n"]} 篇正文为空')
            if (not isinstance(paras, list) or not isinstance(pinyin, list) or
                    len(paras) != len(pinyin) or
                    any(len(re.findall(r'[\u4e00-\u9fff]', t)) != len(py.split()) for t, py in zip(paras, pinyin))):
                errs.append(f'{vol} 第 {a["n"]} 篇拼音错位')
            for link in a.get('links', []):
                if link['v'] not in cat:
                    errs.append(f'{vol} 第 {a["n"]} 篇链接到未知册 {link["v"]}')
        for items in ill.get(stem, {}).values():
            for image in items:
                src = Path(image['src'])
                if src.is_absolute() or '..' in src.parts or not (APP / src).is_file():
                    errs.append(f'插图路径失效：{src}')

    if errs:
        print('自检失败：')
        for err in errs[:40]:
            print('  - ' + err)
        return 1
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / 'smoke.ok').write_text('ok', encoding='utf-8')
    print(f'阅读器自检通过：{len(built)} 册。预览：在上级目录运行 `python3 -m http.server 8765`，'
          f'打开 http://localhost:8765/电子版/index.html')
    return 0


# ---------------- 其他子命令 ----------------
def cmd_tasks(a):
    import tasks as T
    if not build_fresh(a.vol):
        print('构建已过期，先运行 python3 tools/swhy.py build'); return 1
    n = T.gen(a.kind, a.vol, 'force' if a.force else 'refresh' if a.refresh else 'new')
    print(f'{a.kind} 任务：{n} 个，目录 {T.task_dir(a.kind, a.vol)}')
    return 0


def cmd_submit(a):
    import tasks as T
    code = 0
    for n in [int(x) for x in str(a.n).split(',') if x.strip()]:
        ok, msgs = T.submit(a.kind, a.vol, n)
        print(f'[{a.kind} {a.vol} 第 {n} 篇] ' + ('✓ ' if ok else '✗ ') + msgs[0])
        for m in msgs[1:]:
            print('    - ' + m)
        code |= 0 if ok else 1
    return code


def cmd_review(a):
    import tasks as T
    if a.action == 'list':
        items = T.review_items(a.vol)
        for f, x in items:
            brief = x.get('edit') or x.get('errors') or {'flag': x.get('flag'), 'note': x.get('note')}
            print(f'{x["id"]}  {x["vol"]} 第 {x["n"]} 篇  {x["type"]}  {json.dumps(brief, ensure_ascii=False)[:120]}')
        print(f'共 {len(items)} 条待审')
        return 0
    x = T.review_decide(a.id, a.action == 'accept')
    print('已处理' if x else '找不到该待审项')
    return 0 if x else 1


def cmd_sample(a):
    """随机抽查已合入的判断结果（校验器只能查格式，查不了对错）"""
    import random
    import tasks as T
    f = APP / 'corrections' / a.vol / f'{a.kind}.json'
    d = json.loads(f.read_text()) if f.exists() else {}
    keys = sorted(d, key=int)
    random.seed(a.seed)
    pick = random.sample(keys, min(a.k, len(keys)))
    v = T.load_js(vol_js(a.vol))
    for n in sorted(pick, key=int):
        art = v['articles'][int(n) - 1]
        print(f'== 第 {n} 篇《{art["title"]}》')
        if a.kind == 'proof':
            for e in d[n]:
                print(f'   {e["from"]} → {e["to"] or "（删除）"}    〔{e["context"]}〕')
        else:
            print(f'   概念：{d[n]["concepts"]}')
            for l in d[n]['links']:
                print(f'   → 《{l["v"].split("》")[-1]}》p{l["p"]} {l["t"]}  理由：{l["why"]}')
    print(f'\n共 {len(keys)} 篇已合入，抽查 {len(pick)} 篇。发现错误：对该篇运行 reset 后自己重做并 submit；'
          f'同类错误多时应改进 tools/tasks.py 的题面或校验规则。')
    return 0


def cmd_approve(a):
    import tasks as T
    for n in [int(x) for x in str(a.n).split(',')]:
        print(f'第 {n} 篇：{T.approve_notes(a.vol, n)} 条补注已上线（下次 build 生效）')
    return 0


def cmd_reset(a):
    import tasks as T
    for n in [int(x) for x in str(a.n).split(',')]:
        T.reset(a.kind, a.vol, n)
    print('已重置为待做')
    return 0


def main():
    global a_all
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('next'); p.add_argument('--tier', choices=['low', 'strong'], default='low')
    p.add_argument('--batch', type=int, default=3)
    p = sp.add_parser('status'); p.add_argument('--all', action='store_true')
    sp.add_parser('setup'); sp.add_parser('build'); sp.add_parser('smoke')
    for name in ('ocr', 'illus'):
        p = sp.add_parser(name); p.add_argument('--vol', required=True)
        if name == 'ocr':
            p.add_argument('--workers', type=int, default=6, help='并发渲染数（多 agent 并行时建议 2）')
    p = sp.add_parser('audit'); p.add_argument('--vol', required=True); p.add_argument('--preflight', action='store_true')
    for name in ('tasks', 'submit', 'reset'):
        p = sp.add_parser(name); p.add_argument('kind', choices=['proof', 'annotate', 'notes'])
        p.add_argument('--vol', required=True)
        if name == 'tasks':
            g = p.add_mutually_exclusive_group()
            g.add_argument('--refresh', action='store_true', help='按最新正文重写待做任务，保留已完成的')
            g.add_argument('--force', action='store_true', help='清空该类任务的全部进度重来（慎用）')
        else:
            p.add_argument('--n', required=True)
    p = sp.add_parser('review'); p.add_argument('action', choices=['list', 'accept', 'reject'])
    p.add_argument('id', nargs='?'); p.add_argument('--vol')
    p = sp.add_parser('sample'); p.add_argument('kind', choices=['proof', 'annotate'])
    p.add_argument('--vol', required=True); p.add_argument('--k', type=int, default=10)
    p.add_argument('--seed', type=int, default=0)
    p = sp.add_parser('approve'); p.add_argument('kind', choices=['notes'])
    p.add_argument('--vol', required=True); p.add_argument('--n', required=True)
    a = ap.parse_args()
    if a.cmd == 'status':
        a_all = a.all
    simple = {
        'ocr': lambda: run('ocr_all.py', '--vol', a.vol, '--workers', str(a.workers)),
        'build': lambda: run('build.py'),
        'illus': lambda: run('illus.py', '--vol', a.vol),
        'audit': lambda: run('audit.py', '--vol', a.vol, *(['--preflight'] if a.preflight else [])),
    }
    if a.cmd in simple:
        sys.exit(simple[a.cmd]())
    sys.exit({'next': cmd_next, 'status': cmd_status, 'setup': cmd_setup, 'smoke': cmd_smoke,
              'tasks': cmd_tasks, 'submit': cmd_submit, 'review': cmd_review, 'sample': cmd_sample,
              'approve': cmd_approve, 'reset': cmd_reset}[a.cmd](a))


if __name__ == '__main__':
    main()
