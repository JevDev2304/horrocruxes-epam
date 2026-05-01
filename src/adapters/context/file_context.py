from src.domain.models import BookContext
from src.domain.ports import ContextStorePort
from src.domain.registry import BOOKS, KNOWLEDGE_BASE_DIR


class FileContextAdapter(ContextStorePort):
    """Secondary adapter: reads lightweight .txt context files from knowledge_base/."""

    def _read(self, filename: str) -> str:
        path = KNOWLEDGE_BASE_DIR / filename
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8")

    def load_book(self, book_id: int) -> BookContext:
        meta = BOOKS[book_id]
        return BookContext(
            book_id=book_id,
            title=meta["title"],
            short=meta["short"],
            characters_and_places=self._read(meta["characters_file"]),
            summary=self._read(meta["summary_file"]),
        )

    def load_all(self) -> list[BookContext]:
        return [self.load_book(book_id) for book_id in BOOKS]
