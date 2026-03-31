import json
import os
import logging

logger = logging.getLogger(__name__)

HISTORY_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "history.json")


def _carregar_historico() -> set:
    """Carrega links já enviados do arquivo de histórico."""
    try:
        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
    except Exception as e:
        logger.warning("Erro ao carregar histórico: %s", e)
    return set()


def _salvar_historico(links: set):
    """Salva links no arquivo de histórico."""
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(list(links), f, ensure_ascii=False)
    except Exception as e:
        logger.warning("Erro ao salvar histórico: %s", e)


def ja_enviado(link: str) -> bool:
    """Verifica se o produto já foi enviado anteriormente."""
    historico = _carregar_historico()
    return link in historico


def registrar_envio(link: str):
    """Registra um link como enviado."""
    historico = _carregar_historico()
    historico.add(link)
    _salvar_historico(historico)


def limpar_historico():
    """Remove o arquivo de histórico."""
    if os.path.exists(HISTORY_FILE):
        os.remove(HISTORY_FILE)
        logger.info("Histórico limpo.")
