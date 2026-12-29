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

## Piloto real com cadastro municipal de 2014

O [cadastro histórico da Prefeitura de São Paulo](https://dados.prefeitura.sp.gov.br/dataset/cadastro-dos-estabelecimentos-de-saude) é derivado do CNES e inclui complementos municipais. A série foi descontinuada e a última versão do catálogo é de 2014. Este piloto se limita à capital e não substitui o recorte estadual de 2024.

Foram **1.467 linhas**, das quais **1.431** têm código CNES utilizável e **36** não têm. As linhas identificadas correspondem a **1.033 códigos CNES distintos**, com **398 linhas adicionais** associadas a códigos que se repetem. Há três combinações de código e descrição administrativa fora dos pares consistentes da base. A descrição foi mantida como publicada e essas divergências ficam para conferência. Quantidades regionais são cadastrais e códigos distintos por região não devem ser somados sem conciliação.

A estimativa do IBGE para a capital em 2014 é **11.895.893 habitantes**. O cadastro contém **0,868 códigos CNES distintos por 10 mil habitantes**. A métrica descreve a presença de identificadores no cadastro histórico municipal. Ela não representa estabelecimentos ativos que atendem ao SUS. O arquivo histórico inclui estruturas municipais, estaduais e privadas e não traz o indicador necessário para confirmar o vínculo SUS em cada linha.

### Reproduzir o piloto

```sh
curl --fail --location 'https://dados.prefeitura.sp.gov.br/dataset/f944b957-2193-48a4-9068-72a26e6ee577/resource/fd72d932-fc65-43cc-a74f-f309225f74e8/download/deinfosacadsau2014.csv' -o cadastro-2014.csv
curl --fail --location 'https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/2014/variaveis/9324?localidades=N6%5B3550308%5D' -o populacao-sp-2014.json
python auditar_municipal.py cadastro-2014.csv populacao-sp-2014.json
```

[Relatório do piloto](auditoria-sp-municipal-2014.json). Os CSVs de origem ficam fora do pacote. A saída inclui apenas agregados e hashes.

## Data mart reutilizável

```sh
python warehouse.py --banco indicadores.db piloto cadastro-2014.csv populacao-sp-2014.json
python warehouse.py --banco indicadores.db exportar sp-capital-2014 resumo-historico.csv
python warehouse.py --banco indicadores.db importar exemplo-cnes.csv populacao.json --competencia 2024-08 --uf 35
```

O SQLite guarda versões, indicadores agregados e o ponteiro ativo por recorte. A versão é o hash da representação canônica de metadados e indicadores. Uma carga igual reutiliza a versão. Uma carga rejeitada durante a transação preserva o ponteiro anterior. O CSV não sobrescreve arquivos e inclui a versão, território, indicador, unidade e valor. Valores nulos são escritos como campo vazio.

O recorte sp-capital-2014 exportou 14 indicadores a partir das fontes reais do piloto. A rota importar foi exercitada com CNES sintético e população oficial. Metadados com natureza csv_fornecido indicam uma entrada declarada pelo operador. Esse recorte não é evidência de oferta SUS de 2024.
