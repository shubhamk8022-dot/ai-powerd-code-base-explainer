import json

from .providers import ProviderError

INSUFFICIENT = "I couldn’t verify that from the indexed code. Try naming a file or symbol, or add the missing source."


def prompt(question, history, evidence):
    return json.dumps(
        {
            "history": [
                {"role": m.role, "text": m.content[:1200]} for m in history[-6:]
            ],
            "evidence": [
                {
                    "number": i,
                    "path": c["path"],
                    "start": c["start"],
                    "end": c["end"],
                    "symbol": c["symbol"],
                    "code": c["text"],
                }
                for i, c in enumerate(evidence, 1)
            ],
            "question": question,
        },
        ensure_ascii=False,
    )


def ask(project, question, history, store, encoder, generator):
    if project.model != encoder.model:
        raise ProviderError(
            "Embedding settings changed. Re-index this project before asking questions."
        )
    previous = [m.content[:300] for m in history if m.role == "user"]
    query = question + ("\n" + previous[-1] if previous else "")
    evidence = store.search(project.id, project.collection, query, encoder)
    if not evidence:
        return INSUFFICIENT, []
    result = generator.answer(prompt(question, history, evidence))
    refs = [
        evidence[n - 1]
        for n in dict.fromkeys(result.sources)
        if 1 <= n <= len(evidence)
    ]
    if not refs or not result.answer.strip():
        return INSUFFICIENT, []
    return result.answer[:15000], refs
