# SUS Analytics

Pipeline, API e painel para acompanhar metas municipais de saúde e notificações de dengue com dados públicos de São Paulo. A aplicação fornece recortes versionados, exportação CSV e um banco SQLite recuperável para reprodução local ou integração com outros sistemas.

## Resultados verificados

| Recorte de 2024 | Cobertura | Resultados |
| --- | --- | --- |
| Metas de saúde da capital | 258 metas e 516 valores previstos ou realizados | 133.119 atividades coletivas de práticas integrativas, frente a 70.000 previstas. 97% das UBS com essas práticas, frente a 87% previstos. |
| Vigilância da dengue no estado | 645 municípios, 52 semanas por município, 33.540 observações | 3.925.625 notificações na série, 8.538,94 por 100 mil habitantes. Pico de 239.417 notificações na semana epidemiológica 15. |

Os resultados das metas foram publicados pela Secretaria Municipal da Saúde. Os totais de dengue foram calculados a partir das séries municipais do InfoDengue e conferidos contra o acumulado anual da própria fonte em todos os 645 municípios. A taxa usa a população estadual estimada de 45.973.194 habitantes. As contagens medem notificações registradas na série e estão sujeitas a revisões. [Relatório de Gestão](https://dados.prefeitura.sp.gov.br/dataset/relatorio-anual-de-gestao-saude) · [InfoDengue](https://info.dengue.mat.br/) · [IBGE/SIDRA](https://sidra.ibge.gov.br/tabela/6579)

## Executar localmente

Requisitos: Python 3.12 e acesso às fontes públicas para reproduzir a carga.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-api.txt
```

Carregue um ou ambos os recortes no mesmo banco:

```bash
# Metas da capital. Use o CSV Resultados e Indicadores - PMS de 2024.
python warehouse.py --banco indicadores.db metas-sp-2024 /caminho/relatorio.csv

# Dengue no estado. A coleta reaproveita séries locais já validadas.
python coletar_dengue_sp.py fontes-dengue
python warehouse.py --banco indicadores.db dengue-sp-2024 fontes-dengue fontes-dengue/ibge.json
```

A edição exata do relatório está linkada em [rag_municipal.py](rag_municipal.py) e é identificada por SHA-256. O importador preserva os dois valores publicados em formato textual nos metadados.

```bash
export SUS_DB="$PWD/indicadores.db"
python -m uvicorn api:create_app --factory --host 127.0.0.1 --port 8782
```

Abra `http://127.0.0.1:8782/painel/` para consultar e exportar. A documentação interativa fica em `/docs`. Fora do uso local, exija autenticação com `SUS_REQUIRE_KEY=1`, injete `SUS_API_KEY` pelo armazenamento de segredos da implantação e use TLS.

## Integrar pela API

| Rota | Finalidade |
| --- | --- |
| `GET /health` | Verificar disponibilidade de leitura do banco |
| `GET /v1/recortes` | Listar recortes carregados |
| `GET /v1/recortes/{recorte}` | Consultar versão, metadados, cobertura e indicadores |
| `GET /v1/recortes/{recorte}/csv` | Exportar o recorte completo com versão nos cabeçalhos |

```bash
curl --fail --get 'http://127.0.0.1:8782/v1/recortes/sp-dengue-2024' \
  --data-urlencode 'territorio=35'
```

Com autenticação habilitada, envie o cabeçalho `X-API-Key`. Use `limite` e `offset` para paginar e reapresente `versao` nas consultas seguintes para manter o mesmo snapshot. Para consultar um município, passe seu código IBGE de sete dígitos em `territorio`. No relatório municipal, as chaves de indicador seguem `Meta_ID:previsto` e `Meta_ID:realizado`; as definições e os valores textuais ficam em `metadados.definicoes`.

## Implantar e recuperar

```bash
docker build -t sus-analytics:local .
docker run --rm -p 127.0.0.1:8782:8000 -e SUS_API_KEY \
  --mount "type=bind,source=$PWD/indicadores.db,target=/dados/indicadores.db,readonly" \
  sus-analytics:local
```

O contêiner executa com UID 65532 e exige uma chave. O arquivo do banco deve estar legível por esse usuário. Em redes que exigem uma CA própria, forneça o certificado ao build com `--secret id=cloud_ca,src=/caminho/ca.pem`.

```bash
mkdir -p copias
python warehouse.py --banco indicadores.db backup copias/indicadores.db
python warehouse.py --banco copias/indicadores.db exportar sp-dengue-2024 dengue-sp-2024.csv
```

O backup é verificado antes de aparecer no destino e exige um caminho novo. Para restaurar, aponte `SUS_DB` para a cópia, reinicie a API e confira a versão antes de reabrir o acesso.

Se o banco estiver íntegro e a versão desejada ainda estiver no histórico, reative o recorte no banco original:

```bash
python warehouse.py --banco indicadores.db reativar sp-dengue-2024 HASH_DA_VERSAO
```

Use o hash registrado na API, no cabeçalho `X-SUS-Dataset-Version` da exportação CSV ou no retorno da importação anterior. O comando recusa hashes de outros recortes. Ele preserva todas as versões e os demais recortes. Consultas seguintes sem parâmetro `versao` veem a versão reativada, inclusive na API já em execução.

## Qualidade e escopo

- **Validação da carga:** a vigilância exige 52 semanas únicas, chaves territoriais válidas e contagens inteiras não negativas. O total estadual só é publicado com cobertura de 645 municípios.
- **Rastreabilidade:** metadados registram fontes, período, cobertura e hashes dos insumos. O SQLite ativa cada versão em uma transação.
- **Testes:** execute `python -m pip install -r requirements-test.txt` e `python -m unittest -v`. Foram verificados autenticação, restauração, painel desktop e móvel e equivalência entre o CSV da API e o do CLI.
- **Limites:** os recortes entregues cobrem 2024. O uso institucional requer homologação local. O piloto cadastral de 2014 é histórico, e a expansão de oferta estadual pelo CNES aguarda uma competência oficial reconciliada. [Auditoria do piloto](auditoria-sp-municipal-2014.json) · [Escopo](PRD.md)
