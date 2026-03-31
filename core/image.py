import os
import logging
import requests
import cloudscraper
import cloudinary.uploader
from PIL import Image, ImageDraw, ImageFont
from core.config import (
    COR_BORDA, COR_FUNDO,
    LARGURA_FINAL, ALTURA_FINAL, ESPESSURA_BORDA
)

logger = logging.getLogger(__name__)


def baixar_imagem(url: str, caminho: str) -> bool:
    """Baixa imagem da URL e salva no caminho. Usa cloudscraper para bypass."""
    try:
        if not url or url.startswith("data:image"):
            return False
        scraper = cloudscraper.create_scraper()
        r = scraper.get(url, timeout=15)
        if r.status_code == 200:
            with open(caminho, "wb") as f:
                f.write(r.content)
            return True
        logger.warning("Download imagem falhou: status %d", r.status_code)
    except Exception as e:
        logger.warning("Erro ao baixar imagem: %s", e)
    return False


def _carregar_fonte(tamanho: int = 45):
    """Tenta carregar fonte do sistema (Linux ou Windows), senão usa default."""
    caminhos_fonte = [
        # Linux
        "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        # Windows
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
    ]
    for caminho in caminhos_fonte:
        try:
            return ImageFont.truetype(caminho, tamanho)
        except Exception:
            continue
    return ImageFont.load_default()


def processar_imagem(entrada: str, saida: str, com_branding: bool = True) -> bool:
    """Processa imagem: redimensiona, aplica borda azul e branding."""
    try:
        img = Image.open(entrada).convert("RGBA")

        borda = Image.new("RGBA", (LARGURA_FINAL, ALTURA_FINAL), COR_BORDA)

        largura_interna = LARGURA_FINAL - (ESPESSURA_BORDA * 2)
        altura_interna = ALTURA_FINAL - (ESPESSURA_BORDA * 2)
        fundo = Image.new("RGBA", (largura_interna, altura_interna), COR_FUNDO)

        padding = 5
        max_w = fundo.width - (padding * 2)
        max_h = fundo.height - (padding * 2)

        ratio = min(max_w / img.width, max_h / img.height)
        new_size = (int(img.width * ratio), int(img.height * ratio))
        img = img.resize(new_size, Image.Resampling.LANCZOS)

        pos_x = (fundo.width - img.width) // 2
        pos_y = (fundo.height - img.height) // 2
        fundo.paste(img, (pos_x, pos_y), img if img.mode == "RGBA" else None)

        borda.paste(fundo, (ESPESSURA_BORDA, ESPESSURA_BORDA))

        # Branding
        if com_branding:
            draw = ImageDraw.Draw(borda)
            fonte = _carregar_fonte(45)

            y_texto = ALTURA_FINAL - (ESPESSURA_BORDA // 2) - 25

            draw.text(
                (ESPESSURA_BORDA // 2, y_texto),
                "@clubedacompra.br",
                fill=(255, 255, 255),
                font=fonte
            )

            texto_dir = "CLUBE DA COMPRA"
            try:
                tw = draw.textlength(texto_dir, font=fonte)
            except Exception:
                tw = 400
            draw.text(
                (LARGURA_FINAL - tw - (ESPESSURA_BORDA // 2), y_texto),
                texto_dir,
                fill=(255, 255, 255),
                font=fonte
            )

        borda.convert("RGB").save(saida, "JPEG", quality=95)
        return True

    except Exception as e:
        logger.warning("Erro ao processar imagem: %s", e)
        return False


def upload_cloudinary(caminho: str, pasta: str = "ofertas") -> str | None:
    """Faz upload da imagem para o Cloudinary e retorna a URL."""
    try:
        res = cloudinary.uploader.upload(caminho, folder=pasta)
        return res["secure_url"]
    except Exception as e:
        logger.warning("Erro no upload Cloudinary: %s", e)
        return None


def pipeline_imagem(url: str, pasta_cloud: str = "ofertas") -> str | None:
    """Pipeline completo: baixa → processa → upload → limpa. Retorna URL ou None."""
    import random
    import time

    temp = f"temp_{int(time.time())}_{random.randint(1000, 9999)}.png"
    final = f"final_{int(time.time())}_{random.randint(1000, 9999)}.jpg"
    url_final = None

    try:
        if baixar_imagem(url, temp):
            if processar_imagem(temp, final):
                url_final = upload_cloudinary(final, pasta_cloud)
    finally:
        for f in [temp, final]:
            if os.path.exists(f):
                os.remove(f)

    return url_final
