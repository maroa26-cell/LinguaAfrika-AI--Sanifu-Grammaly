"""Manukuu (subtitles) ya Studio ya Podcast. Muda unatoka kwenye ratiba ya podcast; ndani ya mstari mrefu
muda unagawanywa kulingana na urefu wa maneno (makadirio)."""
import base64
import json
import re
import textwrap

UPANA = 84


def gawanya(maandishi, upana=UPANA):
    """Hugawanya kwenye mwisho wa sentensi; sentensi ndefu kwenye mikato; mwisho kabisa kati ya maneno."""
    vipande_ = []
    for sentensi in re.split(r"(?<=[.!?…؟።])\s+", maandishi.strip()):
        sasa = ""
        for kishazi in re.split(r"(?<=[,;:،፣])\s+", sentensi):
            if sasa and len(sasa) + 1 + len(kishazi) > upana:
                vipande_.append(sasa)
                sasa = ""
            sasa = f"{sasa} {kishazi}".strip()
        if len(sasa) > upana:                       # hakuna mkato: gawanya kwa usawa, neno moja lisibaki peke yake
            idadi = -(-len(sasa) // upana)
            vipande_ += textwrap.wrap(sasa, min(upana, len(sasa) // idadi + 8))
        elif sasa:
            vipande_.append(sasa)
    return vipande_ or [maandishi]


def vipande(ratiba):
    """[{'mwanzo','mwisho','maandishi'}] kutoka ratiba ya [{'mwanzo','mwisho','lebo'}]."""
    matokeo = []
    for x in ratiba:
        jina, alama, maneno = x["lebo"].partition(": ")
        if not alama or jina.startswith("["):
            jina, maneno = "", x["lebo"]
        sehemu = gawanya(maneno)
        jumla = sum(len(s) for s in sehemu) or 1
        t = x["mwanzo"]
        for i, s in enumerate(sehemu):
            mwisho = x["mwisho"] if i == len(sehemu) - 1 else t + (x["mwisho"] - x["mwanzo"]) * len(s) / jumla
            matokeo.append({"mwanzo": t, "mwisho": mwisho, "maandishi": f"{jina}: {s}" if jina else s})
            t = mwisho
    return matokeo


def _muda(s):
    ms = int(round(s * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def srt(ratiba):
    return "\n".join(f"{i}\n{_muda(v['mwanzo'])} --> {_muda(v['mwisho'])}\n{v['maandishi']}\n"
                     for i, v in enumerate(vipande(ratiba), 1))


def html_ya_kicheza(wav, ratiba):
    data = json.dumps(vipande(ratiba)).replace("<", "\\u003c")
    sauti = base64.b64encode(wav).decode()
    return f"""<audio id="a" controls controlsList="nodownload" style="width:100%"
 src="data:audio/wav;base64,{sauti}"></audio>
<div id="m" style="margin-top:8px;padding:12px;min-height:72px;border-radius:10px;background:#111;color:#fff;
 font:18px/1.4 sans-serif;text-align:center"></div>
<script>
const v={data},a=document.getElementById("a"),m=document.getElementById("m");
function onyesha(){{const t=a.currentTime,x=v.find(c=>t>=c.mwanzo&&t<c.mwisho);m.textContent=x?x.maandishi:"";}}
a.ontimeupdate=onyesha;a.onseeked=onyesha;
</script>"""


def onyesha(st, wav, ratiba):
    import streamlit.components.v1 as components
    components.html(html_ya_kicheza(wav, ratiba), height=190)
