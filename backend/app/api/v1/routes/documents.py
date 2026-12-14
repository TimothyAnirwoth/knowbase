import hashlib
import uuid
from datetime import UTC, datetime
from io import BytesIO
from pathlib import PurePath
from typing import Annotated
from zipfile import BadZipFile, ZipFile

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload

from app.api.dependencies import CurrentUser, SessionDep, StorageDep
from app.core.config import get_settings
from app.ingestion.chunking import chunk_text
from app.ingestion.extractors import ExtractionError, extract_text
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.knowledge_base import KnowledgeBase
from app.schemas.document import DocumentChunkRead, DocumentRead
from app.storage.local import LocalStorage

router = APIRouter(tags=["documents"])
ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}


def validate_file(filename: str, content_type: str, content: bytes) -> str:
    safe_name = filename.replace("\\", "/")
    extension = PurePath(safe_name).suffix.lower()
    expected_type = ALLOWED_TYPES.get(extension)
    accepted_types = {expected_type, "application/octet-stream"}
    if extension == ".md":
        accepted_types.add("text/plain")
    if expected_type is None or content_type not in accepted_types:
        raise HTTPException(status_code=415, detail="Unsupported file type")
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")
    if extension == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="File content does not match PDF format")
    if extension == ".docx":
        try:
            with ZipFile(BytesIO(content)) as archive:
                names = archive.namelist()
                valid_docx = "[Content_Types].xml" in names and "word/document.xml" in names
        except BadZipFile:
            valid_docx = False
        if not valid_docx:
            raise HTTPException(status_code=400, detail="File content does not match DOCX format")
    if extension in {".txt", ".md"}:
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(
                status_code=400, detail="Text files must use UTF-8 encoding"
            ) from None
    return extension.lstrip(".")


async def get_owned_document(
    document_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> Document:
    document = await session.scalar(
        select(Document)
        .join(KnowledgeBase)
        .where(Document.id == document_id, KnowledgeBase.owner_id == user.id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.post(
    "/knowledge-bases/{knowledge_base_id}/documents",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    knowledge_base_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    storage: StorageDep,
    file: Annotated[UploadFile, File()],
) -> Document:
    knowledge_base = await session.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.owner_id == user.id,
        )
    )
    if knowledge_base is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    settings = get_settings()
    content = await file.read(settings.max_upload_size_bytes + 1)
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(status_code=413, detail="File exceeds the upload size limit")
    extension = validate_file(file.filename or "", file.content_type or "", content)
    document_id = uuid.uuid4()
    storage_key = LocalStorage.build_key(user.id, document_id, extension)
    await storage.save(storage_key, content)
    safe_filename = PurePath((file.filename or "upload").replace("\\", "/")).name[:255]
    document = Document(
        id=document_id,
        knowledge_base_id=knowledge_base.id,
        original_filename=safe_filename,
        storage_key=storage_key,
        content_type=ALLOWED_TYPES[f".{extension}"],
        extension=extension,
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        status="uploaded",
    )
    session.add(document)
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        await storage.delete(storage_key)
        raise
    await session.refresh(document)
    return document


@router.get(
    "/knowledge-bases/{knowledge_base_id}/documents",
    response_model=list[DocumentRead],
)
async def list_documents(
    knowledge_base_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> list[Document]:
    knowledge_base = await session.scalar(
        select(KnowledgeBase.id).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.owner_id == user.id,
        )
    )
    if knowledge_base is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    result = await session.scalars(
        select(Document)
        .where(Document.knowledge_base_id == knowledge_base_id)
        .order_by(Document.created_at.desc())
    )
    return list(result.all())


@router.get("/documents/{document_id}", response_model=DocumentRead)
async def get_document(
    document_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> Document:
    return await get_owned_document(document_id, session, user)


@router.post("/documents/{document_id}/process", response_model=DocumentRead)
async def process_document(
    document_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    storage: StorageDep,
) -> Document:
    document = await get_owned_document(document_id, session, user)
    document.status = "processing"
    document.error_message = None
    await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
    await session.commit()

    try:
        binary = await storage.read(document.storage_key)
        pages = extract_text(binary, document.extension)
        settings = get_settings()
        new_chunks: list[DocumentChunk] = []
        for page_number, page_text in pages:
            for content in chunk_text(
                page_text, settings.chunk_size_chars, settings.chunk_overlap_chars
            ):
                new_chunks.append(
                    DocumentChunk(
                        document_id=document.id,
                        chunk_index=len(new_chunks),
                        content=content,
                        page_number=page_number,
                        character_count=len(content),
                    )
                )
        if not new_chunks:
            raise ExtractionError("No extractable text was found in this document")
        session.add_all(new_chunks)
        document.status = "ready"
        document.extracted_at = datetime.now(UTC)
        document.error_message = None
        await session.commit()
    except (OSError, ExtractionError, ValueError):
        await session.rollback()
        document = await get_owned_document(document_id, session, user)
        document.status = "failed"
        document.error_message = "Document processing failed. Check the file and try again."
        await session.commit()
        raise HTTPException(status_code=422, detail=document.error_message) from None

    await session.refresh(document)
    return document


@router.get("/documents/{document_id}/chunks", response_model=list[DocumentChunkRead])
async def list_document_chunks(
    document_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> list[DocumentChunk]:
    await get_owned_document(document_id, session, user)
    result = await session.scalars(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index)
    )
    return list(result.all())


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    storage: StorageDep,
) -> None:
    document = await get_owned_document(document_id, session, user)
    await storage.delete(document.storage_key)
    await session.delete(document)
    await session.commit()
