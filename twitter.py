"""X / Twitter: arruma o link e acha o vídeo do post quando o yt-dlp não consegue.

O X passou a esconder os vídeos de quem não está logado, então o yt-dlp às vezes falha
("No video could be found", "NSFW", erro 403/404 na API). Aí usamos os serviços públicos
FxTwitter e vxTwitter, que devolvem o endereço direto do .mp4 (video.twimg.com), sem login.
O .mp4 direto depois é baixado pelo próprio yt-dlp, com barra de progresso, trecho e
conversão para música funcionando igual a qualquer outro link.
"""
import json
import re
import urllib.request

# x.com, twitter.com, mobile., fxtwitter, vxtwitter, fixupx, fixvx, twittpr, nitter.net…
TWITTER_RE = re.compile(
    r"https?://(?:www\.|mobile\.|m\.)?"
    r"(?:x|twitter|fxtwitter|vxtwitter|fixupx|fixvx|twittpr|nitter)\.(?:com|net)"
    r"/(?:i/web/|(?P<user>[A-Za-z0-9_]{1,30})/)?status(?:es)?/(?P<id>\d{5,25})"
    r"(?:/(?:video|photo)/(?P<n>\d))?",
    re.I)

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def eh_twitter(url):
    return bool(TWITTER_RE.search(url or ""))


def partes(url):
    """-> (usuario, id, numero_do_video ou None) ou None se não for post do X."""
    m = TWITTER_RE.search(url or "")
    if not m:
        return None
    n = int(m.group("n")) if m.group("n") else None
    return (m.group("user") or "i"), m.group("id"), n


def normalizar(url):
    """Qualquer variação do link vira https://x.com/usuario/status/ID (sem ?s=20&t=…)."""
    p = partes(url)
    if not p:
        return url
    user, tid, n = p
    base = f"https://x.com/{user}/status/{tid}"
    return base + (f"/video/{n}" if n else "")


def _json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
        return json.loads(r.read().decode("utf-8"))


def _fx(user, tid):
    d = _json(f"https://api.fxtwitter.com/{user}/status/{tid}")
    tw = d.get("tweet") or {}
    media = tw.get("media") or {}
    vids = []
    for v in media.get("videos") or []:
        if v.get("url"):
            vids.append({"url": v["url"], "miniatura": v.get("thumbnail_url") or "",
                         "tipo": v.get("type") or "video",
                         "altura": v.get("height") or 0, "largura": v.get("width") or 0})
    autor = (tw.get("author") or {}).get("screen_name") or user
    return {"texto": tw.get("text") or "", "autor": autor, "videos": vids}


def _vx(user, tid):
    d = _json(f"https://api.vxtwitter.com/{user}/status/{tid}")
    vids = []
    for m in d.get("media_extended") or []:
        if m.get("type") in ("video", "gif") and m.get("url"):
            tam = m.get("size") or {}
            vids.append({"url": m["url"], "miniatura": m.get("thumbnail_url") or "", "tipo": m["type"],
                         "altura": tam.get("height") or 0, "largura": tam.get("width") or 0})
    return {"texto": d.get("text") or "", "autor": d.get("user_screen_name") or user, "videos": vids}


def videos_do_post(url):
    """Lê o post e devolve {"texto", "autor", "id", "videos": [{url, miniatura, tipo}]}.
    Tenta FxTwitter e depois vxTwitter. Erro claro se o post não tem vídeo/GIF."""
    p = partes(url)
    if not p:
        raise RuntimeError("Não é um link de post do X/Twitter.")
    user, tid, n = p
    falhas = []
    info = None
    for fonte in (_fx, _vx):
        try:
            info = fonte(user, tid)
            if info["videos"]:
                break
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{fonte.__name__[1:]}: {e}")
    if not info and falhas:
        raise RuntimeError("Não consegui ler o post do X (" + "; ".join(falhas)[:160] + ").")
    if not info or not info["videos"]:
        raise RuntimeError("Este post do X não tem vídeo nem GIF (só texto ou foto).")
    vids = info["videos"]
    if n and 1 <= n <= len(vids):
        vids = [vids[n - 1]]
    info["videos"] = vids
    info["id"] = tid
    return info


def nome_arquivo(info, i=None, total=1):
    """"@autor - começo do texto [id].ext" (sem o link t.co que o X põe no fim)."""
    texto = re.sub(r"https?://\S+", "", info.get("texto") or "")
    texto = re.sub(r"\s+", " ", texto).strip()[:80].strip() or "vídeo"
    extra = f" ({i})" if total > 1 and i else ""
    nome = f"@{info.get('autor') or 'x'} - {texto}{extra} [{info['id']}]"
    from yt_dlp.utils import sanitize_filename
    # texto fixo no outtmpl não é limpo pelo yt-dlp: tira / : ? * " < > | aqui
    nome = sanitize_filename(nome).replace("/", "_").replace("\\", "_")
    for c in ':?*"<>|':
        nome = nome.replace(c, "")
    return nome.replace("%", "%%")   # o outtmpl do yt-dlp usa % como código
