import json
import os
import requests
import random
import time
import re
from PIL import Image
from playwright.sync_api import sync_playwright
import cloudinary
import cloudinary.uploader

# --- CONFIG ---
cloudinary.config(
    cloud_name="djtljsfo9",
    api_key="257752383943486",
    api_secret="d9UX5G8-9Sg1fo1sOHID61p6o2Q",
    secure=True
)

GROQ_API_KEY = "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"

WEBHOOK_URL = "http://localhost:5678/webhook/54d06bc3-8db5-409c-ad7f-2329d55f24b2"
LIMITE_ENVIO_WEBHOOK = 5

COR_BORDA = (0, 102, 204)
COR_FUNDO = (255, 255, 255, 255)

# --- FALLBACK ---
def classificar_produto(nome):
    if not nome: return "#Geral"
    n = nome.lower()
    if any(k in n for k in ["whey", "creatina", "bcaa", "suplemento"]): return "#Maromba"
    if any(k in n for k in ["camisa", "calça", "tênis"]): return "#Roupa"
    if any(k in n for k in ["fone", "notebook", "celular", "monitor"]): return "#Tech"
    if any(k in n for k in ["shampoo", "perfume"]): return "#Beleza"
    if any(k in n for k in ["geladeira", "fogão"]): return "#Casa"
    return "#Geral"

# 🤖 GROQ
def classificar_com_ia(nome):
    try:
        prompt = f"""
Classifique o produto em UMA categoria:

#Tech
#Roupa
#Casa
#Beleza
#Maromba
#Geral

Produto:
{nome}

Responda somente com a categoria.
"""

        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "llama-3.1-8b-instant",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2
            },
            timeout=15
        )

        data = response.json()

        # 🔥 DEBUG (ESSENCIAL)
        if "choices" not in data:
            print("⚠️ Resposta inválida da IA:", data)
            return classificar_produto(nome)

        categoria = data["choices"][0]["message"]["content"].strip()

        categorias_validas = ["#Tech", "#Roupa", "#Casa", "#Beleza", "#Maromba", "#Geral"]

        if categoria in categorias_validas:
            return categoria

        # fallback se IA viajar
        return classificar_produto(nome)

    except Exception as e:
        print(f"⚠️ IA falhou: {e}")
        return classificar_produto(nome)

# --- UTIL ---
def enviar_para_webhook(url, dados):
    try:
        response = requests.post(url, json=dados, timeout=10)
        print(f"Status Webhook: {response.status_code}")
    except Exception as e:
        print(f"Erro Webhook: {e}")

def baixar_imagem(url, caminho):
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        if r.status_code == 200:
            with open(caminho, "wb") as f:
                f.write(r.content)
            return True
    except:
        pass
    return False

def processar_imagem(entrada, saida):
    try:
        img = Image.open(entrada).convert("RGBA")
        borda = Image.new("RGBA", (1080, 1080), COR_BORDA)
        fundo = Image.new("RGBA", (960, 960), COR_FUNDO)

        img.thumbnail((940, 940))
        pos = ((960 - img.width)//2, (960 - img.height)//2)

        fundo.paste(img, pos, img if img.mode == 'RGBA' else None)
        borda.paste(fundo, (60, 60))

        borda.convert("RGB").save(saida, "JPEG", quality=95)
        return True
    except:
        return False

def upload_cloudinary(caminho):
    try:
        res = cloudinary.uploader.upload(caminho, folder="ofertas_ml")
        return res["secure_url"]
    except:
        return None

# 🔥 EXTRAÇÃO CORRETA DE PREÇO
def extrair_precos(item):
    precos = []

    blocos = item.locator(".andes-money-amount").all()

    for bloco in blocos:
        try:
            inteiro_el = bloco.locator(".andes-money-amount__fraction").first
            centavos_el = bloco.locator(".andes-money-amount__cents").first

            if inteiro_el.count() == 0:
                continue

            inteiro = inteiro_el.inner_text().replace(".", "").strip()

            centavos = "00"
            if centavos_el.count():
                centavos = centavos_el.inner_text().strip()

            valor = float(f"{inteiro}.{centavos}")

            # ⚠️ ignora valores muito baixos (parcelamento)
            if valor < 100:
                continue

            precos.append(valor)

        except:
            continue

    return precos

# --- SCRAPING ---
def buscar_ofertas():
    print("🔥 Buscando ofertas reais...")
    produtos = []

    url = "https://www.mercadolivre.com.br/ofertas"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(user_agent="Mozilla/5.0")
        page = context.new_page()

        try:
            page.goto(url, timeout=60000)
            page.wait_for_timeout(8000)

            for _ in range(6):
                page.mouse.wheel(0, random.randint(800, 1500))
                page.wait_for_timeout(random.randint(1000, 2000))

            items = page.locator("div.ui-search-result__wrapper, div.poly-card").all()
            print(f"📦 Encontrados: {len(items)}")

            for item in items:
                try:
                    titulo_el = item.locator("h2, .poly-component__title").first
                    if titulo_el.count() == 0:
                        continue

                    titulo = titulo_el.inner_text().strip()

                    precos = extrair_precos(item)
                    if not precos:
                        continue

                    preco_por = min(precos)
                    preco_de = max(precos)

                    if preco_por == preco_de:
                        preco_de = None

                    link = item.locator("a").first.get_attribute("href")

                    img_el = item.locator("img").first
                    img_url = img_el.get_attribute("data-src") or img_el.get_attribute("src")

                    desconto_el = item.locator(
                        ".ui-search-price__discount, .andes-money-amount__discount"
                    ).first

                    desconto = desconto_el.inner_text().strip() if desconto_el.count() else None

                    produtos.append({
                        "titulo": titulo,
                        "link": link,
                        "preco_de": round(preco_de, 2) if preco_de else None,
                        "preco_por": preco_por,
                        "desconto": desconto,
                        "imagem_original": img_url
                    })

                    if len(produtos) >= 20:
                        break

                except:
                    continue

        except Exception as e:
            print(f"Erro: {e}")

        finally:
            browser.close()

    print(f"✅ {len(produtos)} produtos coletados")
    return produtos

# --- PROCESSAMENTO ---
def processar_produtos(limite):
    lista = buscar_ofertas()

    if not lista:
        print("Nenhum produto encontrado.")
        return

    enviados = 0

    for item in lista:
        if enviados >= limite:
            break

        t_file = f"t_{int(time.time())}.jpg"
        f_file = f"f_{int(time.time())}.jpg"

        try:
            cat = classificar_com_ia(item['titulo'])

            if baixar_imagem(item['imagem_original'], t_file):
                if processar_imagem(t_file, f_file):
                    img_cloud = upload_cloudinary(f_file)

                    if img_cloud:
                        oferta = {
                            "titulo": item['titulo'],
                            "imagem": img_cloud,
                            "preco_de": item['preco_de'],
                            "preco_por": item['preco_por'],
                            "desconto": item['desconto'],
                            "categoria": cat,
                            "link": item['link']
                        }

                        print(f"🚀 {oferta['titulo'][:50]} - R$ {oferta['preco_por']}")

                        enviar_para_webhook(
                            WEBHOOK_URL,
                            {"produtos": [oferta]}
                        )

                        enviados += 1
                        delay = random.randint(120, 300)  # 2 a 5 minutos (em segundos)
                        print(f"⏳ Aguardando {delay} segundos para próximo envio...")
                        time.sleep(delay)

        except Exception as e:
            print(f"Erro: {e}")

        finally:
            for f in [t_file, f_file]:
                if os.path.exists(f):
                    os.remove(f)

# --- RUN ---
if __name__ == "__main__":
    processar_produtos(LIMITE_ENVIO_WEBHOOK)