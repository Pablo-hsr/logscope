import re
import sys
from collections import Counter

from logbase import criar_banco, salvar_falha, listar_eventos

TIMESTAMP = r"^(?P<timestamp>\w{3}\s+\d+\s+\d{2}:\d{2}:\d{2})\s+"
IP = r"(?P<ip>[0-9a-fA-F:.]+)"  # IPv4 e IPv6

PADROES = {
    "failed_password": re.compile(
        TIMESTAMP
        + r".*Failed password for (?:invalid user )?(?P<usuario>\S+) from "
        + IP
    ),
    "failed_publickey": re.compile(
        TIMESTAMP
        + r".*Failed publickey for (?:invalid user )?(?P<usuario>\S+) from "
        + IP
    ),
    "invalid_user": re.compile(
        TIMESTAMP + r".*Invalid user (?P<usuario>\S+) from " + IP
    ),
}


def analisar(caminho):
    eventos = []

    with open(caminho, "r", encoding="utf-8") as arquivo:
        for linha in arquivo:
            for tipo, padrao in PADROES.items():
                resultado = padrao.search(linha)
                if resultado:
                    eventos.append({
                        "tipo": tipo,
                        "timestamp": resultado.group("timestamp"),
                        "usuario": resultado.group("usuario"),
                        "ip": resultado.group("ip"),
                        "linha": linha.strip(),
                    })
                    break

    return eventos


def top_ips(eventos, limite=10):
    # "invalid_user" fica de fora: o sshd registra essa linha E a de
    # "Failed password" para a mesma tentativa, e contaria em dobro.
    contador = Counter(e["ip"] for e in eventos if e["tipo"] != "invalid_user")
    return contador.most_common(limite)


def main():
    if len(sys.argv) < 2:
        print("Uso: python3 logscope.py <arquivo_log>")
        sys.exit(1)

    try:
        eventos = analisar(sys.argv[1])
    except FileNotFoundError:
        print(f"Erro: arquivo '{sys.argv[1]}' não encontrado.", file=sys.stderr)
        sys.exit(1)
    except PermissionError:
        print(
            f"Erro: sem permissão para ler '{sys.argv[1]}'. Tente com sudo.",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"Eventos suspeitos encontrados: {len(eventos)}")
    for tipo, total in Counter(e["tipo"] for e in eventos).most_common():
        print(f"- {tipo}: {total}")

    print()
    for e in eventos:
        print(
            f"- Data: {e['timestamp']} | "
            f"Tipo: {e['tipo']} | "
            f"Usuario: {e['usuario']} | "
            f"IP: {e['ip']}"
        )

    print("\nIPs com mais tentativas de falhas: ")
    for ip, total in top_ips(eventos):
        print(f"- {ip}: {total} tentativa(s)")

    if eventos:
        conexao = criar_banco()
        for e in eventos:
            salvar_falha(conexao, e)
        conexao.commit()

        print("\nEventos salvos no banco: ")
        for evento in listar_eventos(conexao):
            print(evento)

        conexao.close()


if __name__ == "__main__":
    main()