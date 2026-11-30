import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from logbase import criar_banco, listar_eventos, salvar_falha
from logscope import analisar, top_ips

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "logscope.py"
SAMPLE = RAIZ / "sample_logs" / "auth.log"


def escrever_log(pasta, *linhas):
    caminho = pasta / "teste.log"
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return str(caminho)


# ---------------------------------------------------------------- detecção

@pytest.mark.parametrize(
    "linha, tipo, usuario, ip",
    [
        (
            "Oct 21 08:12:03 pc sshd[1]: Failed password for root from 203.0.113.45 port 22 ssh2",
            "failed_password", "root", "203.0.113.45",
        ),
        (
            "Oct 21 08:12:03 pc sshd[1]: Failed password for root from 2001:db8::1 port 22 ssh2",
            "failed_password", "root", "2001:db8::1",
        ),
        (
            "Oct 21 08:12:18 pc sshd[1]: Failed password for invalid user admin from 198.51.100.22 port 22 ssh2",
            "failed_password", "admin", "198.51.100.22",
        ),
        (
            "Oct 21 10:00:05 pc sshd[1]: Failed publickey for bob from 198.51.100.9 port 22 ssh2",
            "failed_publickey", "bob", "198.51.100.9",
        ),
        (
            "Oct 21 10:00:01 pc sshd[1]: Invalid user teste from 198.51.100.9 port 22",
            "invalid_user", "teste", "198.51.100.9",
        ),
    ],
    ids=["senha-ipv4", "senha-ipv6", "senha-usuario-invalido", "publickey", "invalid-user"],
)
def test_detecta_cada_tipo_de_evento(tmp_path, linha, tipo, usuario, ip):
    eventos = analisar(escrever_log(tmp_path, linha))

    assert len(eventos) == 1
    assert eventos[0]["tipo"] == tipo
    assert eventos[0]["usuario"] == usuario
    assert eventos[0]["ip"] == ip


def test_extrai_o_timestamp(tmp_path):
    linha = "Oct 21 08:12:03 pc sshd[1]: Failed password for root from 203.0.113.45 port 22 ssh2"
    eventos = analisar(escrever_log(tmp_path, linha))

    assert eventos[0]["timestamp"] == "Oct 21 08:12:03"


@pytest.mark.parametrize(
    "linha",
    [
        "Oct 21 08:15:00 pc sshd[1]: Accepted publickey for pablo from 192.168.0.10 port 22 ssh2",
        "Oct 21 08:15:00 pc sshd[1]: Accepted password for pablo from 192.168.0.10 port 22 ssh2",
        "Oct 21 08:15:00 pc CRON[99]: pam_unix(cron:session): session opened for user root",
        "uma linha qualquer que não é de log",
    ],
    ids=["login-chave-ok", "login-senha-ok", "cron", "lixo"],
)
def test_ignora_o_que_nao_e_tentativa_suspeita(tmp_path, linha):
    assert analisar(escrever_log(tmp_path, linha)) == []


# ----------------------------------------------------------------- ranking

def test_ranking_ordena_do_maior_para_o_menor(tmp_path):
    log = escrever_log(
        tmp_path,
        "Oct 21 08:00:01 pc sshd[1]: Failed password for root from 10.0.0.1 port 1 ssh2",
        "Oct 21 08:00:02 pc sshd[1]: Failed password for root from 10.0.0.2 port 2 ssh2",
        "Oct 21 08:00:03 pc sshd[1]: Failed password for root from 10.0.0.2 port 3 ssh2",
    )

    assert top_ips(analisar(log)) == [("10.0.0.2", 2), ("10.0.0.1", 1)]


def test_ranking_nao_conta_invalid_user_em_dobro(tmp_path):
    # O sshd registra DUAS linhas para a mesma tentativa com usuário inexistente.
    log = escrever_log(
        tmp_path,
        "Oct 21 10:00:01 pc sshd[7]: Invalid user teste from 198.51.100.9 port 22",
        "Oct 21 10:00:02 pc sshd[7]: Failed password for invalid user teste from 198.51.100.9 port 22 ssh2",
    )
    eventos = analisar(log)

    assert len(eventos) == 2                       # os dois eventos são guardados...
    assert top_ips(eventos) == [("198.51.100.9", 1)]  # ...mas a tentativa conta uma vez


# ------------------------------------------------------------------- banco

def _log_de_exemplo(tmp_path):
    return escrever_log(
        tmp_path,
        "Oct 21 08:00:01 pc sshd[1]: Failed password for root from 10.0.0.1 port 1 ssh2",
        "Oct 21 08:00:02 pc sshd[1]: Failed publickey for bob from 10.0.0.2 port 2 ssh2",
        "Oct 21 08:00:03 pc sshd[2]: Invalid user x from 10.0.0.3 port 3",
    )


def _eventos_de_exemplo(tmp_path):
    return analisar(_log_de_exemplo(tmp_path))


def test_banco_grava_o_tipo_real_do_evento(tmp_path):
    conexao = criar_banco(str(tmp_path / "t.db"))
    for evento in _eventos_de_exemplo(tmp_path):
        salvar_falha(conexao, evento)
    conexao.commit()

    tipos = sorted(linha[1] for linha in listar_eventos(conexao))
    assert tipos == ["failed_password", "failed_publickey", "invalid_user"]
    conexao.close()


def test_banco_nao_duplica_eventos_repetidos(tmp_path):
    conexao = criar_banco(str(tmp_path / "t.db"))
    eventos = _eventos_de_exemplo(tmp_path)

    for _ in range(2):                              # mesmo log, duas vezes
        for evento in eventos:
            salvar_falha(conexao, evento)
        conexao.commit()

    assert len(listar_eventos(conexao)) == 3
    conexao.close()


# --------------------------------------------- linha de comando (programa real)

def rodar(args, pasta):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=pasta, capture_output=True, text=True,
    )


def test_arquivo_inexistente_da_mensagem_clara_e_codigo_1(tmp_path):
    resultado = rodar(["nao_existe.log"], tmp_path)

    assert resultado.returncode == 1
    assert "não encontrado" in resultado.stderr
    assert "Traceback" not in resultado.stderr


def test_sem_argumento_mostra_uso_e_codigo_1(tmp_path):
    resultado = rodar([], tmp_path)

    assert resultado.returncode == 1
    assert "Uso:" in resultado.stdout


def test_rodar_duas_vezes_o_mesmo_log_nao_duplica_no_banco(tmp_path):
    log = _log_de_exemplo(tmp_path)

    for _ in range(2):
        assert rodar([log], tmp_path).returncode == 0

    total = sqlite3.connect(tmp_path / "logscope.db").execute(
        "SELECT COUNT(*) FROM events"
    ).fetchone()[0]
    assert total == 3


def test_log_de_exemplo_do_repositorio_e_analisado():
    eventos = analisar(str(SAMPLE))

    assert len(eventos) >= 1
    assert all(e["ip"] and e["usuario"] for e in eventos)
