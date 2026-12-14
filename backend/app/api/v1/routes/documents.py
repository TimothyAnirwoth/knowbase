import hashlib
import uuid
from io import BytesIO
from pathlib import PurePath
from typing import Annotated
from zipfile import BadZipFile, ZipFile

from fastapi import APIRouter, File, HTTPException, UploadFile, status
from sqlalchemy import select

from app.api.dependencies import CurrentUser, SessionDep, StorageDep
from app.core.config import get_settings
from app.ingestion.chunking import chunk_text
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.document_processing_job import DocumentProcessingJob
from app.models.knowledge_base import KnowledgeBase
from app.schemas.document import DocumentChunkRead, DocumentRead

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
        .with_for_update()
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
async def get_document(document_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Document:
    return await get_owned_document(document_id, session, user)


@router.post(
    "/documents/{document_id}/process",
    response_model=DocumentRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def process_document(
    document_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> Document:
    document = await get_owned_document(document_id, session, user)
    active_job = await session.scalar(
        select(DocumentProcessingJob).where(
            DocumentProcessingJob.document_id == document.id,
            DocumentProcessingJob.status.in_(["queued", "processing"]),
        )
    )
    if active_job is None:
        session.add(DocumentProcessingJob(document_id=document.id, status="queued"))
        document.status = "processing"
        document.error_message = None
        await session.commit()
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
