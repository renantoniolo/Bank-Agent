# Orientações para agentes

Esta Aplicação apoia o gerente na triagem de contestações de compras no cartão. O agente consulta uma compra fictícia e apresenta o motivo da triagem, a orientação ao gerente e uma sugestão de fala para revisão. Consulte o [README](README.md) para o roteiro de demonstração.

## Onde trabalhar

- `mcp-server/main.go` implementa o servidor MCP em Go e a ferramenta de leitura `consultar_compra`.
- `mcp-server/transactions.json` contém as compras fictícias incorporadas ao binário.
- `agent/__main__.py` concentra a CLI, a sequência da consulta, as regras de triagem e a contingência.
- `agent/mcp.py` implementa a sessão MCP sobre stdio. `agent/llm.py` integra a redação com a API local do Ollama.
- `tests/test_poc.py` verifica o catálogo MCP, as rotas da CLI, o limite da janela e a integração com o Ollama usando respostas simuladas.
- [Fluxograma da triagem](documents/fluxograma-agente-bancario.png) percorre a execução da CLI até a resposta em JSON, com os arquivos envolvidos em cada etapa. [Diagrama da arquitetura](documents/mermaid-diagram.png) mostra as trocas entre gerente, Python, Go, dados fictícios e Ollama. Ao alterar o fluxo, confira se o README e os diagramas afetados continuam coerentes com o código.

## Fluxo da CLI

1. `python3 -m agent` valida `--cliente` no formato `C-001` e `--transacao` no formato `T-1001`.
2. O Python inicia `bin/bank-mcp` (ou o executável indicado por `--servidor`), faz a inicialização MCP 2025-06-18 e chama `consultar_compra` via stdio. O Go consulta os dados incorporados e retorna a resposta estruturada.
3. Se a compra não for localizada, a CLI orienta o gerente a conferir os códigos e encerra o fluxo com `COMPRA_NAO_ENCONTRADA` e `redacao` igual a `dispensada`.
4. Com a compra localizada, `triage()` define `resultado`, `motivo` e `orientacao_gerente`. Depois o Python prepara a fala e escreve o JSON no terminal.

## Comportamentos a preservar

- Use dados fictícios e mantenha a consulta em modo de leitura. Valide o par cliente/transação antes de retornar a compra. Uma transação de outro cliente recebe o mesmo resultado de uma transação inexistente.
- Mantenha a triagem em Python e preserve a ordem das regras: contestação aberta, compra pendente, revisão manual para status inesperado ou idade superior a 60 dias, e encaminhamento para análise nos demais casos válidos. A janela de 60 dias é uma regra fictícia da Aplicação.
- Envie ao modelo apenas o resultado, o motivo e a orientação já calculados. A fala é destinada à revisão do gerente. Se a geração falhar, preserve a decisão e a orientação e mantenha o indicador de contingência em `redacao`.
- Trate `redacao` como origem da fala. `ollama` indica resposta do modelo, `modelo_desativado` indica uso de `--sem-llm` e `contingencia_llm_indisponivel` indica uso do texto fixo após falha na geração.
- Reserve a saída padrão do servidor para mensagens MCP. Se mudar o contrato da ferramenta, revise o cliente Python e os testes correspondentes.
- Preserve a execução local com Go 1.22+, Python 3.11+ e suas bibliotecas padrão. Mantenha o README alinhado quando mudar comandos, casos de demonstração ou o modelo padrão.

## Verificação local

Execute na raiz do projeto. Recompile o servidor após mudanças no código Go ou nas compras fictícias.

```sh
mkdir -p bin
(cd mcp-server && go build -o ../bin/bank-mcp .)
python3 -m unittest discover -s tests -v
python3 -m agent --cliente C-001 --transacao T-1001 --sem-llm
```

A suíte usa o binário Go real e roda sem Ollama. Para verificar a geração real, use o Ollama em `127.0.0.1:11434` com o modelo padrão `qwen2.5:0.5b` disponível e execute a CLI sem `--sem-llm`. O agente chama `/api/generate` e aceita outro modelo instalado via `--modelo`. Confira `redacao: ollama` e revise a fala gerada, inclusive para identificar termos internos ou promessas que a triagem não sustenta.

Na demo com `C-001`, use `T-1001` para encaminhamento à análise, `T-1002` para compra pendente, `T-1003` para revisão manual e `T-1004` para contestação em andamento. Compare `T-1005`, que pertence a outro cliente, com `T-9999`, que não existe. Ambos devem produzir `COMPRA_NAO_ENCONTRADA` para `C-001`.
