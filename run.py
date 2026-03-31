"""
🚀 ClubedaCompraIA — Ponto de Entrada Unificado

Uso:
  python run.py                    → Roda todos (ML, Amazon, Shopee)
  python run.py ml                 → Só Mercado Livre
  python run.py amazon             → Só Amazon
  python run.py shopee             → Só Shopee
  python run.py ml amazon          → ML + Amazon
  python run.py --limite 5 ml      → ML com limite de 5 produtos
  python run.py --limpar           → Limpa histórico de envios
"""
import argparse
import logging
import sys
import time
import random
from core.webhook import enviar_para_webhook
from core.history import registrar_envio

# Configurar logging global
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("ClubedaCompraIA")


def main():
    parser = argparse.ArgumentParser(description="ClubedaCompraIA — Bot de Ofertas")
    parser.add_argument(
        "marketplaces",
        nargs="*",
        default=["ml", "amazon", "shopee"],
        choices=["ml", "amazon", "shopee"],
        help="Marketplaces para buscar (padrão: todos)"
    )
    parser.add_argument(
        "--limite", "-l",
        type=int,
        default=10,
        help="Número máximo de produtos por marketplace (padrão: 10)"
    )
    parser.add_argument(
        "--limpar",
        action="store_true",
        help="Limpa o histórico de produtos enviados"
    )

    args = parser.parse_args()

    if args.limpar:
        from core.history import limpar_historico
        limpar_historico()
        logger.info("🗑️ Histórico limpo com sucesso!")
        args = parser.parse_args()

    marketplaces = args.marketplaces

    try:
        paginas_str = input("Quantas páginas processar em sites web (ML/Amazon)? [1]: ").strip()
        paginas = int(paginas_str) if paginas_str else 1
    except ValueError:
        logger.warning("Entrada inválida. Usando 1 página.")
        paginas = 1

    try:
        limite_str = input("Limite de metas para capturar via API (Shopee)? [300]: ").strip()
        limite_shopee = int(limite_str) if limite_str else 300
    except ValueError:
        logger.warning("Entrada inválida. Usando limite 300.")
        limite_shopee = 300

    logger.info("=" * 50)
    logger.info("🚀 ClubedaCompraIA iniciando!")
    logger.info("📍 Marketplaces: %s", ", ".join(marketplaces))
    logger.info("📄 Páginas web (ML/AMZ): %d", paginas)
    logger.info("🎯 Limite API (Shopee): %d", limite_shopee)
    logger.info("=" * 50)

    geradores = []

    if "ml" in marketplaces:
        try:
            logger.info("🟡 Inicializando Mercado Livre...")
            from scrapers.mercadolivre import gerador_ofertas as ml_gerador
            geradores.append(("ML", ml_gerador(paginas=paginas)))
        except Exception as e:
            logger.error("❌ Erro no Mercado Livre: %s", e)

    if "amazon" in marketplaces:
        try:
            logger.info("🟠 Inicializando Amazon...")
            from scrapers.amazon import gerador_ofertas as amazon_gerador
            geradores.append(("Amazon", amazon_gerador(paginas=paginas)))
        except Exception as e:
            logger.error("❌ Erro na Amazon: %s", e)

    if "shopee" in marketplaces:
        try:
            logger.info("🔴 Inicializando Shopee...")
            from scrapers.shopee import gerador_ofertas as shopee_gerador
            geradores.append(("Shopee", shopee_gerador(limite_shopee)))
        except Exception as e:
            logger.error("❌ Erro na Shopee: %s", e)

    logger.info("🔄 Iniciando envio intercalado...")

    ativas = sum(1 for _, g in geradores if g is not None)
    while ativas > 0:
        for i in range(len(geradores)):
            nome_mp, gerador = geradores[i]
            if gerador is None:
                continue

            try:
                oferta = next(gerador)
                logger.info("🚀 [%s] Preparando envio: %s", oferta["marketplace"], oferta["nome"])
                
                prod = oferta["payload"]["produtos"][0]
                if "preco_de" in prod:
                    logger.info("   De: R$%.2f Por: R$%.2f (-%s)", prod.get("preco_de", 0), prod["preco_por"], prod.get("desconto", ""))
                else:
                    logger.info("   Preço: R$%.2f", prod["preco_por"])

                if enviar_para_webhook(oferta["webhook"], oferta["payload"]):
                    registrar_envio(oferta["link"])
                    logger.info("✅ Produto enviado.")
                
                # Se ainda houver outros ativos para rodar ou no mesmo gerador, aguarda
                # para não enviar tudo num burst.
                delay = random.randint(30, 120)
                logger.info("⏳ Aguardando %ds...", delay)
                time.sleep(delay)

            except StopIteration:
                geradores[i] = (nome_mp, None)
                ativas = sum(1 for _, g in geradores if g is not None)

    logger.info("=" * 50)
    logger.info("✅ ClubedaCompraIA finalizado!")
    logger.info("=" * 50)


if __name__ == "__main__":
    main()
