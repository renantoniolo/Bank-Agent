"""Redação opcional pelo Ollama local."""

import json
from urllib.request import Request, urlopen

# Função que gera a sugestão de fala do gerente usando o modelo LLM local.
def draft(decision, reason, next_step, model):
    # Constrói o prompt e o sistema de instruções para o modelo LLM.
    system = (
        "Você redige a fala de um gerente para um cliente em português do Brasil. "
        "Escreva duas frases curtas, dirigidas ao cliente, sem saudação, nome ou "
        "campos para preencher. Use apenas o motivo e o próximo passo informados. "
        "Não mencione códigos internos ou Aplicação. Não invente ações concluídas, "
        "prazos, valores, aprovações ou estornos. Responda apenas com a fala."
    )
    prompt = f"Resultado: {decision}\nMotivo: {reason}\nPróximo passo: {next_step}"
    payload = json.dumps({
        "model": model, "system": system, "prompt": prompt, "stream": False,
        "options": {"temperature": 0.2, "num_predict": 180},
    }).encode()
    # Envia a requisição para o modelo LLM local e obtém a resposta.
    request = Request(
        "http://127.0.0.1:11434/api/generate",
        data=payload, headers={"Content-Type": "application/json"},
    )
    # Cria a requisição HTTP para o modelo LLM local.
    with urlopen(request, timeout=45) as response:
        result = json.load(response)
    proposal = result["response"]
    if not isinstance(proposal, str) or not 1 <= len(proposal.strip()) <= 1000:
        raise ValueError("Resposta do modelo inválida.")
    # Valida a resposta do modelo LLM local.
    return proposal.strip()
