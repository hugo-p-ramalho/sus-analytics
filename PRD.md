# SUS Analytics

## Problema e valor

Analistas de planejamento público precisam comparar a oferta cadastrada do SUS entre municípios, com denominador consistente, competência explícita e resultados auditáveis. O primeiro recorte é o estado de São Paulo em uma competência de 2024. Isso permite usar a estimativa municipal de população do mesmo ano e verificar os resultados embora o desenho aceite outras UFs.

## Escopo

- CNES para estabelecimentos ativos que atendem ao SUS e futura extensão a leitos SUS.
- População estimada municipal do IBGE. Usar código de sete dígitos ou conciliação auditável pelo prefixo oficial do CNES, preservando o código original no adaptador.
- Entregar quantidade de estabelecimentos cadastrados e taxa por 10 mil habitantes. Calcular a taxa da UF pela soma das contagens dividida pela soma dos denominadores no mesmo recorte.
- Oferecer CLI e CSV para outras fontes, API de leitura e painel. Versionar as fontes com competência, unidade, área coberta e hash.

O indicador descreve oferta cadastrada. Acesso efetivo, ocupação, capacidade instalada medida diretamente e fluxos intermunicipais ficam fora deste indicador. Nenhum dado individual é necessário.

## Etapas e critérios de aceite

| Etapa | Entrega | Aceite |
|---|---|---|
| 1/4 | PRD, fontes e contrato | Provar leitura dos snapshots oficiais de população e CNES, com chave territorial validada. Testar o contrato sintético separadamente. |
| 2/4 | ETL e analytics | Reconciliar contagens, registrar ausências e duplicatas e reproduzir indicadores com dados públicos reais. Demonstrar reprocessamento e preservação da última versão válida. |
| 3/4 | API, painel e reutilização | Demonstrar filtros, exportação, visualização acessível e paridade entre CLI e API em dados reais e em um CSV sintético próprio. |
| 4/4 | Revisão e portfólio | Pareceres independentes, instalação limpa, testes em Docker, CI e documentação com números verificados. Publicar somente no destino autorizado. |

Registros ausentes devem aparecer como desconhecidos. Zero exige fonte ou cobertura de importação comprovada. Taxa sem população positiva fica nula. Cada UF deve ser analisada na competência e no recorte declarado. Se a oferta real não estiver acessível, não divulgar indicadores de oferta sintéticos como medição.

## Piloto alternativo de auditoria

Enquanto o CNES estadual mensal não estiver disponível, o cadastro oficial de São Paulo de 2014 permite verificar leitura de fonte real, duplicidade de códigos e conciliação com a população da capital no mesmo ano. Esse piloto mede registros e códigos distintos. Não substitui os critérios de aceite da oferta SUS estadual.

## Recorte principal aprovado para entrega

O primeiro uso passa a ser acompanhamento das metas de saúde publicadas pela Prefeitura de São Paulo no Relatório Anual de Gestão de 2024. Critérios de aceite: importar a edição oficial sem alterar unidades, preservar valores textuais, mostrar metas previstas e realizadas na API e no painel, garantir paridade CSV e provar recuperação e execução em contêiner. O recorte estadual de oferta CNES fica como expansão independente.
