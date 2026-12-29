# SUS Analytics

Projeto independente de engenharia de dados para comparar a oferta cadastrada do SUS por município. Leia [o PRD](PRD.md) para escopo e aceite. A primeira análise prevê São Paulo em agosto de 2024.

### Fontes e situação

- IBGE, agregado 6579, variável 9324, nível territorial N6, período 2024. Em São Paulo há 645 registros de municípios com população, totalizando 45.973.194 habitantes na resposta coletada. Veja auditoria-ibge-sp.json.
- CNES, arquivo mensal ST de São Paulo. Os endpoints oficiais consultados retornaram HTTP 503. O acervo real de saúde ainda não foi validado. O exemplo normalizado é sintético e serve apenas para testar contratos.

```sh
curl --fail --location 'https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/2024/variaveis/9324?localidades=N6%5Ball%5D' -o populacao.json
python dados.py populacao.json --ano 2024 --uf-ibge 35
python -m unittest
```

O formato normalizado tem uma linha por estabelecimento e competência, ID CNES de sete dígitos, código IBGE municipal de sete dígitos e indicadores binários ativo e atende_sus. Reutilize as funções de dados.py com seu CSV. A junção preserva municípios sem registro como ausentes. Um zero exige ao menos um registro explícito para o município. A competência deve ser do mesmo ano da população usada para o denominador. Ao processar outra fonte, documente seus códigos e critérios de cobertura.
