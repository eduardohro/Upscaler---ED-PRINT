"""Melhorador de imagens em lote (roda no processador, sem placa de vídeo).

Coloque as fotos na pasta "entrada", rode melhorar.bat e pegue o resultado em "saida".
"""
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps
from spandrel import ModelLoader

BASE = Path(__file__).resolve().parent
ENTRADA = BASE / "entrada"
SAIDA = BASE / "saida"
MODELOS = BASE / "modelos"

URLS = {
    "realesr-general-x4v3.pth": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth",
    "realesr-general-wdn-x4v3.pth": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-wdn-x4v3.pth",
}
EXTENSOES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

TILE = 192   # tamanho do pedaço processado por vez (menor = menos memória)
PAD = 12     # sobra ao redor de cada pedaço para não aparecer emenda
FORMATO_SAIDA = "png"  # "png" (sem perdas) ou "jpg"


class Cancelado(Exception):
    pass


def baixar_modelos():
    MODELOS.mkdir(exist_ok=True)
    for nome, url in URLS.items():
        destino = MODELOS / nome
        if destino.exists() and destino.stat().st_size > 1_000_000:
            continue
        print(f"Baixando {nome} ...")
        urllib.request.urlretrieve(url, destino)
    print("Modelos prontos.")


def carregar_modelo(suavizacao: float):
    """suavizacao: 0 = preserva mais textura/ruído, 1 = limpa mais (e borra mais)."""
    def pesos(nome):
        d = torch.load(MODELOS / nome, map_location="cpu", weights_only=True)
        return d.get("params_ema", d.get("params", d))

    forte = pesos("realesr-general-x4v3.pth")
    fraco = pesos("realesr-general-wdn-x4v3.pth")
    mistura = {k: suavizacao * forte[k] + (1 - suavizacao) * fraco[k] for k in forte}
    return ModelLoader().load_from_state_dict(mistura).eval()


def ampliar(modelo, img: np.ndarray, progresso, cancelado=lambda: False) -> np.ndarray:
    h, w, _ = img.shape
    s = modelo.scale
    saida = np.zeros((h * s, w * s, 3), dtype=np.float32)
    blocos = [(y, x) for y in range(0, h, TILE) for x in range(0, w, TILE)]
    for i, (y, x) in enumerate(blocos, 1):
        if cancelado():
            raise Cancelado()
        y0, y1 = max(y - PAD, 0), min(y + TILE + PAD, h)
        x0, x1 = max(x - PAD, 0), min(x + TILE + PAD, w)
        t = torch.from_numpy(img[y0:y1, x0:x1]).permute(2, 0, 1).unsqueeze(0)
        with torch.inference_mode():
            o = modelo(t).squeeze(0).permute(1, 2, 0).numpy()
        th, tw = min(TILE, h - y), min(TILE, w - x)
        oy, ox = (y - y0) * s, (x - x0) * s
        saida[y * s:(y + th) * s, x * s:(x + tw) * s] = o[oy:oy + th * s, ox:ox + tw * s]
        progresso(i, len(blocos))
    return saida


def abrir_imagem(caminho):
    """Devolve (imagem RGB, canal de transparência ou None)."""
    im = ImageOps.exif_transpose(Image.open(caminho))
    if not (im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info):
        return im.convert("RGB"), None
    im = im.convert("RGBA")
    alfa = im.getchannel("A")
    if alfa.getextrema()[0] == 255:
        return im.convert("RGB"), None
    return _espalhar_cor(im), alfa


def _espalhar_cor(im, passos=16):
    """Leva a cor das bordas para a área transparente, para não criar contorno escuro."""
    arr = np.asarray(im, dtype=np.float32)
    rgb, ok = arr[..., :3].copy(), arr[..., 3] > 8
    rgb[~ok] = 0
    for _ in range(passos):
        if ok.all():
            break
        soma = np.zeros_like(rgb)
        qtd = np.zeros(ok.shape, dtype=np.float32)
        p_rgb = np.pad(rgb, ((1, 1), (1, 1), (0, 0)))
        p_ok = np.pad(ok, 1).astype(np.float32)
        for y, x in ((0, 1), (2, 1), (1, 0), (1, 2)):
            soma += p_rgb[y:y + ok.shape[0], x:x + ok.shape[1]]
            qtd += p_ok[y:y + ok.shape[0], x:x + ok.shape[1]]
        novo = ~ok & (qtd > 0)
        rgb[novo] = soma[novo] / qtd[novo, None]
        ok = ok | novo
    rgb[~ok] = 255
    return Image.fromarray(rgb.round().astype(np.uint8))


def melhorar_imagem(modelo, caminho, escala, progresso, cancelado=lambda: False):
    im, alfa = abrir_imagem(caminho)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    out = ampliar(modelo, arr, progresso, cancelado)
    res = Image.fromarray((out.clip(0, 1) * 255).round().astype(np.uint8))
    if escala == 2:
        res = res.resize((im.width * 2, im.height * 2), Image.LANCZOS)
    if alfa is not None:
        res.putalpha(alfa.resize(res.size, Image.LANCZOS))
    return res


def salvar(res, destino, formato):
    if formato == "jpg":
        if res.mode == "RGBA":  # JPG não tem transparência: fundo branco
            fundo = Image.new("RGB", res.size, "white")
            fundo.paste(res, mask=res.getchannel("A"))
            res = fundo
        res.save(destino, quality=97)
    else:
        res.save(destino)


def vetorizar_arquivo(modelo, caminho, destino, cores, progresso, cancelado=lambda: False):
    """Gera um SVG. cores = 0 deixa automático. Imagem pequena é ampliada antes."""
    import vtracer

    im, alfa = abrir_imagem(caminho)
    if max(im.size) < 1500:
        im = melhorar_imagem(modelo, caminho, 4, progresso, cancelado).convert("RGBA")
    else:
        im = im.convert("RGBA")
        if alfa is not None:
            im.putalpha(alfa)
    if cancelado():
        raise Cancelado()
    a = im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    im.putalpha(a)
    cfg = vtracer.Config(filter_speckle=8, color_precision=7, path_precision=2,
                         max_colors=cores or None)
    svg = cfg.convert_pixels(im.tobytes(), im.width, im.height)
    Path(destino).write_text(svg, encoding="utf-8")


def processar_arquivo(modelo, caminho, destino, escala, formato, progresso, cancelado=lambda: False):
    salvar(melhorar_imagem(modelo, caminho, escala, progresso, cancelado), destino, formato)


def perguntar(texto, padrao, validos=None):
    r = input(f"{texto} [{padrao}]: ").strip().replace(",", ".")
    if not r:
        return padrao
    try:
        v = float(r)
    except ValueError:
        return padrao
    return v if (validos is None or v in validos) else padrao


def main():
    if "--baixar" in sys.argv:
        baixar_modelos()
        return

    ENTRADA.mkdir(exist_ok=True)
    SAIDA.mkdir(exist_ok=True)
    baixar_modelos()

    fotos = sorted(p for p in ENTRADA.iterdir() if p.suffix.lower() in EXTENSOES)
    if not fotos:
        print("Nenhuma foto na pasta 'entrada'. Coloque as fotos lá e rode de novo.")
        return

    print(f"{len(fotos)} foto(s) encontradas.\n")
    suav = perguntar("Suavização de 0 a 1 (menor = mais textura, maior = mais limpo)", 0.3)
    suav = min(max(suav, 0.0), 1.0)
    escala = int(perguntar("Ampliar quantas vezes? (2 ou 4)", 4, validos={2.0, 4.0}))

    torch.set_num_threads(torch.get_num_threads())
    modelo = carregar_modelo(suav)

    for n, caminho in enumerate(fotos, 1):
        destino = SAIDA / f"{caminho.stem}_melhorada.{FORMATO_SAIDA}"
        if destino.exists():
            print(f"[{n}/{len(fotos)}] {caminho.name}: já processada, pulando.")
            continue
        print(f"[{n}/{len(fotos)}] {caminho.name}")
        inicio = time.time()
        def progresso(i, total):
            gasto = time.time() - inicio
            resta = gasto / i * (total - i)
            print(f"\r   {i}/{total} pedaços  (faltam ~{int(resta)}s)   ", end="", flush=True)

        salvar(melhorar_imagem(modelo, caminho, escala, progresso), destino, FORMATO_SAIDA)
        print(f"\r   pronto em {int(time.time() - inicio)}s -> {destino.name}          ")

    print("\nTerminou! Veja a pasta 'saida'.")


if __name__ == "__main__":
    main()
