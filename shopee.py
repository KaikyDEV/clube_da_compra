import json
import os
import sys
import requests
import random
import time
import hashlib
import cloudinary
import cloudinary.uploader
from PIL import Image, ImageDraw, ImageFont
import cloudscraper

# --- CONFIGURAÇÕES ---
cloudinary.config(
    cloud_name="djtljsfo9",
    api_key="257752383943486",
    api_secret="d9UX5G8-9Sg1fo1sOHID61p6o2Q",
    secure=True
)

GROQ_API_KEY = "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"
WEBHOOK_URL = "http://localhost:5678/webhook/f01aaec1-aea9-40dc-9cec-30c4029342af"

LIMITE_ENVIO_WEBHOOK = 10

CATEGORIAS_OFICIAIS = ["#Beleza", "#Casa", "#Tech", "#Maromba", "#Roupa", "#Pet", "#Livros", "#Brinquedos", "#Geral"]

COR_BORDA = (0, 102, 204)
COR_FUNDO = (255, 255, 255, 255)

# --- SHOPEE AFFILIATE API ---
SHOPEE_APP_ID = "18303201031"
SHOPEE_SECRET = "FDBQUY5JKMQZJO6S6PLFKLKY7WZODIKD"
SHOPEE_AFFILIATE_URL = "https://open-api.affiliate.shopee.com.br/graphql"

# --- WEBHOOK ---
def enviar_para_webhook(url, dados):
    try:
        response = requests.post(url, json=dados, timeout=15)
        print(f"Status Webhook: {response.status_code}")
    except Exception as e:
        print(f"Erro ao enviar para webhook: {e}")

def gerar_assinatura_shopee(app_id, secret, timestamp, payload_str):
    factor = app_id + str(timestamp) + payload_str + secret
    return hashlib.sha256(factor.encode("utf-8")).hexdigest()

def buscar_produtos_shopee(keyword=None, page=0, limit=50, list_type=0, sort_type=5):
    query_body = (
        'productOfferV2('
        f'listType:{list_type},'
        f'sortType:{sort_type},'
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

    timestamp = int(time.time())
    signature = gerar_assinatura_shopee(SHOPEE_APP_ID, SHOPEE_SECRET, timestamp, query)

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
                print(f"[Shopee API] Erro retornado: {data['errors']}")
                return []
            nodes = data.get("data", {}).get("productOfferV2", {}).get("nodes", [])
            return nodes
        else:
            print(f"[Shopee API] Status {response.status_code}: {response.text[:200]}")
            return []
    except Exception as e:
        print(f"[Shopee API] Exceção: {e}")
        return []

# --- GROQ CLASSIFICATION ---
def classificar_produto(nome_produto):
    if not GROQ_API_KEY:
        return "#Geral"
    keywords_maromba = ["creatina", "whey", "pre-treino", "suplemento", "albumina", "hipercalorico", "bcaa", "glutamina", "multivitaminico", "termogenico", "omega 3"]
    if any(k in nome_produto.lower() for k in keywords_maromba):
        return "#Maromba"
        
    prompt_sistema = f"Classifique o produto em UMA categoria: {', '.join(CATEGORIAS_OFICIAIS)}."
    try:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [{"role": "system", "content": prompt_sistema}, {"role": "user", "content": nome_produto}],
            "temperature": 0, "max_tokens": 10
        }
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        if response.status_code == 200:
            categoria = response.json()["choices"][0]["message"]["content"].strip()
            for cat in CATEGORIAS_OFICIAIS:
                if cat.lower() in categoria.lower(): return cat
        return "#Geral"
    except Exception: return "#Geral"

# --- IMAGEM ---
def baixar_imagem(url, caminho):
    try:
        if url.startswith("data:image"): return False
        scraper = cloudscraper.create_scraper()
        r = scraper.get(url, timeout=15)
        if r.status_code == 200:
            with open(caminho, "wb") as f: f.write(r.content)
            return True
    except Exception: return False
    return False

def processar_imagem(entrada, saida):
    try:
        img = Image.open(entrada).convert("RGBA")
        LARGURA_FINAL, ALTURA_FINAL, ESPESSURA_BORDA = 1080, 1080, 60
        borda = Image.new("RGBA", (LARGURA_FINAL, ALTURA_FINAL), COR_BORDA)
        fundo_interno = Image.new("RGBA", (LARGURA_FINAL - (ESPESSURA_BORDA * 2), ALTURA_FINAL - (ESPESSURA_BORDA * 2)), COR_FUNDO)
        padding = 5 
        max_width = fundo_interno.width - (padding * 2)
        max_height = fundo_interno.height - (padding * 2)
        img_w, img_h = img.size
        ratio = min(max_width / img_w, max_height / img_h)
        new_size = (int(img_w * ratio), int(img_h * ratio))
        img = img.resize(new_size, Image.Resampling.LANCZOS)
        pos_x = (fundo_interno.width - img.width) // 2
        pos_y = (fundo_interno.height - img.height) // 2
        fundo_interno.paste(img, (pos_x, pos_y), img if img.mode == "RGBA" else None)
        borda.paste(fundo_interno, (ESPESSURA_BORDA, ESPESSURA_BORDA))
        draw = ImageDraw.Draw(borda)
        try: fonte = ImageFont.truetype("/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf", 45)
        except Exception: fonte = ImageFont.load_default()
        draw.text((ESPESSURA_BORDA // 2, ALTURA_FINAL - (ESPESSURA_BORDA // 2) - 25), "@clubedacompra.br", fill=(255, 255, 255), font=fonte)
        texto_dir = "CLUBE DA COMPRA"
        try: tw = draw.textlength(texto_dir, font=fonte)
        except Exception: tw = 400
        draw.text((LARGURA_FINAL - tw - (ESPESSURA_BORDA // 2), ALTURA_FINAL - (ESPESSURA_BORDA // 2) - 25), texto_dir, fill=(255, 255, 255), font=fonte)
        borda.convert("RGB").save(saida, "JPEG", quality=95)
        return True
    except Exception: return False

def upload_cloudinary(caminho):
    try:
        res = cloudinary.uploader.upload(caminho, folder="ofertas_shopee")
        return res["secure_url"]
    except Exception: return None

# --- BUSCA E NORMALIZAÇÃO DE OFERTAS ---
def buscar_ofertas_paginadas(limite_total, keywords=None):
    results = []
    if not keywords:
        keywords = ["creatina", "whey protein", "pre treino", "suplemento", "maromba", "academia"]
    
    for kw in keywords:
        if len(results) >= limite_total: break
        pagina = 0
        while len(results) < limite_total:
            nodes = buscar_produtos_shopee(keyword=kw, page=pagina, limit=50, list_type=0, sort_type=5)
            if not nodes: break
            for node in nodes:
                if len(results) >= limite_total: break
                try:
                    nome = node.get("productName", "")
                    img_url = node.get("imageUrl", "")
                    link_afiliado = node.get("offerLink", "") or node.get("productLink", "")
                    if not nome or not img_url or not link_afiliado: continue
                    if any(r['permalink'] == link_afiliado for r in results): continue
                    try: preco_por = float(node.get("price") or node.get("priceMin") or 0)
                    except Exception: preco_por = 0.0
                    if preco_por <= 0: continue
                    try: desconto = int(node.get("priceDiscountRate", 0))
                    except Exception: desconto = 0
                    if desconto > 0 and desconto < 100:
                        preco_de = preco_por / (1 - (desconto / 100))
                    else:
                        try: preco_de = float(node.get("priceMax") or preco_por)
                        except Exception: preco_de = preco_por
                    if preco_de < preco_por: preco_de = preco_por
                    desconto = round(((preco_de - preco_por) / preco_de) * 100) if preco_de > preco_por else 0
                    results.append({
                        "title": nome, "permalink": link_afiliado, "preco_de": round(preco_de, 2),
                        "preco_por": round(preco_por, 2), "desconto": desconto, "thumbnail": img_url,
                    })
                except Exception: continue
            pagina += 1
            if pagina > 2: break
    return results

def processar_produtos(limite):
    keywords_maromba = ["creatina", "whey protein", "pre treino", "suplemento", "albumina", "bcaa", "termogenico"]
    produtos = buscar_ofertas_paginadas(limite, keywords=keywords_maromba)
    if not produtos: return
    for i, item in enumerate(produtos):
        try:
            nome, img_url = item["title"], item["thumbnail"]
            categoria = classificar_produto(nome)
            img_final = ""
            if img_url:
                temp, final = f"temp_shopee_{random.randint(1000, 9999)}.png", f"final_shopee_{random.randint(1000, 9999)}.jpg"
                if baixar_imagem(img_url, temp) and processar_imagem(temp, final):
                    img_final = upload_cloudinary(final)
                if os.path.exists(temp): os.remove(temp)
                if os.path.exists(final): os.remove(final)
            if not img_final: continue
            
            # Filtro de 0% de desconto
            if item["desconto"] <= 0:
                print(f"✅ {nome[:30]} | Preço: R${item['preco_por']:.2f}")
                oferta = {
                    "nome": nome, "imagem": img_final, "categoria": categoria,
                    "preco_por": item["preco_por"], "link": item["permalink"],
                    "sem_desconto": True
                }
            else:
                print(f"✅ {nome[:30]} | De: R${item['preco_de']:.2f} Por: R${item['preco_por']:.2f} (-{item['desconto']}%)")
                oferta = {
                    "nome": nome, "imagem": img_final, "categoria": categoria,
                    "preco_de": item["preco_de"], "preco_por": item["preco_por"],
                    "desconto": item["desconto"], "link": item["permalink"]
                }
            enviar_para_webhook(WEBHOOK_URL, {"produtos": [oferta]})
            if i < len(produtos) - 1: time.sleep(random.randint(30, 120))
        except Exception as e: print(f"Erro: {e}")

if __name__ == "__main__":
    limite = LIMITE_ENVIO_WEBHOOK
    if len(sys.argv) > 1:
        try: limite = int(sys.argv[1])
        except Exception: pass
    processar_produtos(limite)
