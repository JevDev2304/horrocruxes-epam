"""
deepeval DAG metric tests for Horrocruxes (10 cases).
Evaluates response quality: completeness → clarity → citations.
Reads pre-fetched answers from reports/answers/.
Run fetch_answers.sh first, then: deepeval test run scripts/test_dag.py -n 10
"""
import json
import os
from pathlib import Path
import pytest
from dotenv import load_dotenv
from google import genai as google_genai
from deepeval import assert_test
from deepeval.metrics import DAGMetric
from deepeval.metrics.dag import DeepAcyclicGraph, BinaryJudgementNode
from deepeval.metrics.dag.nodes import VerdictNode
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


judge = GeminiJudge()

# Level 3: Does the answer include citations or chapter references?
citations_node = BinaryJudgementNode(
    criteria="Does the actual output include citations, chapter references, or book sources to support its claims?",
    evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT],
    children=[
        VerdictNode(verdict=True, score=10),   # complete + clear + cited → 1.0
        VerdictNode(verdict=False, score=7),   # complete + clear, no citations → 0.7
    ],
)

# Level 2: Is the answer well-explained and clear?
clarity_node = BinaryJudgementNode(
    criteria="Is the actual output well-explained, clear, and sufficiently detailed to fully answer the question?",
    evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
    children=[
        VerdictNode(verdict=True, child=citations_node),  # clear → check citations
        VerdictNode(verdict=False, score=3),               # not clear → 0.3
    ],
)

# Level 1: Does the answer cover all aspects of the question?
completeness_node = BinaryJudgementNode(
    criteria="Does the actual output completely address all aspects of the input question without missing key information?",
    evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
    children=[
        VerdictNode(verdict=True, child=clarity_node),  # complete → check clarity
        VerdictNode(verdict=False, score=0),             # incomplete → 0.0
    ],
)

dag_metric = DAGMetric(
    name="Response Quality (DAG)",
    dag=DeepAcyclicGraph(root_nodes=[completeness_node]),
    threshold=0.7,
    model=judge,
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


def load_answer(idx: int) -> str:
    path = ANSWERS_DIR / f"answer_{idx}.json"
    if not path.exists():
        pytest.skip(f"answer_{idx}.json not found — run fetch_answers.sh first")
    answer = json.loads(path.read_text()).get("answer", "")
    if not answer:
        pytest.skip(f"answer_{idx}.json is empty — re-run fetch_answers.sh")
    return answer


@pytest.mark.parametrize("idx,question,expected", TEST_CASES)
def test_dag_quality(idx, question, expected):
    actual = load_answer(idx)
    test_case = LLMTestCase(input=question, actual_output=actual, expected_output=expected)
    assert_test(test_case, [dag_metric])
