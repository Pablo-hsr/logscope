# Changelog

Todas as mudanças relevantes deste projeto são registradas aqui.
O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto usa [versionamento semântico](https://semver.org/lang/pt-BR/).

## [Não lançado]

Planejado:

- Testes automatizados com `pytest`
- Detecção por janela de tempo (N falhas em X minutos)
- Timestamp com ano, em formato ISO
- Suporte ao journald e a logs rotacionados
- Exportar o relatório em CSV/JSON
- Opções de linha de comando com `argparse` (`--top`, `--db`)

## [0.1.0] - 2026-11-30

Primeira versão com tag. Reúne a versão inicial do projeto e as correções feitas em seguida.

### Adicionado

- Leitura de um arquivo `auth.log` e detecção de tentativas de acesso suspeitas
- Três tipos de evento: `failed_password`, `failed_publickey` e `invalid_user`
- Suporte a endereços IPv4 e IPv6
- Resumo por tipo de evento e ranking de IPs com mais tentativas (o `invalid_user` não entra no ranking, para não contar a mesma tentativa duas vezes)
- Gravação dos eventos em SQLite (`logscope.db`), com o tipo real do evento na coluna `event_type`
- Log de exemplo em `sample_logs/auth.log`
- README completo, com exemplo de saída, esquema do banco, limitações e próximos passos
- Licença MIT

### Corrigido

- Arquivo inexistente ou sem permissão de leitura agora mostra uma mensagem clara e sai com código 1, em vez de um traceback
- Rodar o mesmo log mais de uma vez não duplica mais os eventos (`UNIQUE` em `raw_line` + `INSERT OR IGNORE`)
- Falhas com IPv6, `Failed publickey` e `Invalid user` agora são detectadas; antes a regex só reconhecia `Failed password` com IPv4

### Desempenho

- Os eventos agora são gravados em uma única transação, em vez de um `commit()` por evento. Com um log de 20 mil linhas, o tempo caiu de cerca de 10 s para cerca de 0,15 s (veja a seção Desempenho do README)

### Atenção ao atualizar

- Um `logscope.db` criado antes desta versão não tem a restrição `UNIQUE` e guarda os eventos antigos com o tipo `failed_login`. Apague o arquivo (`rm -f logscope.db`) e rode o programa de novo para recriá-lo no formato novo
