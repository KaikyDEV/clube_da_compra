import logging
import requests

logger = logging.getLogger(__name__)


def enviar_para_webhook(url: str, dados: dict) -> bool:
    """Envia dados para o webhook e retorna True se teve sucesso."""
    if not url:
        logger.warning("URL do webhook não configurada.")
        return False

    try:
        response = requests.post(url, json=dados, timeout=15)
        if response.status_code < 300:
            logger.info("Webhook OK (status %d)", response.status_code)
            return True
        else:
            logger.warning("Webhook retornou status %d", response.status_code)
            return False
    except Exception as e:
        logger.error("Erro ao enviar para webhook: %s", e)
        return False
