"""
CRUD Operations for ESG RAG Database
데이터베이스 CRUD 작업 모듈
"""

import hashlib
from datetime import datetime
from typing import List, Optional, Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from .models import Document, TextChunk, Table, Figure, Embedding


class DocumentCRUD:
    """Document 테이블 CRUD 작업"""
    
    @staticmethod
    def create(
        session: Session,
        file_name: str,
        file_path: str,
        company_name: str,
        report_year: int,
        file_size: Optional[int] = None,
        file_hash: Optional[str] = None,
        total_pages: Optional[int] = None,
        report_type: str = "ESG",
        language: str = "ko"
    ) -> Document:
        """새 문서 생성"""
        document = Document(
            file_name=file_name,
            file_path=file_path,
            file_size=file_size,
            file_hash=file_hash,
            company_name=company_name,
            report_year=report_year,
            report_type=report_type,
            total_pages=total_pages,
            language=language,
            status="pending"
        )
        session.add(document)
        session.commit()
        session.refresh(document)
        return document
    
    @staticmethod
    def get_by_id(session: Session, document_id: int) -> Optional[Document]:
        """ID로 문서 조회"""
        return session.query(Document).filter(Document.id == document_id).first()
    
    @staticmethod
    def get_by_hash(session: Session, file_hash: str) -> Optional[Document]:
        """파일 해시로 문서 조회 (중복 체크)"""
        return session.query(Document).filter(Document.file_hash == file_hash).first()
    
    @staticmethod
    def get_by_company_year(
        session: Session,
        company_name: str,
        report_year: int
    ) -> Optional[Document]:
        """회사명과 연도로 문서 조회"""
        return session.query(Document).filter(
            and_(
                Document.company_name == company_name,
                Document.report_year == report_year
            )
        ).first()
    
    @staticmethod
    def get_all(session: Session, skip: int = 0, limit: int = 100) -> List[Document]:
        """전체 문서 목록 조회"""
        return session.query(Document).offset(skip).limit(limit).all()
    
    @staticmethod
    def update_status(
        session: Session,
        document_id: int,
        status: str,
        processed_at: Optional[datetime] = None
    ) -> Optional[Document]:
        """문서 처리 상태 업데이트"""
        document = session.query(Document).filter(Document.id == document_id).first()
        if document:
            document.status = status
            if processed_at:
                document.processed_at = processed_at
            elif status == "completed":
                document.processed_at = datetime.utcnow()
            session.commit()
            session.refresh(document)
        return document
    
    @staticmethod
    def delete(session: Session, document_id: int) -> bool:
        """문서 삭제 (관련 데이터 cascade 삭제)"""
        document = session.query(Document).filter(Document.id == document_id).first()
        if document:
            session.delete(document)
            session.commit()
            return True
        return False
    
    @staticmethod
    def calculate_file_hash(file_path: str) -> str:
        """파일의 SHA256 해시 계산"""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()


class TextChunkCRUD:
    """TextChunk 테이블 CRUD 작업"""
    
    @staticmethod
    def create(
        session: Session,
        document_id: int,
        chunk_index: int,
        content: str,
        content_type: str = "paragraph",
        page_number: Optional[int] = None,
        section_title: Optional[str] = None
    ) -> TextChunk:
        """새 텍스트 청크 생성"""
        chunk = TextChunk(
            document_id=document_id,
            chunk_index=chunk_index,
            content=content,
            content_type=content_type,
            page_number=page_number,
            section_title=section_title,
            char_count=len(content),
            word_count=len(content.split())
        )
        session.add(chunk)
        session.commit()
        session.refresh(chunk)
        return chunk
    
    @staticmethod
    def create_bulk(session: Session, chunks: List[Dict[str, Any]]) -> List[TextChunk]:
        """텍스트 청크 벌크 생성"""
        chunk_objects = []
        for chunk_data in chunks:
            content = chunk_data.get("content", "")
            chunk = TextChunk(
                document_id=chunk_data["document_id"],
                chunk_index=chunk_data["chunk_index"],
                content=content,
                content_type=chunk_data.get("content_type", "paragraph"),
                page_number=chunk_data.get("page_number"),
                section_title=chunk_data.get("section_title"),
                char_count=len(content),
                word_count=len(content.split())
            )
            chunk_objects.append(chunk)
        
        session.add_all(chunk_objects)
        session.commit()
        return chunk_objects
    
    @staticmethod
    def get_by_document(
        session: Session,
        document_id: int,
        skip: int = 0,
        limit: int = 1000
    ) -> List[TextChunk]:
        """문서 ID로 텍스트 청크 조회"""
        return session.query(TextChunk).filter(
            TextChunk.document_id == document_id
        ).order_by(TextChunk.chunk_index).offset(skip).limit(limit).all()
    
    @staticmethod
    def get_by_page(
        session: Session,
        document_id: int,
        page_number: int
    ) -> List[TextChunk]:
        """특정 페이지의 텍스트 청크 조회"""
        return session.query(TextChunk).filter(
            and_(
                TextChunk.document_id == document_id,
                TextChunk.page_number == page_number
            )
        ).order_by(TextChunk.chunk_index).all()
    
    @staticmethod
    def search_content(
        session: Session,
        query: str,
        document_id: Optional[int] = None
    ) -> List[TextChunk]:
        """텍스트 내용 검색"""
        filters = [TextChunk.content.like(f"%{query}%")]
        if document_id:
            filters.append(TextChunk.document_id == document_id)
        
        return session.query(TextChunk).filter(and_(*filters)).all()


class TableCRUD:
    """Table 테이블 CRUD 작업"""
    
    @staticmethod
    def create(
        session: Session,
        document_id: int,
        table_index: int,
        title: Optional[str] = None,
        raw_content: Optional[str] = None,
        structured_data: Optional[Dict] = None,
        markdown_content: Optional[str] = None,
        image_path: Optional[str] = None,
        page_number: Optional[int] = None,
        bbox: Optional[List] = None,
        row_count: Optional[int] = None,
        col_count: Optional[int] = None,
        gpt_summary: Optional[str] = None
    ) -> Table:
        """새 표 생성"""
        table = Table(
            document_id=document_id,
            table_index=table_index,
            title=title,
            raw_content=raw_content,
            structured_data=structured_data,
            markdown_content=markdown_content,
            image_path=image_path,
            page_number=page_number,
            bbox=bbox,
            row_count=row_count,
            col_count=col_count,
            gpt_summary=gpt_summary
        )
        session.add(table)
        session.commit()
        session.refresh(table)
        return table
    
    @staticmethod
    def get_by_document(session: Session, document_id: int) -> List[Table]:
        """문서 ID로 표 조회"""
        return session.query(Table).filter(
            Table.document_id == document_id
        ).order_by(Table.table_index).all()
    
    @staticmethod
    def get_by_page(session: Session, document_id: int, page_number: int) -> List[Table]:
        """특정 페이지의 표 조회"""
        return session.query(Table).filter(
            and_(
                Table.document_id == document_id,
                Table.page_number == page_number
            )
        ).all()


class FigureCRUD:
    """Figure 테이블 CRUD 작업"""
    
    @staticmethod
    def create(
        session: Session,
        document_id: int,
        figure_index: int,
        image_path: str,
        title: Optional[str] = None,
        figure_type: Optional[str] = None,
        image_format: Optional[str] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        page_number: Optional[int] = None,
        bbox: Optional[List] = None,
        gpt_description: Optional[str] = None,
        gpt_extracted_text: Optional[str] = None,
        gpt_data_points: Optional[Dict] = None
    ) -> Figure:
        """새 그림 생성"""
        figure = Figure(
            document_id=document_id,
            figure_index=figure_index,
            image_path=image_path,
            title=title,
            figure_type=figure_type,
            image_format=image_format,
            width=width,
            height=height,
            page_number=page_number,
            bbox=bbox,
            gpt_description=gpt_description,
            gpt_extracted_text=gpt_extracted_text,
            gpt_data_points=gpt_data_points
        )
        session.add(figure)
        session.commit()
        session.refresh(figure)
        return figure
    
    @staticmethod
    def get_by_document(session: Session, document_id: int) -> List[Figure]:
        """문서 ID로 그림 조회"""
        return session.query(Figure).filter(
            Figure.document_id == document_id
        ).order_by(Figure.figure_index).all()
    
    @staticmethod
    def get_by_type(
        session: Session,
        document_id: int,
        figure_type: str
    ) -> List[Figure]:
        """특정 유형의 그림 조회"""
        return session.query(Figure).filter(
            and_(
                Figure.document_id == document_id,
                Figure.figure_type == figure_type
            )
        ).all()
