import json
import os
import sys
import requests
import random
import time
import cloudinary
import cloudinary.uploader
from PIL import Image, ImageDraw, ImageFont
import cloudscraper
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# --- CONFIGURAÇÕES ---
cloudinary.config( 
  cloud_name = "djtljsfo9", 
  api_key = "257752383943486", 
  api_secret = "d9UX5G8-9Sg1fo1sOHID61p6o2Q",
  secure = True
)

GROQ_API_KEY = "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"
WEBHOOK_URL = "http://localhost:5678/webhook/4ec0995c-4644-4089-abc7-476381f2c680"

LIMITE_ENVIO_WEBHOOK = 10

CATEGORIAS_OFICIAIS = ["#Beleza", "#Casa", "#Tech", "#Maromba", "#Roupa", "#Pet", "#Livros", "#Brinquedos", "#Geral"]

COR_BORDA = (0, 102, 204 )
COR_FUNDO = (255, 255, 255, 255)

# --- WEBHOOK ---
def enviar_para_webhook(url, dados):
    try:
        response = requests.post(url, json=dados, timeout=15)
        print(f"Status Webhook: {response.status_code}")
    except Exception as e:
        print(f"Erro ao enviar para webhook: {e}")

# --- GROQ CLASSIFICATION ---
def classificar_produto(nome_produto):
    if not GROQ_API_KEY or not nome_produto:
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
        res = cloudinary.uploader.upload(caminho, folder="ofertas_amazon")
        return res["secure_url"]
    except Exception: return None

# --- SCRAPING COM SELENIUM ---
def buscar_ofertas_amazon(limite_total, keyword=None):
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
    driver = webdriver.Chrome(options=chrome_options)
    url = f"https://www.amazon.com.br/s?k={keyword.replace(' ', '+')}&s=exact-aware-popularity-rank" if keyword else "https://www.amazon.com.br/ofertas"
    results = []
    try:
        driver.get(url)
        time.sleep(10)
        while len(results) < limite_total:
            for _ in range(5):
                driver.execute_script("window.scrollBy(0, 1000);")
                time.sleep(1)
            soup = BeautifulSoup(driver.page_source, 'html.parser')
            cards = soup.select('div[data-testid="product-card"]') or soup.select('.a-section.a-spacing-base') or soup.select('.s-result-item[data-component-type="s-product-image"]')
            for card in cards:
                if len(results) >= limite_total: break
                try:
                    title_el = card.select_one('a[data-testid="product-card-link"]') or card.select_one('span[class*="ProductCard-module__title"]') or card.select_one('h2') or card.select_one('.a-link-normal span')
                    nome = title_el.get_text(strip=True) if title_el else ""
                    link_el = card.select_one('a[href*="/dp/"]') or card.select_one('a')
                    link = link_el.get('href') if link_el else ""
                    if link and not link.startswith('http'): link = "https://www.amazon.com.br" + link
                    if not link or any(r['permalink'] == link for r in results): continue
                    price_whole = card.select_one('.a-price-whole')
                    if not price_whole: continue
                    price_fraction = card.select_one('.a-price-fraction')
                    val_por = price_whole.get_text(strip=True).replace('.', '').replace(',', '')
                    val_frac = price_fraction.get_text(strip=True) if price_fraction else "00"
                    preco_por = float(f"{val_por}.{val_frac}")
                    price_de_el = card.select_one('.a-text-price span[aria-hidden="true"]') or card.select_one('.a-text-price')
                    preco_de = float(price_de_el.get_text(strip=True).replace('R$', '').replace('.', '').replace(',', '.').strip()) if price_de_el else preco_por
                    desconto = round(((preco_de - preco_por) / preco_de) * 100) if preco_de > preco_por else 0
                    img_el = card.select_one('img')
                    img_url = img_el.get('src') or img_el.get('data-src') if img_el else None
                    if preco_por and img_url:
                        results.append({"title": nome or "Produto Amazon", "permalink": link, "preco_de": preco_de, "preco_por": preco_por, "desconto": desconto, "thumbnail": img_url})
                except: continue
            if len(results) < limite_total:
                try:
                    next_button = None
                    for selector in ['li.a-last a', 'a.s-pagination-next', 'a[aria-label*="Próxima"]']:
                        try:
                            next_button = WebDriverWait(driver, 5).until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
                            if next_button: break
                        except: continue
                    if next_button:
                        driver.execute_script("arguments[0].scrollIntoView();", next_button)
                        time.sleep(1); next_button.click(); time.sleep(8)
                    else: break
                except: break
        return results
    except Exception as e: return results
    finally: driver.quit()

def processar_produtos(limite):
    keywords_maromba = ["creatina", "whey protein", "pre treino", "suplemento", "albumina", "bcaa"]
    kw = random.choice(keywords_maromba)
    produtos = buscar_ofertas_amazon(limite, keyword=kw)
    if not produtos: return
    for i, item in enumerate(produtos):
        try:
            nome, img_url = item["title"], item["thumbnail"]
            categoria = classificar_produto(nome)
            img_final = ""
            if img_url:
                temp, final = f"temp_amz_{random.randint(1000,9999)}.png", f"final_amz_{random.randint(1000,9999)}.jpg"
                if baixar_imagem(img_url, temp) and processar_imagem(temp, final): img_final = upload_cloudinary(final)
                if os.path.exists(temp): os.remove(temp)
                if os.path.exists(final): os.remove(final)
            if not img_final: continue

            if item["desconto"] <= 0:
                print(f"✅ [Amazon] {nome[:40]} | Preço: R${item['preco_por']}")
                oferta = {"nome": nome, "imagem": img_final, "categoria": categoria, "preco_por": item["preco_por"], "link": item["permalink"], "sem_desconto": True}
            else:
                print(f"✅ [Amazon] {nome[:40]} | De: R${item['preco_de']} Por: R${item['preco_por']} (-{item['desconto']}%)")
                oferta = {"nome": nome, "imagem": img_final, "categoria": categoria, "preco_de": item["preco_de"], "preco_por": item["preco_por"], "desconto": item["desconto"], "link": item["permalink"]}
            enviar_para_webhook(WEBHOOK_URL, {"produtos": [oferta]})
            if i < len(produtos) - 1: time.sleep(random.randint(30, 120))
        except Exception as e: print(f"Erro: {e}")

if __name__ == "__main__":
    limite = LIMITE_ENVIO_WEBHOOK
    if len(sys.argv) > 1:
        try: limite = int(sys.argv[1])
        except: pass
    processar_produtos(limite)
