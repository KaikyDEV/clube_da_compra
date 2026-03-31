from playwright.sync_api import sync_playwright

def get_ml_html():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        page.goto("https://www.mercadolivre.com.br/ofertas", timeout=60000)
        page.wait_for_timeout(5000)
        
        cards = page.locator("div.poly-card").all()
        if not cards:
            cards = page.locator("div.ui-search-result__wrapper").all()
        
        if cards:
            html = cards[0].inner_html()
            with open("ml_card.html", "w", encoding="utf-8") as f:
                f.write(html)
            print("Card saved to ml_card.html")
        else:
            print("No cards found")
        browser.close()

if __name__ == "__main__":
    get_ml_html()
