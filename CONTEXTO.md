# SUS Analytics

Projeto 4/5. Etapa 1/4 em andamento. PRD, contrato de dados, parser IBGE, agregador de CNES normalizado e exemplo sintético preparados. Perfil Produto aplicado ao recorte. Perfis Ciência de Dados, Backend e DevOps revisaram requisitos e critérios. Favoritos consultados. Saldo da janela de cinco horas indisponível. Sem uso de recursos pagos.

IBGE 2024 confirmado. A API, o catálogo de dados do Ministério e o FTP DATASUS retornaram HTTP 503 na tentativa de obter o CNES. Próxima ação concreta: localizar uma rota oficial disponível ou uma cópia pública rastreável de STSP2408.dbc, verificar origem e regras dos campos ativo e atende_sus, normalizar chaves e reconciliar os totais antes de medir oferta. Não tratar exemplo sintético como dado real.

Piloto histórico real verificado: Prefeitura de São Paulo, cadastro de estabelecimentos 2014 derivado do CNES e IBGE população da capital 2014. auditar_municipal.py reproduz 1.467 registros, 1.033 códigos CNES distintos, 36 sem código utilizável e três divergências de administração. Pacote inclui apenas agregados. O CNES estadual 2024 segue indisponível nas rotas testadas. Nenhuma contagem de ativos SUS foi inferida do piloto.

ETL do piloto avançou. warehouse.py publica indicadores em SQLite por hash e exporta CSV. Reprocessamos o piloto real e obtivemos a mesma versão com 14 indicadores agregados. Os testes cobrem reversão transacional quando a carga viola unicidade. O importador genérico passou com CNES sintético e população real. CNES estadual 2024 ainda pendente. Próximo trabalho independente: API e painel do piloto, com recortes devidamente rotulados, além da obtenção do arquivo real estadual.
