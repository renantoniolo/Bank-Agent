import argparse
import asyncio
import json
import re
from pathlib import Path
from urllib.error import URLError

from .llm import draft
from .mcp import MCPClient, MCPError

SERVER = Path(__file__).resolve().parents[1] / "bin" / "bank-mcp"
WINDOW_DAYS = 60

# Função que realiza a triagem de uma compra com base em seu status e tempo desde a compra.
def triage(purchase):
    if purchase["contestacao_aberta"]:
        return ("EM_ANDAMENTO", "Já existe uma contestação para a compra.",
                "Consulte o andamento do caso existente.")
    if purchase["status"] == "pendente":
        return ("AGUARDAR_LIQUIDACAO", "A compra ainda está pendente.",
                "Acompanhe a compra e reavalie caso ela seja liquidada.")
    if purchase["status"] != "liquidada":
        return ("REVISAO_MANUAL", "A situação da compra exige análise.",
                "Encaminhe o caso ao time responsável.")
    if purchase["dias_desde_compra"] > WINDOW_DAYS:
        return ("REVISAO_MANUAL", "A compra ultrapassou a janela da Aplicação.",
                "Encaminhe o caso ao time responsável.")
    return ("APTA_PARA_ANALISE", "Compra liquidada e dentro da janela da Aplicação.",
            "Confirme o relato do cliente e encaminhe a solicitação para análise.")

# Função que realiza a triagem de uma compra com base em seu status e tempo desde a compra.
async def lookup(server, client, transaction):
    process = await asyncio.create_subprocess_exec(
        server, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
    )
    try:
        # Inicializa o cliente MCP e estabelece comunicação com o servidor.
        mcp = MCPClient(process)
        await mcp.initialize()
        return await mcp.call("consultar_compra", {
            "cliente_id": client, "transacao_id": transaction,
        })
    finally:
        process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), timeout=1)
        except TimeoutError:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()

# Função que realiza a consulta de uma transação no servidor MCP.
async def run(args):
    # Realiza a consulta da transação no servidor MCP.
    result = await lookup(args.servidor, args.cliente, args.transacao)
    data = result["structuredContent"]
    if result.get("isError"):
        if data.get("codigo") != "COMPRA_NAO_ENCONTRADA":
            raise MCPError("O servidor rejeitou a consulta.")
        return {
            "resultado": "COMPRA_NAO_ENCONTRADA",
            "orientacao_gerente": "Confira os identificadores com o cliente.",
            "redacao": "dispensada",
        }

    purchase = data["compra"]
    # Realiza a triagem da compra obtida.
    decision, reason, next_step = triage(purchase)
    text = f"Entendo sua preocupação. {reason} Posso ajudar com o próximo passo."
    source = "modelo_desativado"
    # Se o argumento --sem-llm não for fornecido, tenta gerar o texto usando o modelo LLM.
    if not args.sem_llm:
        try:
            text = await asyncio.to_thread(draft, decision, reason, next_step, args.modelo)
            source = "ollama"
        except (URLError, TimeoutError, ValueError, KeyError, TypeError):
            source = "contingencia_llm_indisponivel"
    # Retorna o resultado da triagem, incluindo a sugestão de fala e a fonte do texto.
    return {
        "resultado": decision,
        "motivo": reason,
        "orientacao_gerente": next_step,
        "compra": purchase,
        "sugestao_de_fala_para_revisao": text,
        "redacao": source,
    }

# Função principal do script, aqui inicia a execução do programa.
def main():
    parser = argparse.ArgumentParser(description="Triagem de contestação de compra.")
    parser.add_argument("--cliente", required=True, help="Identificador como C-001.")
    parser.add_argument("--transacao", required=True, help="Identificador como T-1001.")
    parser.add_argument("--servidor", default=str(SERVER), help="Caminho do executável MCP.")
    parser.add_argument("--modelo", default="qwen2.5:0.5b", help="Modelo instalado no Ollama local.")
    parser.add_argument("--sem-llm", action="store_true", help="Usa texto fixo para demonstração offline.")
    args = parser.parse_args()
    if not re.fullmatch(r"C-[0-9]{3}", args.cliente):
        parser.error("--cliente deve seguir o formato C-001.")
    if not re.fullmatch(r"T-[0-9]{4}", args.transacao):
        parser.error("--transacao deve seguir o formato T-1001.")
    try:
        result = asyncio.run(run(args))
    except (MCPError, OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Falha na consulta MCP: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
