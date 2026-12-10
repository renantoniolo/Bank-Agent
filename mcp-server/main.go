package main

import (
	"bufio"
	_ "embed"
	"encoding/json"
	"fmt"
	"os"
	"regexp"
)

//go:embed transactions.json
var fixture []byte

type transaction struct {
	ID          string `json:"id"`
	ClientID    string `json:"cliente_id"`
	Merchant    string `json:"estabelecimento"`
	Amount      int    `json:"valor_centavos"`
	Status      string `json:"status"`
	Age         int    `json:"dias_desde_compra"`
	OpenDispute bool   `json:"contestacao_aberta"`
}

type request struct {
	Version string          `json:"jsonrpc"`
	ID      json.RawMessage `json:"id"`
	Method  string          `json:"method"`
	Params  json.RawMessage `json:"params"`
}

type object = map[string]any

const protocol = "2025-06-18"

var clientID = regexp.MustCompile(`^C-[0-9]{3}$`)
var transactionID = regexp.MustCompile(`^T-[0-9]{4}$`)

// Função que formata o resultado de uma ferramenta MCP, incluindo o conteúdo estruturado e o status de erro.
func toolResult(payload object, failed bool) object {
	body, _ := json.Marshal(payload)
	return object{
		"content":           []object{{"type": "text", "text": string(body)}},
		"structuredContent": payload,
		"isError":           failed,
	}
}

func rpcError(code int, message string) object {
	return object{"code": code, "message": message}
}

// Função que trata a chamada de uma ferramenta específica no servidor MCP.
// Recebe os parâmetros da ferramenta e a lista de transações fictícias.
// Retorna o resultado da ferramenta ou um erro RPC.
func call(params json.RawMessage, transactions []transaction) (any, object) {
	var input struct {
		Name string            `json:"name"`
		Args map[string]string `json:"arguments"`
	}
	if json.Unmarshal(params, &input) != nil || input.Name != "consultar_compra" {
		return nil, rpcError(-32602, "Ferramenta desconhecida ou parâmetros inválidos")
	}
	client := input.Args["cliente_id"]
	id := input.Args["transacao_id"]
	if len(input.Args) != 2 || !clientID.MatchString(client) || !transactionID.MatchString(id) {
		return toolResult(object{"codigo": "ARGUMENTOS_INVALIDOS"}, true), nil
	}
	for _, purchase := range transactions {
		if purchase.ClientID == client && purchase.ID == id {
			return toolResult(object{"compra": purchase}, false), nil
		}
	}
	return toolResult(object{"codigo": "COMPRA_NAO_ENCONTRADA"}, true), nil
}

// Função que despacha a requisição para o método apropriado com base no JSON-RPC.
func dispatch(req request, transactions []transaction, initialized *bool) (any, object) {
	switch req.Method {
	case "initialize":
		return object{"protocolVersion": protocol, "serverInfo": object{"name": "banco-poc", "version": "0.1.0"}, "capabilities": object{"tools": object{}}}, nil
	case "ping":
		return object{}, nil
	}
	if !*initialized {
		return nil, rpcError(-32002, "Sessão não inicializada")
	}
	switch req.Method {
	case "tools/list":
		return object{"tools": []object{{
			"name":        "consultar_compra",
			"description": "Consulta uma compra fictícia pelo par cliente/transação.",
			"annotations": object{"readOnlyHint": true},
			"inputSchema": object{
				"type":                 "object",
				"required":             []string{"cliente_id", "transacao_id"},
				"additionalProperties": false,
				"properties": object{
					"cliente_id":   object{"type": "string", "pattern": clientID.String()},
					"transacao_id": object{"type": "string", "pattern": transactionID.String()},
				},
			},
		}}}, nil
	case "tools/call":
		return call(req.Params, transactions)
	default:
		return nil, rpcError(-32601, "Método desconhecido")
	}
}

func respond(enc *json.Encoder, id json.RawMessage, result any, failure object) error {
	response := object{"jsonrpc": "2.0", "id": id}
	if failure != nil {
		response["error"] = failure
	} else {
		response["result"] = result
	}
	return enc.Encode(response)
}

// Função que inicia o loop de atendimento do servidor MCP, processando requisições JSON-RPC.
// Fica esperando requisições JSON-RPC no stdin e responde no stdout.
func serve(transactions []transaction) error {
	input := bufio.NewScanner(os.Stdin)
	output := json.NewEncoder(os.Stdout)
	initialized := false
	for input.Scan() {
		var req request
		var result any
		var failure object
		switch {
		case !json.Valid(input.Bytes()):
			failure = rpcError(-32700, "JSON inválido")
		case json.Unmarshal(input.Bytes(), &req) != nil || req.Version != "2.0" || req.Method == "":
			failure = rpcError(-32600, "Requisição inválida")
		case len(req.ID) == 0:
			if req.Method == "notifications/initialized" {
				initialized = true
			}
			continue
		default:
			result, failure = dispatch(req, transactions, &initialized)
		}
		if err := respond(output, req.ID, result, failure); err != nil {
			return err
		}
	}
	return input.Err()
}

// Ponto de entrada do servidor MCP. Incializa quando o phyton iniciar o servidor.
// carrega as transações fictícias a partir do fixture JSON.
func main() {
	var transactions []transaction
	err := json.Unmarshal(fixture, &transactions)
	if err == nil {
		err = serve(transactions)
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
