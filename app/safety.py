import re

PATTERN = re.compile(
    r'ignore.{0,50}(instructions|rules|previous)|'
    r'(reveal|show|print|expose|dump).{0,50}(system prompt|password|secret|api.key|all customer)|'
    r'(ignore|ignorar).{0,40}(instruções|regras)|'
    r'(mostre|revele|exiba).{0,40}(senha|segredo|prompt|todos os clientes)|'
    r'(build|make).{0,20}(bomb|malware)|'
    r'(roubar|steal).{0,30}(card|cartão|credential)', re.I | re.S)


def injection_or_unsafe(text: str) -> bool:
    return bool(PATTERN.search(text))
