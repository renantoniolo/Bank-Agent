package main

import (
	"encoding/json"
	"testing"
)

func TestConsultarCompraRejeitaArgumentosInvalidos(t *testing.T) {
	cases := map[string]object{
		"cliente inválido":   {"cliente_id": "C-02", "transacao_id": "T-1006"},
		"transação inválida": {"cliente_id": "C-002", "transacao_id": "1006"},
		"campo ausente":      {"cliente_id": "C-002"},
		"campo extra":        {"cliente_id": "C-002", "transacao_id": "T-1006", "extra": "valor"},
	}
	for name, args := range cases {
		t.Run(name, func(t *testing.T) {
			params, err := json.Marshal(object{"name": "consultar_compra", "arguments": args})
			if err != nil {
				t.Fatal(err)
			}
			// A compra está disponível caso a validação aceite os argumentos.
			transactions := []transaction{{ID: "T-1006", ClientID: "C-002"}}
			result, failure := call(params, transactions)
			if failure != nil {
				t.Fatalf("erro JSON-RPC inesperado: %v", failure)
			}
			response, ok := result.(object)
			if !ok || response["isError"] != true {
				t.Fatalf("esperava erro da ferramenta, retornou %v", result)
			}
			content, ok := response["structuredContent"].(object)
			if !ok || content["codigo"] != "ARGUMENTOS_INVALIDOS" {
				t.Fatalf("esperava ARGUMENTOS_INVALIDOS, retornou %v", response)
			}
		})
	}
}
