import logging
import requests
from core.config import GROQ_API_KEY, GROQ_MODEL, CATEGORIAS_OFICIAIS

logger = logging.getLogger(__name__)

# --- Keywords para fallback rápido (sem chamar IA) ---
KEYWORDS_MAP = {
    "#Maromba": ["creatina", "whey", "pre-treino", "pre treino", "suplemento",
                 "albumina", "hipercalorico", "bcaa", "glutamina",
                 "multivitaminico", "termogenico", "omega 3"],
    "#Tech":   ["fone", "notebook", "celular", "monitor", "tablet", "mouse",
                "teclado", "headset", "ssd", "placa de video"],
    "#Roupa":  ["camisa", "calça", "tênis", "camiseta", "jaqueta", "vestido",
                "bermuda", "meia", "sapato"],
    "#Beleza": ["shampoo", "perfume", "maquiagem", "batom", "hidratante",
                "protetor solar", "condicionador"],
    "#Casa":   ["geladeira", "fogão", "microondas", "aspirador", "panela",
                "ventilador", "ar condicionado"],
    "#Pet":    ["ração", "coleira", "petisco", "areia gato", "comedouro"],
    "#Livros": ["livro", "box livros", "kindle", "mangá"],
    "#Brinquedos": ["brinquedo", "lego", "boneca", "carrinho", "nerf"],
}


def classificar_por_keywords(nome: str) -> str | None:
    """Tenta classificar pelo nome usando keywords. Retorna None se não encontrar."""
    n = nome.lower()
    for categoria, keywords in KEYWORDS_MAP.items():
        if any(k in n for k in keywords):
            return categoria
    return None


def classificar_com_ia(nome: str) -> str:
    """Classifica usando a API Groq. Retorna '#Geral' se falhar."""
    if not GROQ_API_KEY:
        return "#Geral"

    prompt = f"Classifique o produto em UMA categoria: {', '.join(CATEGORIAS_OFICIAIS)}."

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": GROQ_MODEL,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": nome}
                ],
                "temperature": 0,
                "max_tokens": 10
            },
            timeout=15
        )

        if response.status_code != 200:
            logger.warning("Groq retornou status %d", response.status_code)
            return "#Geral"

        data = response.json()
        if "choices" not in data:
            logger.warning("Resposta inválida da IA: %s", data)
            return "#Geral"

        resultado = data["choices"][0]["message"]["content"].strip()

        for cat in CATEGORIAS_OFICIAIS:
            if cat.lower() in resultado.lower():
                return cat

        return "#Geral"

    except Exception as e:
        logger.warning("Falha na classificação IA: %s", e)
        return "#Geral"


def classificar_produto(nome: str) -> str:
    """Classificação principal: tenta keywords primeiro, depois IA, fallback '#Geral'."""
    if not nome:
        return "#Geral"

    # Tentativa rápida por keywords
    resultado = classificar_por_keywords(nome)
    if resultado:
        return resultado

    # Chamada IA
    return classificar_com_ia(nome)
