import json
from scrapers.mercadolivre import buscar_ofertas

ofertas = buscar_ofertas(5)
for o in ofertas:
    print(o["nome"], "-", o["preco_por"])

with open("ml_test_result.json", "w", encoding="utf-8") as f:
    json.dump(ofertas, f, indent=2, ensure_ascii=False)
