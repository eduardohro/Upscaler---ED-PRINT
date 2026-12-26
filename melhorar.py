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


def _desgrudar(contorno, largura):
    """Separa adesivos que só se encostam por um pedacinho (ligação estreita)."""
    import cv2

    x, y, cw, ch = cv2.boundingRect(contorno)
    cheio = np.zeros((ch + 4, cw + 4), dtype=np.uint8)
    cv2.drawContours(cheio, [contorno - (x - 2, y - 2)], -1, 1, thickness=cv2.FILLED)
    area = cheio.sum()
    # "encolhe" o desenho aos poucos até a ligação romper
    for raio in range(4, max(5, int(largura * 0.015)) + 1, 4):
        nucleo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * raio + 1, 2 * raio + 1))
        _, rotulos, dados, _ = cv2.connectedComponentsWithStats(cv2.erode(cheio, nucleo))
        # só vale se cada pedaço for grande (não arrancar estrela, laço, pompom...)
        grandes = [i for i in range(1, len(dados)) if dados[i, cv2.CC_STAT_AREA] >= area * 0.08]
        if len(grandes) < 2:
            continue
        marcas = np.zeros(rotulos.shape, dtype=np.uint8)
        for n, i in enumerate(grandes, 1):
            marcas[rotulos == i] = n
        # cresce todos os pedaços juntos, 1 pixel por vez, até devolver as bordas
        cruz = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
        while True:
            vizinho = cv2.dilate(marcas, cruz)
            novo = (marcas == 0) & (cheio == 1) & (vizinho > 0)
            if not novo.any():
                break
            marcas[novo] = vizinho[novo]
        partes = []
        for n in range(1, len(grandes) + 1):
            m = (marcas == n).astype(np.uint8)
            maior = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0],
                        key=cv2.contourArea)
            partes.append(maior + (x - 2, y - 2))
        return partes
    return [contorno]


def separar_arquivo(modelo, caminho, pasta, progresso, cancelado=lambda: False):
    """Salva cada objeto da folha num PNG transparente. Devolve quantos achou.

    Funciona com fundo transparente ou de cor lisa. Objetos que se encostam saem juntos.
    """
    import cv2

    im, alfa = abrir_imagem(caminho)
    if max(im.size) < 1500:  # imagem pequena: melhora antes de recortar
        im = melhorar_imagem(modelo, caminho, 4, progresso, cancelado).convert("RGBA")
    else:
        im = im.convert("RGBA")
        if alfa is not None:
            im.putalpha(alfa)
    if cancelado():
        raise Cancelado()

    arr = np.array(im)
    h, w = arr.shape[:2]
    k = max(3, round(w / 600) | 1)
    nucleo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    transparente = arr[..., 3].min() < 128

    if transparente:  # já tem fundo transparente
        frente = (arr[..., 3] >= 128).astype(np.uint8)
    else:  # fundo liso: tem a cor da borda E encosta na borda da folha
        rgb = arr[..., :3].astype(np.int16)
        borda = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
        parecido = (np.abs(rgb - np.median(borda, axis=0)).max(axis=2) <= 12).astype(np.uint8)
        _, rotulos = cv2.connectedComponents(parecido, connectivity=4)
        na_borda = np.unique(np.concatenate([rotulos[0], rotulos[-1], rotulos[:, 0], rotulos[:, -1]]))
        frente = (~(np.isin(rotulos, na_borda) & (parecido == 1))).astype(np.uint8)
    frente = cv2.morphologyEx(frente, cv2.MORPH_CLOSE, nucleo)  # fecha falhas no contorno

    def contornos(mascara):  # ignora sujeirinhas e riscos soltos
        achados = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
        return [c for c in achados
                if cv2.contourArea(c) >= w * h * 0.0015 and min(cv2.boundingRect(c)[2:]) >= w * 0.02]

    objetos = []
    for c in contornos(frente):
        for parte in _desgrudar(c, w):
            x, y, cw, ch = cv2.boundingRect(parte)
            objetos.append((y, x, cw, ch, parte))
    if not objetos:
        raise ValueError("não achei objetos (o fundo precisa ser liso ou transparente)")
    objetos.sort(key=lambda o: (o[0], o[1]))

    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    for velho in pasta.glob("objeto_*.png"):
        velho.unlink()

    # mesma resolução para todos: assim mantêm a proporção entre si (folha cabe num A4)
    dpi = max(w / 8.27, h / 11.69)
    folha = np.zeros_like(arr)
    for n, (y, x, cw, ch, c) in enumerate(objetos, 1):
        if cancelado():
            raise Cancelado()
        mascara = np.zeros((ch, cw), dtype=np.uint8)
        cv2.drawContours(mascara, [c - (x, y)], -1, 255, thickness=cv2.FILLED)
        recorte = arr[y:y + ch, x:x + cw].copy()
        recorte[..., 3] = np.minimum(recorte[..., 3], cv2.GaussianBlur(mascara, (3, 3), 0))
        Image.fromarray(recorte).save(pasta / f"objeto_{n:02d}.png", dpi=(dpi, dpi))
        destino = folha[y:y + ch, x:x + cw]
        destino[mascara > 0] = recorte[mascara > 0]
        progresso(n, len(objetos))
    Image.fromarray(folha).save(pasta / "folha_sem_fundo.png", dpi=(dpi, dpi))
    return len(objetos)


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
