from pathlib import Path

_BASE_DIR = Path(__file__).parent.parent

BOOKS: dict[int, dict] = {
    1: {
        "title": "Harry Potter and the Philosopher's Stone",
        "short": "PS",
        "s3_file": "Book1.txt",
        "characters_file": "book_1_characters.txt",
        "summary_file": "book_1_summary.txt",
    },
    2: {
        "title": "Harry Potter and the Chamber of Secrets",
        "short": "CoS",
        "s3_file": "Book2.txt",
        "characters_file": "book_2_characters.txt",
        "summary_file": "book_2_summary.txt",
    },
    3: {
        "title": "Harry Potter and the Prisoner of Azkaban",
        "short": "PoA",
        "s3_file": "Book3.txt",
        "characters_file": "book_3_characters.txt",
        "summary_file": "book_3_summary.txt",
    },
    4: {
        "title": "Harry Potter and the Goblet of Fire",
        "short": "GoF",
        "s3_file": "Book4.txt",
        "characters_file": "book_4_characters.txt",
        "summary_file": "book_4_summary.txt",
    },
    5: {
        "title": "Harry Potter and the Order of the Phoenix",
        "short": "OotP",
        "s3_file": "Book5.txt",
        "characters_file": "book_5_characters.txt",
        "summary_file": "book_5_summary.txt",
    },
    6: {
        "title": "Harry Potter and the Half-Blood Prince",
        "short": "HBP",
        "s3_file": "Book6.txt",
        "characters_file": "book_6_characters.txt",
        "summary_file": "book_6_summary.txt",
    },
    7: {
        "title": "Harry Potter and the Deathly Hallows",
        "short": "DH",
        "s3_file": "Book7.txt",
        "characters_file": "book_7_characters.txt",
        "summary_file": "book_7_summary.txt",
    },
}

KNOWLEDGE_BASE_DIR = _BASE_DIR / "knowledge_base"
