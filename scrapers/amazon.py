"""
Scraper de ofertas da Amazon Brasil usando Selenium.
"""
import logging
import random
import time
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from core.config import WEBHOOK_AMAZON
from core.classifier import classificar_produto
from core.image import pipeline_imagem
from core.webhook import enviar_para_webhook
from core.history import ja_enviado, registrar_envio

logger = logging.getLogger(__name__)


def buscar_ofertas(keyword: str | None = None, paginas: int = 1) -> list[dict]:
    """Busca produtos na Amazon via Selenium."""
    logger.info("🔥 Buscando ofertas na Amazon (%d páginas)...", paginas)
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )

    driver = webdriver.Chrome(options=chrome_options)
    results = []

    if keyword:
        url = f"https://www.amazon.com.br/s?k={keyword.replace(' ', '+')}&s=exact-aware-popularity-rank"
    else:
        url = "https://www.amazon.com.br/ofertas"

    try:
        driver.get(url)
        time.sleep(10)

        for pagina_atual in range(paginas):
            # Scroll para carregar
            for _ in range(5):
                driver.execute_script("window.scrollBy(0, 1000);")
                time.sleep(1)

            soup = BeautifulSoup(driver.page_source, "html.parser")
            cards = (
                soup.select('div[data-testid="product-card"]')
                or soup.select(".a-section.a-spacing-base")
                or soup.select('.s-result-item[data-component-type="s-product-image"]')
            )
            
            logger.info("📦 [Amazon] Encontrados: %d itens na página %d", len(cards), pagina_atual + 1)

            for card in cards:

                try:
                    title_el = (
                        card.select_one('a[data-testid="product-card-link"]')
                        or card.select_one('span[class*="ProductCard-module__title"]')
                        or card.select_one("h2")
                        or card.select_one(".a-link-normal span")
                    )
                    nome = title_el.get_text(strip=True) if title_el else ""

                    link_el = card.select_one('a[href*="/dp/"]') or card.select_one("a")
                    link = link_el.get("href", "") if link_el else ""
                    if link and not link.startswith("http"):
                        link = "https://www.amazon.com.br" + link
                    if not link or any(r["link"] == link for r in results):
                        continue

                    price_whole = card.select_one(".a-price-whole")
                    if not price_whole:
                        continue
                    price_fraction = card.select_one(".a-price-fraction")

                    val = price_whole.get_text(strip=True).replace(".", "").replace(",", "")
                    frac = price_fraction.get_text(strip=True) if price_fraction else "00"
                    preco_por = float(f"{val}.{frac}")

                    price_de_el = (
                        card.select_one('.a-text-price span[aria-hidden="true"]')
                        or card.select_one(".a-text-price")
                    )
                    if price_de_el:
                        preco_de = float(
                            price_de_el.get_text(strip=True)
                            .replace("R$", "").replace(".", "").replace(",", ".").strip()
                        )
                    else:
                        preco_de = preco_por

                    desconto = round(((preco_de - preco_por) / preco_de) * 100) if preco_de > preco_por else 0

                    img_el = card.select_one("img")
                    img_url = (img_el.get("src") or img_el.get("data-src")) if img_el else None

                    if preco_por and img_url:
                        results.append({
                            "nome": nome or "Produto Amazon",
                            "link": link,
                            "preco_de": round(preco_de, 2),
                            "preco_por": round(preco_por, 2),
                            "desconto": desconto,
                            "imagem_url": img_url,
                        })

                except Exception:
                    continue



            # Paginação
            if pagina_atual < paginas - 1:
                try:
                    next_button = None
                    for selector in ["li.a-last a", "a.s-pagination-next", 'a[aria-label*="Próxima"]']:
                        try:
                            next_button = WebDriverWait(driver, 5).until(
                                EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
                            )
                            if next_button:
                                break
                        except Exception:
                            continue

                    if next_button:
                        logger.info("➡️ [Amazon] Indo para a página %d...", pagina_atual + 2)
                        driver.execute_script("arguments[0].scrollIntoView();", next_button)
                        time.sleep(1)
                        next_button.click()
                        time.sleep(8)
                    else:
                        logger.info("⏹️ [Amazon] Botão de Próxima não encontrado, interrompendo paginação.")
                        break
                except Exception as e:
                    logger.debug("Falha ao ir para próxima página Amazon: %s", e)
                    break

    except Exception as e:
        logger.error("Erro no scraping Amazon: %s", e)
    finally:
        driver.quit()

    logger.info("✅ %d produtos coletados da Amazon", len(results))
    return results


def gerador_ofertas(paginas: int = 1):
    """Pipeline gerador: busca → classifica → processa imagem → yield oferta."""
    keywords_maromba = ["creatina", "whey protein", "pre treino", "suplemento", "albumina", "bcaa"]
    kw = random.choice(keywords_maromba)
    logger.info("🔍 [Amazon] Buscando: '%s'", kw)

    produtos = buscar_ofertas(keyword=kw, paginas=paginas)

    if not produtos:
        logger.warning("Nenhum produto encontrado na Amazon.")
        return

    enviados = 0
    for item in produtos:


        link = item["link"]
        if ja_enviado(link):
            logger.info("⏭️ [Amazon] Já enviado: %s", item["nome"][:40])
            continue

        img_cloud = pipeline_imagem(item["imagem_url"], pasta_cloud="ofertas_amazon")
        if not img_cloud:
            continue

        categoria = classificar_produto(item["nome"])

        oferta = {
            "nome": item["nome"],
            "imagem": img_cloud,
            "categoria": categoria,
            "preco_por": item["preco_por"],
            "link": link,
        }

        if item["desconto"] > 0:
            oferta["preco_de"] = item["preco_de"]
            oferta["desconto"] = item["desconto"]
        else:
            oferta["sem_desconto"] = True

        yield {
            "marketplace": "Amazon",
            "webhook": WEBHOOK_AMAZON,
            "payload": {"produtos": [oferta]},
            "nome": item["nome"][:40],
            "preco_por": item["preco_por"],
            "link": link
        }
        enviados += 1

    logger.info("🏁 Gerador da Amazon finalizou (%d gerados).", enviados)
