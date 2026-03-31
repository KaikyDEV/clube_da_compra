"""
ClubedaCompraIA - Bot Automatico
Roda ML + Amazon + Shopee em loop.

Uso:
  python rodar_bot.py
  python rodar_bot.py --intervalo 1800 --limite 3
"""
import argparse
import time
import subprocess
import sys
from datetime import datetime


def rodar_ciclo(limite):
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Iniciando ciclo...")
    print()

    # Limpa historico para pegar ofertas novas
    subprocess.run([sys.executable, "run.py", "--limpar"], cwd=".")

    # Roda todos os marketplaces
    subprocess.run([sys.executable, "run.py", "--limite", str(limite)], cwd=".")

    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Ciclo finalizado!")


def main():
    parser = argparse.ArgumentParser(description="ClubedaCompraIA - Bot Automatico")
    parser.add_argument("--intervalo", type=int, default=3600,
                        help="Intervalo entre ciclos em segundos (padrao: 3600 = 1h)")
    parser.add_argument("--limite", type=int, default=5,
                        help="Produtos por marketplace (padrao: 5)")
    args = parser.parse_args()

    print("=" * 50)
    print("  ClubedaCompraIA - Bot Automatico")
    print(f"  Intervalo: {args.intervalo}s | Limite: {args.limite}")
    print("=" * 50)

    while True:
        try:
            rodar_ciclo(args.limite)
            print(f"\nProximo ciclo em {args.intervalo} segundos...")
            time.sleep(args.intervalo)
        except KeyboardInterrupt:
            print("\n\nBot encerrado pelo usuario.")
            break
        except Exception as e:
            print(f"\nErro no ciclo: {e}")
            print("Tentando novamente em 60 segundos...")
            time.sleep(60)


if __name__ == "__main__":
    main()
