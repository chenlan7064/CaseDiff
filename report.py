"""独立、无脚本的离线报告。输入中的字符串统一当作纯文本。"""
from html import escape as esc

CSS = """
*{box-sizing:border-box}
body{background:#f6f6f1;color:#1d3432;font:16px/1.6 "Segoe UI","Microsoft YaHei",sans-serif;margin:0}
main{width:min(93%,980px);margin:3rem auto 4rem}header{border-top:4px solid #173e3b}
.tag{font-size:.82rem;text-transform:uppercase;letter-spacing:.12em;color:#42645e;font-weight:600}
h1{font-size:clamp(1.6rem,4vw,2.6rem);line-height:1.3;margin:.6em 0}
p{margin:.7rem 0}b,.number{font-variant-numeric:tabular-nums}
.split{display:grid;grid-template-columns:1fr 1fr;gap:2rem;margin:1.6rem 0}
.score{display:flex;justify-content:space-between;flex-wrap:wrap;align-items:baseline}
.score b{font-size:1.8rem}.score span{color:#405650}
.bar{height:7px;background:#dee5e2;margin-top:.5rem}.bar div{height:100%;background:#26695f}
.stats{display:flex;flex-wrap:wrap;border-block:1px solid #acbfba;padding:.8rem 0;gap:.4rem 1.7rem;margin-bottom:1.8rem}
.stats b{font-size:1.2rem;margin-left:.45rem}.down{color:#a03321}.up{color:#14675a}
details{margin-top:1rem;background:#fff;border:1px solid #d6dfdb;border-radius:7px}
summary{cursor:pointer;padding:.8rem 1rem;font-weight:650}
.line{display:grid;grid-template-columns:1fr 3.5fr 1fr 1fr 1fr;gap:.65rem;padding:.8rem 1rem;border-top:1px solid #e6ebe8}
.line.noinfo{grid-template-columns:1fr 1fr 1fr 1fr}
.line>span{white-space:pre-wrap}
.line strong{display:block;font-size:.78rem;color:#536963;margin-bottom:.2rem;font-weight:500}
.result{font-weight:600}main{overflow-wrap:anywhere}footer{margin:1.5rem 0;font-size:.86rem;color:#49615c}
.context{background:#e8efea;border-left:3px solid #297265;padding:.85rem 1rem;margin:1.15rem 0}
.context h2{font-size:.88rem;margin:0;color:#30564e}.context dl{display:grid;grid-template-columns: minmax(5em,23%) 1fr;margin:.5rem 0 0;gap:.35rem .8rem}
.context dt{color:#41625a}.context dd{margin:0;font-weight:600}.context dd,.context dt{white-space:pre-wrap;min-width:0}
.context small{display:block;border-top:1px solid #c4d7ce;padding-top:.55rem;margin-top:.65rem}
@media(max-width:480px){.context dl{display:block}.context dt{font-size:.8rem;margin-top:.45rem}}
@media(max-width:680px){main{margin-top:1.2rem}.split{gap:1rem}.score{display:grid;gap:.12rem}.score b{font-size:1.5rem}.score span{font-size:.87rem}.line,.line.noinfo{grid-template-columns:repeat(3,1fr)}.id,.info{grid-column:1/-1}.id strong{display:inline;margin-right:1rem}}
@media print{body{background:white}.line{break-inside:avoid}}
"""


def render(rows,counts,title,before,after,match=(),*,reference=None,conditions=None):
    context = ""
    if conditions:
        items = "".join(f"<dt>{esc(column)}</dt><dd>{esc(value)}</dd>"
                        for column, value in conditions.items())
        notice = "。两份预测文件同名，需向制表者确认各自来源" if before == after else ""
        context = (f'<section class="context"><h2>三张表共同的条件</h2><dl>{items}</dl>'
                   f'<small>标准表 {esc(reference)}　·　旧 {esc(before)} → 新 {esc(after)}{notice}。</small></section>')
    audit = "已按编号核对 " + "、".join(match) + " 列。" if match else "仅按编号配对，未核对其他条件。"
    n = len(rows)
    def score(label,name,correct):
        return (f'<div><div class="score"><span>{label} · {esc(name)}</span>'
                f'<b>{correct} / {n}</b></div><div class="bar">'
                f'<div style="width:{100*correct/n:.3f}%"></div></div></div>')

    colors = {"退步":"down","改善":"up","都错":"","都对":""}
    stats = "".join(f'<span class="{colors[k]}">{k}<b>{v}</b></span>'
                    for k,v in counts.items())
    has_detail = any(r.detail for r in rows)
    def cell(label,text,style=""):
        return f'<span class="{style}"><strong>{label}</strong>{esc(text)}</span>'

    def line(r):
        cells = cell("编号",r.key,"id")
        if has_detail:
            cells += cell("内容",r.detail,"info")
        cells += cell("标准",r.truth) + cell("旧结果",r.before) + cell("新结果",r.after,"result")
        return '<div class="line'+('' if has_detail else ' noinfo')+'">'+cells+'</div>'

    groups = []
    for key,amount in counts.items():
        if not amount:
            continue
        content = "".join(line(r) for r in rows if r.status==key)
        opened = "" if key=="都对" else " open"
        groups.append(f'<details{opened}><summary class="{colors[key]}">{key} · {amount} 条</summary>'
                      f'{content}</details>')
    old=counts["都对"]+counts["退步"]
    new=counts["都对"]+counts["改善"]
    changed=sum(r.before!=r.after for r in rows)
    result="答对数不变" if new==old else f"答对数净变化 {new-old:+d}"
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{esc(title)} · CaseDiff</title><style>{CSS}</style></head>
<body><main><header><p class="tag">CaseDiff　 /　逐例核对</p><h1>{esc(title)}</h1>
<p>按编号对齐 {n} 条，预测值改变 {changed} 条。{result}。</p><p>{esc(audit)}</p>{context}</header>
<div class="split">{score("旧",before,old)}{score("新",after,new)}</div>
<div class="stats">{stats}</div>
{''.join(groups)}
<footer>点分组标题展开或收起。按文本完全相同比较。退步指原本答对、现在答错，改善则相反。两次都错时，预测值也可能不同。</footer>
</main></body></html>"""
