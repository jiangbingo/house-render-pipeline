"""把 Markdown 文档排成单文件离线 HTML（与演示稿同一套「图纸桌」视觉，可打印）。

用法：python3 tools/md_html.py docs/工作笔记.md [更多.md …]
输出与输入同目录、同名不同后缀。正文转换依赖 pandoc，仅此一步用到。"""
import os
import re
import subprocess
import sys

CSS = """
:root{--paper:#f4f1e9;--sheet:#fbfaf6;--ink:#15181c;--ink-2:#5d6167;--ink-3:#9a9c9e;--line:#dcd8cc;--rule:#bdb9ad;
--red:#d5432a;--blue:#1e5ea8;--serif:"Songti SC","STSong","Source Han Serif SC","Noto Serif CJK SC",Georgia,serif;
--mono:"SF Mono",Menlo,Consolas,monospace;--sans:-apple-system,BlinkMacSystemFont,"PingFang SC","Helvetica Neue",sans-serif;
--rail:230px;--max:1140px}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;color:var(--ink);font:16px/1.9 var(--sans);background:var(--paper);
background-image:linear-gradient(rgba(21,24,28,.06) 1px,transparent 1px),linear-gradient(90deg,rgba(21,24,28,.06) 1px,transparent 1px);
background-size:44px 44px}
.layout{display:grid;grid-template-columns:var(--rail) minmax(0,1fr);gap:44px;max-width:calc(var(--max) + var(--rail));margin:0 auto;padding:40px 28px 80px}
.rail{position:relative}
.rail nav{position:sticky;top:32px;border-top:1px solid var(--ink);padding-top:12px}
.rail p{margin:0 0 14px;font:11px/1.5 var(--mono);letter-spacing:.14em;color:var(--ink-3)}
.rail a{display:grid;grid-template-columns:2.4em 1fr;gap:4px;padding:3px 0;font:12px/1.6 var(--sans);color:var(--ink-2);text-decoration:none}
.rail a b{font:500 11px/1.75 var(--mono);color:var(--ink-3);font-weight:400}
.rail a:hover{color:var(--red)}
.rail a.on{color:var(--ink)}
.rail a.on b{color:var(--red)}
main{min-width:0}
.sheet{position:relative;background:var(--sheet);border:1px solid var(--rule);padding:clamp(24px,5vw,72px) clamp(22px,5.5vw,88px)}
.sheet::before,.sheet::after{content:"";position:absolute;width:22px;height:22px;border:0 solid var(--ink)}
.sheet::before{top:-1px;left:-1px;border-top-width:2px;border-left-width:2px}
.sheet::after{bottom:-1px;right:-1px;border-bottom-width:2px;border-right-width:2px}
.kicker{margin:0 0 18px;font:12px/1.5 var(--mono);letter-spacing:.16em;color:var(--red)}
h1{margin:0 0 14px;font:500 clamp(30px,4.2vw,46px)/1.25 var(--serif);letter-spacing:.01em}
.meta{display:flex;flex-wrap:wrap;gap:6px 22px;margin:0 0 34px;padding-bottom:22px;border-bottom:1px solid var(--ink);font:12px/1.6 var(--mono);color:var(--ink-2)}
h2{margin:64px 0 16px;padding-top:18px;border-top:1px solid var(--rule);font:500 27px/1.4 var(--serif);scroll-margin-top:24px}
h3{margin:36px 0 10px;font:600 18px/1.5 var(--sans)}
p{margin:0 0 16px}
strong{font-weight:600}
a{color:var(--blue);text-decoration-thickness:1px;text-underline-offset:3px}
code{font:13px/1.5 var(--mono);color:var(--blue);background:rgba(30,94,168,.08);padding:1px 5px;border-radius:2px}
pre{margin:18px 0 22px;padding:14px 18px;overflow:auto;background:var(--paper);border:1px solid var(--rule);font:12.5px/1.75 var(--mono)}
pre code{padding:0;background:none;color:var(--ink)}
blockquote{margin:0 0 30px;padding:14px 20px;background:var(--paper);border:1px solid var(--rule);border-left:4px solid var(--red);font-size:14.5px;line-height:1.85}
blockquote p:last-child{margin-bottom:0}
ul,ol{margin:0 0 18px;padding-left:1.35em}
li{margin:4px 0}
li::marker{color:var(--red)}
table{width:100%;margin:16px 0 28px;border-collapse:collapse;font-size:14px;line-height:1.75}
th{padding:8px 10px;border-top:1px solid var(--ink);border-bottom:1px solid var(--ink);text-align:left;font:500 12px/1.5 var(--sans);letter-spacing:.1em;color:var(--ink-3)}
td{padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}
td:first-child{font:12.5px/1.75 var(--mono);color:var(--ink-2);white-space:nowrap}
td code{white-space:nowrap}
tr:hover td{background:rgba(213,67,42,.035)}
hr{display:none}
@media (max-width:920px){.layout{grid-template-columns:1fr;gap:0;padding:20px 14px 50px}.rail{display:none}}
@page{margin:14mm}
@media print{body{background-image:none}.layout{display:block;max-width:none;padding:0}.rail{display:none}.sheet{border:0;padding:0}
.sheet::before,.sheet::after{display:none}h2{break-after:avoid}table,pre,blockquote{break-inside:avoid}a{color:inherit}}
"""

JS = """
(() => {
  const links = Array.from(document.querySelectorAll('.rail a'));
  const heads = links.map((a) => document.getElementById(a.getAttribute('href').slice(1))).filter(Boolean);
  const io = new IntersectionObserver((es) => es.forEach((e) => {
    if (!e.isIntersecting) return;
    links.forEach((a) => a.classList.toggle('on', a.getAttribute('href') === '#' + e.target.id));
  }), { rootMargin: '-12% 0px -78% 0px' });
  heads.forEach((h) => io.observe(h));
})();
"""

PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
<div class="layout">
  <aside class="rail">
    <nav aria-label="章节导航"><p>{kicker}</p>{nav}</nav>
  </aside>
  <main>
    <article class="sheet">
      <p class="kicker">{kicker}</p>
      {body}
    </article>
  </main>
</div>
<script>{js}</script>
</body>
</html>
"""

H2 = re.compile(r'<h2 id="([^"]+)">(.*?)</h2>', re.S)


def convert(md_path, kicker):
    body = subprocess.run(['pandoc', '-f', 'gfm', '-t', 'html5', '--wrap=none', str(md_path)], capture_output=True, text=True, check=True).stdout
    title = re.search(r'<h1[^>]*>(.*?)</h1>', body, re.S).group(1)
    nav = ''.join(f'<a href="#{i}"><b>{n:02d}</b><span>{re.sub(r'^\d+\s*·\s*', '', t)}</span></a>' for n, (i, t) in enumerate(H2.findall(body), 1))
    return PAGE.format(title=title, kicker=kicker, nav=nav, css=CSS, js=JS, body=body)


def main():
    kicker = 'HRP · NOTES'
    if not sys.argv[1:]:
        print('usage: python3 tools/md_html.py <file.md> [more.md …]', file=sys.stderr)
        return 2
    for arg in sys.argv[1:]:
        if not (arg.endswith('.md') and os.path.isfile(arg)):
            print(f'skip {arg}: not a markdown file', file=sys.stderr)
            continue
        out = os.path.splitext(arg)[0] + '.html'
        with open(out, 'w', encoding='utf-8') as fh:
            fh.write(convert(arg, kicker))
        print(f'{out} {os.path.getsize(out) / 1024:.0f} KB')
    return 0


if __name__ == '__main__':
    sys.exit(main())
