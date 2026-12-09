"""Redação opcional pelo Ollama local."""

import json
from urllib.request import Request, urlopen


def draft(decision, reason, next_step, model):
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
    request = Request(
        "http://127.0.0.1:11434/api/generate",
        data=payload, headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=45) as response:
        result = json.load(response)
    proposal = result["response"]
    if not isinstance(proposal, str) or not 1 <= len(proposal.strip()) <= 1000:
        raise ValueError("Resposta do modelo inválida.")
    return proposal.strip()
