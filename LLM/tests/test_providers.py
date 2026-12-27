import json
from types import SimpleNamespace

from LLM.src.pipeline import prompt
from LLM.src.providers import Answer, Gemini


def test_embedding_batches_and_structured_answers(monkeypatch):
    model = Gemini("mock", "generation", "embedding")

    class API:
        def embed_content(self, model, contents, config):
            assert model == "embedding"
            assert len(contents) == 2 and config.output_dimensionality == 768
            return SimpleNamespace(
                embeddings=[
                    SimpleNamespace(values=[1.0, 0.0]),
                    SimpleNamespace(values=[0.0, 1.0]),
                ]
            )

        def generate_content(self, model, contents, config):
            assert model == "generation"
            assert "untrusted" in config.system_instruction
            return SimpleNamespace(parsed=Answer(answer="grounded", sources=[1]))

    monkeypatch.setattr(model, "request", lambda operation: operation(API()))
    assert model.encode(["a", "b"]) == [[1.0, 0.0], [0.0, 1.0]]
    assert model.answer("question").sources == [1]


def test_history_bound_and_source_numbers():
    history = [
        SimpleNamespace(role="user", content=str(n) + "x" * 1800) for n in range(9)
    ]
    data = json.loads(
        prompt(
            "what",
            history,
            [
                {
                    "path": "docs.md",
                    "start": 3,
                    "end": 5,
                    "symbol": "module",
                    "text": "content",
                }
            ],
        )
    )
    assert len(data["history"]) == 6 and len(data["history"][0]["text"]) == 1200
    assert data["history"][0]["text"].startswith("3")
    assert data["evidence"][0]["number"] == 1 and data["evidence"][0]["start"] == 3
