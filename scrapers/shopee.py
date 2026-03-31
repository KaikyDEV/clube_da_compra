"""
Scraper de ofertas da Shopee via API de Afiliados.
"""
import hashlib
import logging
import random
import time
import requests

from core.config import SHOPEE_APP_ID, SHOPEE_SECRET, SHOPEE_AFFILIATE_URL, WEBHOOK_SHOPEE
from core.classifier import classificar_produto
from core.image import pipeline_imagem
from core.webhook import enviar_para_webhook
from core.history import ja_enviado, registrar_envio

logger = logging.getLogger(__name__)


def _gerar_assinatura(payload_str: str) -> tuple[str, int]:
    """Gera assinatura SHA256 para a API Shopee."""
    timestamp = int(time.time())
    factor = SHOPEE_APP_ID + str(timestamp) + payload_str + SHOPEE_SECRET
    signature = hashlib.sha256(factor.encode("utf-8")).hexdigest()
    return signature, timestamp


def _buscar_pagina(keyword: str | None = None, page: int = 0, limit: int = 50) -> list[dict]:
    """Busca uma página de produtos na API Shopee."""
    query_body = (
        'productOfferV2('
        f'listType:0,'
        f'sortType:5,'
        'page:$page,'
        f'limit:{limit}'
        + (f',keyword:\\"{keyword}\\"' if keyword else "") +
        '){'
        'nodes{'
        'commissionRate '
        'commission '
        'price '
        'priceMin '
        'priceMax '
        'priceDiscountRate '
        'productName '
        'imageUrl '
        'productLink '
        'offerLink '
        'sales '
        'ratingStar '
        'shopName '
        '}'
        '}'
    )

    query = (
        '{"query":"query Fetch($page:Int){' + query_body + '}",'
        '"operationName":null,'
        f'"variables":{{"page":{page}}}'
        '}'
    )

    signature, timestamp = _gerar_assinatura(query)

    headers = {
        "Content-Type": "application/json",
        "Authorization": (
            f"SHA256 Credential={SHOPEE_APP_ID},"
            f"Timestamp={timestamp},"
            f"Signature={signature}"
        )
    }

    try:
        response = requests.post(SHOPEE_AFFILIATE_URL, data=query, headers=headers, timeout=20)
        if response.status_code == 200:
            data = response.json()
            if "errors" in data:
                logger.warning("[Shopee API] Erro: %s", data["errors"])
                return []
            return data.get("data", {}).get("productOfferV2", {}).get("nodes", [])
        else:
            logger.warning("[Shopee API] Status %d: %s", response.status_code, response.text[:200])
    except Exception as e:
        logger.error("[Shopee API] Exceção: %s", e)

    return []


def buscar_ofertas(limite: int = 300, keywords: list[str] | None = None) -> list[dict]:
    """Busca produtos da Shopee com paginação automática baseada em páginas."""
    logger.info("🔥 Buscando ofertas na Shopee (Objetivo: %d itens)...", limite)
    if not keywords:
        keywords = ["creatina", "whey protein", "pre treino", "suplemento", "maromba", "academia"]

    results = []
    links_vistos = set()

    for kw in keywords:
        if len(results) >= limite:
            break
            
        pagina = 0
        while len(results) < limite:
            nodes = _buscar_pagina(keyword=kw, page=pagina, limit=50)
            if not nodes:
                break

            for node in nodes:
                if len(results) >= limite:
                    break
                try:
                    nome = node.get("productName", "")
                    img_url = node.get("imageUrl", "")
                    link = node.get("offerLink", "") or node.get("productLink", "")

                    if not nome or not img_url or not link:
                        continue
                    if link in links_vistos:
                        continue
                    links_vistos.add(link)

                    try:
                        preco_por = float(node.get("price") or node.get("priceMin") or 0)
                    except Exception:
                        preco_por = 0.0
                    if preco_por <= 0:
                        continue

                    try:
                        desconto_rate = int(node.get("priceDiscountRate", 0))
                    except Exception:
                        desconto_rate = 0

                    if 0 < desconto_rate < 100:
                        preco_de = preco_por / (1 - (desconto_rate / 100))
                    else:
                        try:
                            preco_de = float(node.get("priceMax") or preco_por)
                        except Exception:
                            preco_de = preco_por

                    if preco_de < preco_por:
                        preco_de = preco_por

                    desconto = round(((preco_de - preco_por) / preco_de) * 100) if preco_de > preco_por else 0

                    results.append({
                        "nome": nome,
                        "link": link,
                        "preco_de": round(preco_de, 2),
                        "preco_por": round(preco_por, 2),
                        "desconto": desconto,
                        "imagem_url": img_url,
                    })

                except Exception:
                    continue
            pagina += 1
            time.sleep(1)

    logger.info("✅ %d produtos coletados da Shopee", len(results))
    return results


def gerador_ofertas(limite: int = 300):
    """Pipeline gerador: API → classifica → processa imagem → yield oferta."""
    keywords = ["creatina", "whey protein", "pre treino", "suplemento", "albumina", "bcaa", "termogenico"]
    logger.info("🔍 [Shopee] Buscando ofertas...")

    produtos = buscar_ofertas(limite=limite, keywords=keywords)

    if not produtos:
        logger.warning("Nenhum produto encontrado na Shopee.")
        return

    enviados = 0
    for item in produtos:


        link = item["link"]
        if ja_enviado(link):
            logger.info("⏭️ [Shopee] Já enviado: %s", item["nome"][:40])
            continue

        img_cloud = pipeline_imagem(item["imagem_url"], pasta_cloud="ofertas_shopee")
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
            "marketplace": "Shopee",
            "webhook": WEBHOOK_SHOPEE,
            "payload": {"produtos": [oferta]},
            "nome": item["nome"][:30],
            "preco_por": item["preco_por"],
            "link": link
        }
        enviados += 1

    logger.info("🏁 Gerador da Shopee finalizou (%d gerados).", enviados)
