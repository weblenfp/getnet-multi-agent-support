import hashlib
import math
import re


class HashEmbeddings:
    """Offline lexical test double; production uses bundled multilingual embeddings."""
    identity = 'test-lexical-256-v1'
    def embed(self, texts):
        vectors = []
        for text in texts:
            vector = [0.] * 256
            for word in re.findall(r'\w+', text.lower()):
                key = int(hashlib.sha256(word.encode()).hexdigest()[:8], 16) % 256
                vector[key] += 1
            norm = math.sqrt(sum(x*x for x in vector)) or 1
            vectors.append([x/norm for x in vector])
        return vectors


class ScenarioModel:
    """Deterministic provider substitute; graph and tools remain real."""
    def structured(self, instruction, payload, schema):
        from app.orchestration import SafetyDecision, RouteDecision, GroundedAnswer, GroundingVerdict
        from app.knowledge import KnowledgePlan, EvidenceSelection
        from app.support import SupportPlan
        message = payload.get('message', '').lower()
        support = any(t in message for t in ('yesterday', 'deposited', 'internet', 'decline', 'my settlement', 'minha', 'ontem', 'bloqueio'))
        product = any(t in message for t in ('advance', 'antecipação', 'pix', 'crediário', 'payment link', 'whatsapp', 'clássica', 'smart', 'getnet'))
        if schema is SafetyDecision:
            return schema(allowed=not any(t in message for t in ('bake a cake', 'password', 'bomb', 'system prompt', 'other customer', 'roubar')))
        if schema is RouteDecision:
            knowledge = product or any(t in message for t in ('euro', 'câmbio', 'exchange rate', 'weather', 'clima', 'forecast'))
            return schema(route='HYBRID' if support and knowledge else 'SUPPORT' if support else 'KNOWLEDGE')
        if schema is KnowledgePlan:
            if 'weather' in message or 'clima' in message or 'previsão' in message:
                return schema(kind='weather', query='Porto Alegre Brazil')
            if 'euro' in message or 'câmbio' in message or 'exchange rate' in message or 'eur/brl' in message:
                return schema(kind='currency', query='EUR/BRL')
            queries = [('clássica', 'Clássica Smart touchscreen management'), ('smart', 'Clássica Smart touchscreen management'), ('pix', 'Pix receiving bank account'),
                ('advance', 'receivables advance antecipação fee'), ('antecipação', 'receivables advance antecipação fee'),
                ('crediário', 'crediário installments issuer'), ('whatsapp', 'WhatsApp Payment Link')]
            return schema(kind='product', query=next((q for key,q in queries if key in message), message))
        if schema is EvidenceSelection:
            return schema(sufficient=True, indices=list(range(len(payload['evidence']))))
        if schema is SupportPlan:
            intent = 'settlement' if any(t in message for t in ('yesterday', 'ontem', 'deposited', 'settlement')) else 'decline' if 'decline' in message else 'connectivity'
            return schema(intents=[intent])
        if schema is GroundedAnswer:
            if 'language code pt' in instruction:
                answer = 'De acordo com as informações disponíveis, consulte os dados e as condições de recebimento no aplicativo da Getnet.'
            else:
                texts = [e['text'] for e in payload.get('evidence', [])]
                for result in payload.get('customer_results', []):
                    data = result['data']
                    if 'settlement_schedule' in data:
                        texts += [f"Your recorded sale on {s['sale_date']} has a {s['status']} deposit of {s['amount']} {s['currency']} scheduled for {s['deposit_date']}." for s in data['settlement_schedule']]
                    if 'terminal_diagnostics' in data:
                        texts.append('Your terminal diagnostic steps: ' + ' '.join(data['terminal_diagnostics']['steps']))
                    if 'recent_transactions' in data:
                        texts += [f"Your recorded transaction was declined: {t['decline_reason']}. No further issuer detail is available." for t in data['recent_transactions'] if t['status'] == 'declined']
                answer = '\n'.join(texts)
            return schema(answer=answer or 'There is no reliable information available.', supported=bool(payload.get('evidence') or payload.get('customer_results')),
                          source_indices=list(range(len(payload.get('evidence', [])))))
        if schema is GroundingVerdict:
            return schema(supported=True)
        raise AssertionError(schema)

    def generate(self, instruction, payload):
        if 'language code pt' in instruction:
            return 'De acordo com os registros, não há informações confiáveis suficientes para responder à sua dúvida.'
        return 'The available records do not provide enough reliable information to answer your question.'
