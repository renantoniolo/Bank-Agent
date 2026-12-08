import asyncio
import json
import subprocess
import sys
import unittest
from io import BytesIO

from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import URLError

from agent.__main__ import SERVER, run, triage
from agent.mcp import MCPClient


class TestPOC(unittest.TestCase):
    def test_cli_com_servidor_real(self):
        cases = [
            ("C-001", "T-1001", "APTA_PARA_ANALISE"),
            ("C-001", "T-1002", "AGUARDAR_LIQUIDACAO"),
            ("C-001", "T-1003", "REVISAO_MANUAL"),
            ("C-001", "T-1004", "EM_ANDAMENTO"),
            ("C-002", "T-1005", "APTA_PARA_ANALISE"),
            ("C-001", "T-1005", "COMPRA_NAO_ENCONTRADA"),
            ("C-001", "T-9999", "COMPRA_NAO_ENCONTRADA"),
        ]
        for client, transaction, expected in cases:
            with self.subTest(client=client, transaction=transaction):
                output = subprocess.check_output([
                    sys.executable, "-m", "agent", "--cliente", client,
                    "--transacao", transaction, "--sem-llm",
                ], text=True, timeout=15)
                result = json.loads(output)
                self.assertEqual(result["resultado"], expected)
                self.assertEqual("compra" in result, expected != "COMPRA_NAO_ENCONTRADA")

    def test_limite_da_janela(self):
        purchase = {"status": "liquidada", "contestacao_aberta": False}
        self.assertEqual(triage({**purchase, "dias_desde_compra": 60})[0], "APTA_PARA_ANALISE")
        self.assertEqual(triage({**purchase, "dias_desde_compra": 61})[0], "REVISAO_MANUAL")

    def test_llm_redige_e_indisponibilidade_preserva_decisao(self):
        args = SimpleNamespace(servidor=SERVER, cliente="C-001", transacao="T-1001",
                               sem_llm=False, modelo="qwen2.5:3b")
        with patch("agent.llm.urlopen", return_value=BytesIO(b'{"response":"Posso orientar voce."}')) as http:
            result = asyncio.run(run(args))
            request = http.call_args.args[0]
            payload = json.loads(request.data)
            self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/generate")
            self.assertEqual(payload["model"], args.modelo)
            self.assertIn("APTA_PARA_ANALISE", payload["prompt"])
            self.assertNotIn("C-001", payload["prompt"])
            self.assertNotIn("Livraria Horizonte", payload["prompt"])
        self.assertEqual(result["redacao"], "ollama")
        self.assertEqual(result["sugestao_de_fala_para_revisao"], "Posso orientar voce.")
        with patch("agent.llm.urlopen", side_effect=URLError("offline")):
            fallback = asyncio.run(run(args))
        self.assertEqual(fallback["redacao"], "contingencia_llm_indisponivel")
        self.assertEqual(fallback["resultado"], result["resultado"])
        self.assertEqual(fallback["orientacao_gerente"], result["orientacao_gerente"])

    def test_catalogo_mcp(self):
        async def discover():
            server = await asyncio.create_subprocess_exec(
                SERVER, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            )
            try:
                mcp = MCPClient(server)
                await mcp.initialize()
                return await mcp.request("tools/list")
            finally:
                server.stdin.close()
                await server.wait()

        [tool] = asyncio.run(discover())["tools"]
        self.assertEqual(tool["name"], "consultar_compra")
        self.assertTrue(tool["annotations"]["readOnlyHint"])


if __name__ == "__main__":
    unittest.main()
