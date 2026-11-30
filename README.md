# LogScope

[![Testes](https://github.com/Pablo-hsr/logscope/actions/workflows/tests.yml/badge.svg)](https://github.com/Pablo-hsr/logscope/actions/workflows/tests.yml)

Analisador de logs de autenticação SSH escrito em Python. Lê um arquivo `auth.log`, identifica tentativas de acesso suspeitas, mostra quais IPs mais tentaram e guarda os eventos em um banco SQLite para consultas posteriores.

## Funcionalidades

- Detecta três tipos de evento: senha incorreta, chave pública recusada e usuário inexistente
- Suporta endereços IPv4 e IPv6
- Extrai data/hora, usuário e IP de cada evento
- Mostra um resumo por tipo de evento e o ranking de IPs com mais tentativas
- Salva os eventos em SQLite (`logscope.db`); rodar o mesmo log mais de uma vez não duplica os registros
- Mostra mensagens claras quando o arquivo não existe ou não pode ser lido

## Requisitos

- Python 3.9 ou superior
- Nenhuma dependência externa (usa apenas a biblioteca padrão: `re`, `sys`, `sqlite3`, `collections`)

## Como usar

```bash
git clone https://github.com/Pablo-hsr/logscope.git
cd logscope
python3 logscope.py sample_logs/auth.log
```

Para analisar o log do seu próprio sistema (normalmente exige permissão de leitura):

```bash
sudo python3 logscope.py /var/log/auth.log
```

> Em alguns sistemas (por exemplo, Debian recente instalado só com o sistema base) o arquivo `/var/log/auth.log` não existe, porque os logs ficam no journald. Esse caso ainda não é suportado — veja [Limitações](#limitações).

## Exemplo de saída

```
Eventos suspeitos encontrados: 7
- failed_password: 5
- invalid_user: 1
- failed_publickey: 1

- Data: Oct 21 08:12:03 | Tipo: failed_password | Usuario: root | IP: 203.0.113.45
- Data: Oct 21 08:12:10 | Tipo: failed_password | Usuario: root | IP: 203.0.113.45
[...]

IPs com mais tentativas de falhas:
- 203.0.113.45: 2 tentativa(s)
- 198.51.100.9: 2 tentativa(s)
- 198.51.100.22: 1 tentativa(s)
- 2001:db8::1: 1 tentativa(s)
```

## Tipos de evento

| Tipo | Linha de log detectada | Entra no ranking de IPs? |
|---|---|---|
| `failed_password` | `Failed password for root from <ip> ...` (inclusive `for invalid user`) | Sim |
| `failed_publickey` | `Failed publickey for bob from <ip> ...` | Sim |
| `invalid_user` | `Invalid user teste from <ip> ...` | Não |

O `invalid_user` fica de fora do ranking porque o `sshd` registra essa linha **e** uma linha `Failed password for invalid user ...` para a mesma tentativa. Contar as duas inflaria o número de tentativas do IP. O evento continua salvo no banco e aparece no resumo por tipo.

## Banco de dados

Os eventos ficam na tabela `events`:

| Coluna | Descrição |
|---|---|
| `id` | Chave primária |
| `timestamp` | Data/hora como aparece no log (sem ano) |
| `event_type` | `failed_password`, `failed_publickey` ou `invalid_user` |
| `username` | Usuário da tentativa |
| `ip_address` | IP de origem (IPv4 ou IPv6) |
| `raw_line` | Linha original do log (única — evita duplicatas) |

Exemplo de consulta, o ranking de IPs direto no banco:

```bash
sqlite3 logscope.db "SELECT ip_address, COUNT(*) AS total
                     FROM events
                     WHERE event_type != 'invalid_user'
                     GROUP BY ip_address
                     ORDER BY total DESC;"
```

## Desempenho

Os eventos são gravados em uma única transação (um `commit()` no final), em vez de um por evento. Em um teste com um log de 20 mil linhas, isso reduziu o tempo de cerca de 10 s para cerca de 0,15 s. Os valores variam conforme o disco.

Para reproduzir:

```bash
python3 -c "
import random
with open('grande.log', 'w') as f:
    for i in range(20000):
        f.write(f'Oct 21 08:{i%60:02d}:{i%60:02d} pc sshd[1]: Failed password for root from 203.0.113.{random.randint(1,50)} port {20000+i} ssh2\n')
"
rm -f logscope.db
time python3 logscope.py grande.log > /dev/null
```

## Estrutura do projeto

```
logscope/
├── logscope.py          # leitura do log, detecção de eventos e relatório
├── logbase.py           # acesso ao banco SQLite
├── sample_logs/
│   └── auth.log         # log de exemplo
└── README.md
```
