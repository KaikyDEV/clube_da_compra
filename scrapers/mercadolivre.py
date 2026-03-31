"""
Scraper de ofertas do Mercado Livre usando Playwright.
"""
import logging
import random
import time
from playwright.sync_api import sync_playwright

from core.config import WEBHOOK_ML
from core.classifier import classificar_produto
from core.image import pipeline_imagem
from core.webhook import enviar_para_webhook
from core.history import ja_enviado, registrar_envio

logger = logging.getLogger(__name__)

URL_OFERTAS = "https://www.mercadolivre.com.br/ofertas"


def _extrair_valor(bloco_el):
    try:
        if bloco_el.count() == 0:
            return None
            
        inteiro_el = bloco_el.locator(".andes-money-amount__fraction").first
        if inteiro_el.count() == 0:
            return None
            
        inteiro = inteiro_el.text_content().replace(".", "").strip()
        
        centavos = "00"
        centavos_el = bloco_el.locator(".andes-money-amount__cents").first
        if centavos_el.count():
            centavos = centavos_el.text_content().strip()
            
        return float(f"{inteiro}.{centavos}")
    except Exception:
        return None

def _extrair_precos(item):
    """Extrai preços de um card de produto do Mercado Livre."""
    preco_de = None
    preco_por = None
    
    # Extrair preco original (De)
    bloco_de = item.locator(".andes-money-amount--previous").first
    if bloco_de.count() > 0:
        preco_de = _extrair_valor(bloco_de)
        
    # Extrair preco atual (Por)
    seletores_por = [
        ".poly-price__current .andes-money-amount",
        ".ui-search-price__second-line .andes-money-amount",
    ]
    
    for seletor in seletores_por:
        bloco_por = item.locator(seletor).first
        if bloco_por.count() > 0:
            preco_por = _extrair_valor(bloco_por)
            if preco_por is not None:
                break
                
    # Fallback
    if preco_por is None:
        todos = item.locator(".andes-money-amount").all()
        for bloco in todos:
            cls = bloco.get_attribute("class") or ""
            if "andes-money-amount--previous" not in cls:
                val = _extrair_valor(bloco)
                if val:
                    preco_por = val
                    break

    return preco_de, preco_por


def buscar_ofertas(paginas: int = 1) -> list[dict]:
    """Navega na página de ofertas e extrai produtos."""
    logger.info("🔥 Buscando ofertas no Mercado Livre (%d páginas)...", paginas)
    produtos = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        page = context.new_page()

        try:
            page.goto(URL_OFERTAS, timeout=60000)
            page.wait_for_timeout(8000)

            for pagina_atual in range(paginas):
                # Scroll para carregar itens lazy-loaded
                for _ in range(8):
                    page.mouse.wheel(0, random.randint(800, 1500))
                    page.wait_for_timeout(random.randint(1000, 2000))

                # Tenta os cards poly (novo design) primeiro, depois o legado
                items = page.locator("div.poly-card").all()
                if not items:
                    items = page.locator("div.ui-search-result__wrapper").all()
                logger.info("📦 [ML] Encontrados: %d itens na página %d", len(items), pagina_atual + 1)

                for item in items:
                    try:
                        # --- TÍTULO ---
                        # Novo design poly: título é um <a> com classe poly-component__title
                        # Também pode estar dentro de <p> com essa classe
                        titulo = ""
                        for seletor_titulo in [
                            "a.poly-component__title",
                            ".poly-component__title",
                            "p.poly-component__title",
                            "h2.poly-box",
                            "h2",
                        ]:
                            titulo_el = item.locator(seletor_titulo).first
                            if titulo_el.count() > 0:
                                texto = titulo_el.text_content()
                                if texto:
                                    titulo = texto.strip()
                                if titulo:
                                    break

                        if not titulo:
                            logger.debug("Título vazio, pulando item")
                            continue

                        # --- PREÇOS ---
                        preco_de, preco_por = _extrair_precos(item)
                        if not preco_por:
                            continue

                        # --- LINK ---
                        link = ""
                        link_el = item.locator("a.poly-component__title").first
                        if link_el.count() > 0:
                            link = link_el.get_attribute("href") or ""
                        if not link:
                            link_el = item.locator("a").first
                            if link_el.count() > 0:
                                link = link_el.get_attribute("href") or ""

                        if not link:
                            continue

                        # --- IMAGEM ---
                        img_url = ""
                        # Tenta a imagem dentro do container poly
                        for seletor_img in [
                            ".poly-component__picture img",
                            "img.poly-component__picture",
                            "img",
                        ]:
                            img_el = item.locator(seletor_img).first
                            if img_el.count() > 0:
                                img_url = (
                                    img_el.get_attribute("data-src")
                                    or img_el.get_attribute("src")
                                    or ""
                                )
                                if img_url:
                                    break

                        # --- DESCONTO ---
                        desconto = None
                        for seletor_desc in [
                            ".poly-price__discount",
                            ".ui-search-price__discount",
                            ".andes-money-amount__discount",
                        ]:
                            desconto_el = item.locator(seletor_desc).first
                            if desconto_el.count() > 0:
                                desc_texto = desconto_el.text_content()
                                if desc_texto:
                                    desconto = desc_texto.strip()
                                break

                        produtos.append({
                            "nome": titulo,
                            "link": link,
                            "preco_de": round(preco_de, 2) if preco_de else None,
                            "preco_por": round(preco_por, 2),
                            "desconto": desconto,
                            "imagem_url": img_url,
                        })

                        logger.debug("📝 %s | R$%.2f", titulo[:50], preco_por)

                    except Exception as e:
                        logger.debug("Erro ao extrair item: %s", e)
                        continue

                try:
                    # Tenta encontrar o botão da próxima página
                    next_btn = page.locator("a.andes-pagination__link[title='Siguiente'], a.andes-pagination__link[title='Próxima'], li.andes-pagination__button--next a").first
                    if next_btn.count() > 0:
                        logger.info("➡️ [ML] Navegando para a página %d...", pagina_atual + 2)
                        next_btn.scroll_into_view_if_needed()
                        next_btn.click()
                        page.wait_for_timeout(6000)
                    else:
                        logger.info("⏹️ [ML] Botão de Próxima não encontrado, interrompendo paginação.")
                        break
                except Exception as e:
                    logger.debug("Falha ao clicar em Próxima: %s", e)
                    break

        except Exception as e:
            logger.error("Erro no scraping ML: %s", e)
        finally:
            browser.close()

    logger.info("✅ %d produtos coletados do Mercado Livre", len(produtos))
    return produtos


def gerador_ofertas(paginas: int = 1):
    """Pipeline gerador: busca → classifica → processa imagem → yield oferta."""
    produtos = buscar_ofertas(paginas=paginas)  # Busca mais para compensar duplicatas

    if not produtos:
        logger.warning("Nenhum produto encontrado no Mercado Livre.")
        return

    enviados = 0
    for item in produtos:


        link = item["link"]
        if ja_enviado(link):
            logger.info("⏭️ [ML] Já enviado: %s", item["nome"][:40])
            continue

        img_cloud = pipeline_imagem(item["imagem_url"], pasta_cloud="ofertas_ml")
        if not img_cloud:
            continue

        categoria = classificar_produto(item["nome"])

        oferta = {
            "nome": item["nome"],
            "imagem": img_cloud,
            "categoria": categoria,
            "preco_de": item["preco_de"],
            "preco_por": item["preco_por"],
            "desconto": item["desconto"],
            "link": link,
        }

        yield {
            "marketplace": "ML",
            "webhook": WEBHOOK_ML,
            "payload": {"produtos": [oferta]},
            "nome": item["nome"][:50],
            "preco_por": item["preco_por"],
            "link": link
        }
        enviados += 1

    logger.info("🏁 Gerador do Mercado Livre finalizou (%d gerados).", enviados)
