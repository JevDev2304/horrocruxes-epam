"""
deepeval GEval tests — reads pre-fetched Lambda answers from reports/answers/.
Run fetch_answers.sh first, then: deepeval test run scripts/test_geval.py
"""
import json
import os
import re
from pathlib import Path
import pytest
from dotenv import load_dotenv
from google import genai as google_genai
from deepeval import assert_test
from deepeval.metrics import GEval
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, SingleTurnParams

load_dotenv()

ANSWERS_DIR = Path(__file__).parent.parent / "reports" / "answers"
JUDGE_MODEL = os.environ.get("ORCHESTRATOR_MODEL", "gemini-2.5-flash")


class GeminiJudge(DeepEvalBaseLLM):
    def __init__(self):
        self._client = google_genai.Client()

    def load_model(self):
        return self._client

    def generate(self, prompt: str, schema=None) -> str:
        return self._client.models.generate_content(model=JUDGE_MODEL, contents=prompt).text

    async def a_generate(self, prompt: str, schema=None) -> str:
        return self.generate(prompt, schema)

    def get_model_name(self) -> str:
        return JUDGE_MODEL


correctness = GEval(
    name="Correctness",
    criteria="Determine if the actual output correctly answers the question and matches the expected output. Focus on factual accuracy.",
    evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT, SingleTurnParams.EXPECTED_OUTPUT],
    threshold=0.7,
    model=GeminiJudge(),
)

TEST_CASES = [
    (0, "What is Harry Potters Patronus?", "Harry Potter's Patronus is a stag, the same form as his father James Potter's Animagus."),
    (1, "What is Voldemorts real name?", "Voldemort's real name is Tom Marvolo Riddle, an anagram of 'I am Lord Voldemort'."),
    (2, "How many Horcruxes did Voldemort create and what are they?", "Voldemort created 7 Horcruxes: Tom Riddle's diary, Marvolo Gaunt's ring, Slytherin's locket, Hufflepuff's cup, Ravenclaw's diadem, Nagini the snake, and Harry Potter himself (unintentional)."),
    (3, "Who betrayed Harrys parents to Voldemort?", "Peter Pettigrew (Wormtail) betrayed James and Lily Potter. He was the real Secret Keeper, not Sirius Black."),
    (4, "Who killed Dumbledore and why?", "Severus Snape killed Dumbledore on Dumbledore's own orders, to maintain his cover and spare Draco. Dumbledore was already dying from the Horcrux ring curse."),
    (5, "What are the three Deathly Hallows?", "The Elder Wand, the Resurrection Stone, and the Invisibility Cloak. Possessing all three makes one Master of Death."),
    (6, "Who are the four Marauders and what are their nicknames?", "James Potter (Prongs), Sirius Black (Padfoot), Remus Lupin (Moony), Peter Pettigrew (Wormtail). They created the Marauder's Map."),
    (7, "What is the prophecy about Harry Potter?", "Neither can live while the other survives. The chosen one has power Voldemort knows not — love. Voldemort marked Harry as his equal."),
    (8, "How does Sirius Black die?", "Sirius is killed by Bellatrix Lestrange during the battle at the Department of Mysteries. He falls backwards through the Veil of Death."),
    (9, "What is Harry Potters scar and why does he have it?", "Harry's lightning bolt scar was created when Voldemort's Killing Curse rebounded due to Lily's sacrifice. It also made Harry an unintentional Horcrux."),
]


def strip_citations(text: str) -> str:
    text = re.sub(r"\([^)]*Ch\.[^)]*\)", "", text)
    text = re.sub(r"\nReference:.*", "", text, flags=re.DOTALL)
    text = re.sub(r"\s{2,}", " ", text).strip()
    return text


def load_answer(idx: int) -> str:
    path = ANSWERS_DIR / f"answer_{idx}.json"
    if not path.exists():
        pytest.skip(f"answer_{idx}.json not found — run fetch_answers.sh first")
    answer = json.loads(path.read_text()).get("answer", "")
    if not answer:
        pytest.skip(f"answer_{idx}.json is empty (likely a 503) — re-run fetch_answers.sh")
    return strip_citations(answer)


@pytest.mark.parametrize("idx,question,expected", TEST_CASES)
def test_correctness(idx, question, expected):
    actual = load_answer(idx)
    test_case = LLMTestCase(input=question, actual_output=actual, expected_output=expected)
    assert_test(test_case, [correctness])
