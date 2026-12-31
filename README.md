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

## API e painel do piloto

Instale as dependências com `python -m pip install -r requirements-api.txt`. Use um banco já carregado pelo CLI:

```bash
export SUS_DB="$PWD/indicadores.db"
python -m uvicorn api:create_app --factory --host 127.0.0.1 --port 8000
```

Abra `/painel/` para consultar e exportar resultados e `/docs` para o contrato OpenAPI. Para exigir autenticação, configure `SUS_REQUIRE_KEY=1` e injete `SUS_API_KEY` por meio do armazenamento de segredos da implantação. O consumidor envia a chave no cabeçalho `X-API-Key`. Use TLS e controle de acesso na rede antes de disponibilizar o serviço a terceiros.

- `GET /v1/recortes` lista os recortes carregados.
- `GET /v1/recortes/{recorte}` retorna metadados, versão, estado operacional e indicadores. Aceita `territorio`, `limite`, `offset` e `versao`. Fixe a versão durante a paginação se o banco recebe atualizações.
- `GET /v1/recortes/{recorte}/csv` exporta todo o recorte, aceita `versao` e inclui a versão e o estado operacional nos cabeçalhos da resposta. O valor desconhecido sai como `null` em JSON e campo vazio em CSV.
- `GET /health` verifica a leitura do banco. A saúde do serviço é independente da validação dos dados.

O estado é `historico` para o piloto municipal e `fonte_nao_validada` para arquivos importados. O serviço mantém esses dois estados até existir um adaptador oficial reconciliado e um processo de homologação. Em uma implantação SUS, valide a definição de atendimento ao SUS, a competência e a cobertura de todos os municípios com o responsável local. Defina também responsável por atualizações, alerta de atraso, controle de acesso e restauração antes de liberar uso operacional.

O formulário oficial do [TabNet para São Paulo](https://tabnet.datasus.gov.br/cgi/deftohtm.exe?cnes/cnv/estabsp.def) lista agosto de 2024 e descreve estabelecimentos ativos no cadastro nacional. A execução da consulta expirou no ambiente de teste. O formulário consultado não expunha filtro explícito de atendimento ao SUS.

## Recuperação do banco

Gere uma cópia consistente com o mecanismo de backup do SQLite. A cópia é verificada antes de aparecer no destino. Use um nome novo em um diretório existente de um sistema de arquivos com suporte a links físicos.

```bash
python warehouse.py --banco indicadores.db backup copias/indicadores-2024-08.db
python warehouse.py --banco copias/indicadores-2024-08.db exportar sp-capital-2014 verificacao.csv
```

Para recuperar o serviço, configure `SUS_DB` para apontar para a cópia e reinicie a API. Confira a versão do recorte e o estado retornados por `/v1/recortes/{recorte}` antes de reabrir o acesso. Preserve uma cópia fora do volume principal e registre os testes periódicos de recuperação.

## Instalação limpa e contêiner

Execute a suíte em Python 3.12 com `python -m pip install -r requirements-test.txt` e `python -m unittest -v`.

Construa a imagem com `docker build -t sus-analytics:local .`. O contêiner executa sem privilégios de root e exige uma chave por padrão. Exporte a variável `SUS_API_KEY` a partir do armazenamento de segredos do ambiente e monte o banco pronto para leitura:

```bash
docker run --rm -p 127.0.0.1:8782:8000 -e SUS_API_KEY \
  --mount "type=bind,source=$PWD/indicadores.db,target=/dados/indicadores.db,readonly" \
  sus-analytics:local
```

O arquivo precisa estar legível pelo UID 65532 dentro do contêiner. Valide `/health`, o acesso autenticado a `/v1/recortes` e o estado operacional do recorte antes de disponibilizar o serviço.

## Conciliação para homologação

Use uma tabulação oficial independente da mesma competência, território e definição de atendimento ao SUS. Prepare um CSV com cabeçalho `municipio_ibge,estabelecimentos_sus` e uma linha por município, incluindo zeros confirmados pela fonte.

```bash
python reconciliar.py cnes-normalizado.csv ibge.json referencia.csv \
  --competencia 2024-08 --uf 35 > conciliacao.json
```

O relatório lista chaves desconhecidas, municípios ausentes, valores divergentes e hashes dos insumos. Havendo divergência ou cobertura incompleta, o comando retorna código 1. A conciliação é uma evidência para a revisão da equipe responsável pela homologação.

## Entrega principal · metas municipais de saúde de 2024

O recorte `sp-capital-metas-2024` acompanha valores previstos e realizados do Relatório Anual de Gestão da Secretaria Municipal da Saúde de São Paulo. São **258 metas e 516 valores**, dos quais 514 são numéricos e dois foram publicados em formato textual. A fonte municipal declara licença Creative Commons Atribuição. [Relatório e arquivo oficial](https://dados.prefeitura.sp.gov.br/dataset/relatorio-anual-de-gestao-saude)

| Meta | Indicador | Previsto | Realizado | Fonte no relatório |
|---|---|---:|---:|---|
| 1.11.1 | Atividades coletivas de práticas integrativas (PICS) | 70.000 | 133.119 | SIA-SUS |
| 1.11.2 | UBS com práticas integrativas | 87% | 97% | SIGA-Saúde |
| 4.47.2 | Cobertura efetiva de Atenção Básica na STS Sé | 35,24% | 39,1% | SISAB e SEADE |

O pacote de entrega inclui `indicadores.db` já carregado e `metas-sp-2024.csv` exportado. Para reproduzir a carga, baixe o CSV **Resultados e Indicadores - PMS** de 2024 no catálogo e execute:

```bash
python warehouse.py --banco indicadores.db metas-sp-2024 caminho/do/arquivo.csv
```

O importador confere o SHA-256 da edição analisada. A API identifica o recorte como `relatorio_oficial_publicado`. Os identificadores usam `Meta_ID:previsto` e `Meta_ID:realizado`. Título, método, fonte e valores textuais constam em `metadados.definicoes`; o CSV mantém a coluna de valores numérica e deixa vazias as duas células textuais. O código IBGE 3550308 identifica a jurisdição do relatório. Alguns indicadores descrevem áreas específicas, identificadas em seus títulos e definições.

A integração foi validada no Docker em Linux, com banco restaurado e montado somente para leitura, autenticação, painel em 390 e 1280 px, paginação e paridade do CSV com a linha de comando. Nesta nuvem, o build usou a CA do ambiente por meio do segredo opcional `cloud_ca`. O relatório cobre metas municipais de 2024. O recorte de oferta estadual por CNES permanece separado e pendente de fonte validada.

## Vigilância estadual · dengue em São Paulo, 2024

O recorte `sp-dengue-2024` usa o campo semanal `casos` do InfoDengue e a população municipal estimada pelo SIDRA/IBGE (tabela 6579, variável 9324). A métrica anual soma as notificações da semana epidemiológica 01 à 52. A taxa divide essa soma pela população estimada e multiplica por 100 mil. As notificações estão sujeitas a revisão na origem. [InfoDengue](https://info.dengue.mat.br/) · [IBGE/SIDRA](https://sidra.ibge.gov.br/tabela/6579)

```bash
python coletar_dengue_sp.py fontes-dengue
python warehouse.py --banco indicadores.db dengue-sp-2024 fontes-dengue fontes-dengue/ibge.json
python warehouse.py --banco indicadores.db exportar sp-dengue-2024 dengue-sp-2024.csv
```

A coleta reutiliza séries válidas e tenta novamente as pendências. Cada município publicado tem 52 semanas únicas e contagens inteiras não negativas. Os metadados incluem cobertura, pendências e os hashes das séries validadas. O território `35` recebe a soma estadual, a taxa e os totais por semana somente com os 645 municípios completos. Na API, use `?territorio=35` para obter o recorte estadual e `?territorio=3550308` para consultar a capital. O painel exibe o estado de cobertura. A vigilância é um recorte separado das metas municipais e da oferta cadastrada no CNES.

### Resultados validados

A versão entregue cobre **645 de 645 municípios, com 33.540 observações semanais**. O campo anual acumulado do InfoDengue na semana 52 coincidiu com a soma semanal em todos os municípios. O total estadual foi de **3.925.625 notificações**, ou **8.538,94 por 100 mil habitantes**, usando o denominador IBGE de **45.973.194** pessoas. A semana epidemiológica 15 somou **239.417 notificações**, o maior valor semanal do recorte. Esses resultados descrevem as notificações publicadas para 2024 e podem mudar com revisões na fonte.
