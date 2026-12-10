# Agente bancário para triagem de contestação

Quando um cliente questiona uma compra no cartão, o gerente informa os identificadores do atendimento e recebe os fatos da transação, o motivo da triagem, a próxima ação recomendada e uma sugestão de fala para revisar.

## Rodar a Apicação

Pré-requisitos: Go 1.22+, Python 3.11+ e, para a geração de texto, Ollama local. O código Go e Python usa as respectivas bibliotecas padrão.

Na raiz do projeto:

```sh
mkdir -p bin
(cd mcp-server && go build -o ../bin/bank-mcp .)

# Demonstração sem modelo
python3 -m agent --cliente C-001 --transacao T-1001 --sem-llm

# Testes de integração e de regras
python3 -m unittest discover -s tests -v
```

Com o Ollama instalado, execute `ollama serve` em outro terminal caso o serviço ainda não esteja ativo. Em seguida:

```sh
ollama pull qwen2.5:0.5b
python3 -m agent --cliente C-001 --transacao T-1001
```
Com outro modelo instalado, execute `ollama list` pegue o nome do modelo e forneça no final do comando:

```sh
python3 -m agent --cliente C-001 --transacao T-1001 --modelo ministral-3:3b
```

A resposta identifica a origem da sugestão em `redacao`. O valor `ollama` confirma que o modelo respondeu. Se o serviço falhar ou devolver uma resposta inválida, a mesma triagem acompanha uma fala fixa e o campo indica `contingencia_llm_indisponivel`. A opção `--modelo` permite selecionar outro modelo instalado. Referências: [API do Ollama](https://docs.ollama.com/api/generate) e [Qwen2.5 0.5B](https://ollama.com/library/qwen2.5:0.5b).

## Fluxo e decisões

```mermaid
flowchart LR
    G[Gerente] --> A[Agente Python]
    A -->|MCP sobre stdio| S[Servidor Go]
    S --> F[(Compras fictícias)]
    S --> A
    A --> R{Compra localizada?}
    R -->|Sim| T[Triagem determinística]
    R -->|Não| D[Conferir identificadores]
    T --> O[Resultado e orientação]
    T --> L[Ollama ou fala fixa]
    L --> O
    O --> G
    D --> G
```

- **Servidor Go.** A ferramenta de leitura `consultar_compra` valida o formato dos identificadores e procura pelo par cliente/transação. Um par incorreto e uma compra inexistente recebem o mesmo resultado. Os dados estão em `mcp-server/transactions.json` e são incorporados ao binário.
- **Agente Python.** Determina os argumentos, inicia a sessão MCP e aplica as regras na ordem da tabela abaixo. O cliente e o servidor implementam o subconjunto stdio usado pela Aplicação, com inicialização, catálogo e chamada de ferramenta. [Especificação MCP 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle).
- **LLM local.** Recebe apenas o resultado, o motivo e a orientação já calculados. O texto é exibido para revisão humana. O agente tem permissão apenas para consultar a compra fictícia e nenhuma operação de contestação ou de estorno é executada.
- **Escopo do protótipo.** A janela de 60 dias é uma regra fictícia de demonstração. A associação cliente/transação ilustra a delimitação da consulta. Para uso real, a identidade e a autorização do gerente precisariam ser verificadas pelo sistema de atendimento.

## Roteiro de demonstração

Use `--cliente C-001` e altere `--transacao` para percorrer as rotas. As linhas abaixo seguem a ordem de avaliação.

| Transação | Condição | Resultado |
| --- | --- | --- |
| T-1005 ou T-9999 | Compra fora do contexto ou inexistente | Conferir identificadores |
| T-1004 | Contestação já aberta | Consultar o caso existente |
| T-1002 | Compra pendente | Aguardar liquidação |
| T-1003 | Compra fora da janela fictícia ou status que exige análise | Encaminhar para revisão manual |
| T-1001 | Compra liquidada dentro da janela | Orientar encaminhamento para análise |

Para mostrar o papel do modelo, execute T-1001 com Ollama e depois com `--sem-llm`. Compare `resultado`, `motivo` e `orientacao_gerente` e observe a mudança em `redacao`.

A CLI e o transporte stdio favorecem uma demo local com poucas dependências. O custo é iniciar um processo Go por consulta e operar dentro de um conjunto reduzido de métodos MCP. A triagem em Python torna as decisões reproduzíveis, enquanto o modelo dá flexibilidade à redação. O texto segue para revisão do gerente porque continua sujeito à qualidade da geração.
