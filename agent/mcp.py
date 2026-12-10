"""Cliente stdio para o subconjunto MCP usado pela Aplicação."""

import asyncio
import json


class MCPError(RuntimeError):
    pass


class MCPClient:
    def __init__(self, process):
        self.process = process
        self.request_id = 0

    # Inicializa o cliente MCP com o processo fornecido.
    async def send(self, message):
        payload = json.dumps({"jsonrpc": "2.0", **message}).encode()
        self.process.stdin.write(payload + b"\n")
        await self.process.stdin.drain()
        
    # Envia uma mensagem JSON-RPC para o servidor MCP.
    async def request(self, method, params=None):
        self.request_id += 1
        message = {"id": self.request_id, "method": method}
        if params is not None:
            message["params"] = params
        async with asyncio.timeout(10):
            await self.send(message)
            line = await self.process.stdout.readline()
        if not line:
            raise MCPError("Servidor MCP encerrou sem responder.")
        response = json.loads(line)
        if response.get("jsonrpc") != "2.0" or response.get("id") != self.request_id:
            raise MCPError("Resposta MCP inesperada.")
        if "error" in response:
            raise MCPError(response["error"]["message"])
        return response["result"]

    # Inicializa a comunicação com o servidor MCP e verifica compatibilidade.
    async def initialize(self):
        version = "2025-06-18"
        result = await self.request("initialize", {
            "protocolVersion": version,
            "capabilities": {},
            "clientInfo": {"name": "agente-bancario", "version": "0.1.0"},
        })
        if result["protocolVersion"] != version or "tools" not in result["capabilities"]:
            raise MCPError("Servidor MCP incompatível.")
        await self.send({"method": "notifications/initialized"})

    # Realiza a chamada de uma ferramenta específica no servidor MCP.
    async def call(self, name, arguments):
        return await self.request("tools/call", {"name": name, "arguments": arguments})
