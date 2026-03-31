import os
from dotenv import load_dotenv
import cloudinary

load_dotenv()

# --- Cloudinary ---
cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True
)

# --- Groq (IA) ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = "llama-3.3-70b-versatile"

# --- Shopee Affiliate ---
SHOPEE_APP_ID = os.getenv("SHOPEE_APP_ID", "")
SHOPEE_SECRET = os.getenv("SHOPEE_SECRET", "")
SHOPEE_AFFILIATE_URL = "https://open-api.affiliate.shopee.com.br/graphql"

# --- Webhooks ---
WEBHOOK_ML = os.getenv("WEBHOOK_ML", "")
WEBHOOK_AMAZON = os.getenv("WEBHOOK_AMAZON", "")
WEBHOOK_SHOPEE = os.getenv("WEBHOOK_SHOPEE", "")

# --- Imagem ---
COR_BORDA = (0, 102, 204)
COR_FUNDO = (255, 255, 255, 255)
LARGURA_FINAL = 1080
ALTURA_FINAL = 1080
ESPESSURA_BORDA = 60

# --- Categorias ---
CATEGORIAS_OFICIAIS = [
    "#Beleza", "#Casa", "#Tech", "#Maromba",
    "#Roupa", "#Pet", "#Livros", "#Brinquedos", "#Geral"
]

# --- Limites ---
LIMITE_ENVIO_PADRAO = 10
