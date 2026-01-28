"""
Database Models for ESG RAG Chatbot
Based on Notion RAG DB Schema Design

이 프로젝트는 PDF 추출 데이터(구조화 텍스트, 표, 그림, 검증 결과)를 MySQL에 저장하여
검색과 분석 유연성을 확보하는 것을 목표로 합니다.
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Float,
    ForeignKey,
    JSON,
    LargeBinary,
    Index,
    Boolean,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Document(Base):
    """
    원본 PDF 문서 메타데이터
    """
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 문서 기본 정보
    file_name = Column(String(255), nullable=False, comment="원본 파일명")
    file_path = Column(String(500), nullable=False, comment="저장 경로")
    file_size = Column(Integer, comment="파일 크기 (bytes)")
    file_hash = Column(String(64), unique=True, comment="SHA256 해시 (중복 체크용)")
    
    # 회사/보고서 정보
    company_name = Column(String(100), nullable=False, comment="회사명")
    report_year = Column(Integer, nullable=False, comment="보고서 연도")
    report_type = Column(String(50), default="ESG", comment="보고서 유형")
    
    # 문서 메타데이터
    total_pages = Column(Integer, comment="총 페이지 수")
    language = Column(String(10), default="ko", comment="언어 코드")
    
    # 처리 상태
    status = Column(String(20), default="pending", comment="처리 상태: pending, processing, completed, failed")
    processed_at = Column(DateTime, comment="처리 완료 시간")
    
    # 타임스탬프
    created_at = Column(DateTime, default=datetime.utcnow, comment="생성 시간")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="수정 시간")
    
    # Relationships
    text_chunks = relationship("TextChunk", back_populates="document", cascade="all, delete-orphan")
    tables = relationship("Table", back_populates="document", cascade="all, delete-orphan")
    figures = relationship("Figure", back_populates="document", cascade="all, delete-orphan")
    
    # Indexes
    __table_args__ = (
        Index("idx_company_year", "company_name", "report_year"),
        Index("idx_status", "status"),
    )

    def __repr__(self):
        return f"<Document(id={self.id}, company='{self.company_name}', year={self.report_year})>"


class TextChunk(Base):
    """
    추출된 텍스트 청크
    PDF에서 추출한 구조화된 텍스트 조각
    """
    __tablename__ = "text_chunks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    
    # 청크 정보
    chunk_index = Column(Integer, nullable=False, comment="문서 내 청크 순서")
    content = Column(Text, nullable=False, comment="텍스트 내용")
    content_type = Column(String(50), default="paragraph", comment="내용 유형: paragraph, heading, list, etc.")
    
    # 위치 정보
    page_number = Column(Integer, comment="페이지 번호")
    section_title = Column(String(255), comment="섹션 제목")
    
    # 메타데이터
    char_count = Column(Integer, comment="문자 수")
    word_count = Column(Integer, comment="단어 수")
    
    # 임베딩 정보 (선택적으로 여기에 저장 가능)
    embedding_id = Column(String(100), comment="외부 벡터 DB 임베딩 ID")
    
    # 타임스탬프
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationship
    document = relationship("Document", back_populates="text_chunks")
    
    # Indexes
    __table_args__ = (
        Index("idx_document_chunk", "document_id", "chunk_index"),
        Index("idx_page_number", "page_number"),
    )

    def __repr__(self):
        return f"<TextChunk(id={self.id}, doc_id={self.document_id}, page={self.page_number})>"


class Table(Base):
    """
    추출된 표 데이터
    PDF에서 추출한 표/테이블 정보
    """
    __tablename__ = "tables"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    
    # 표 기본 정보
    table_index = Column(Integer, nullable=False, comment="문서 내 표 순서")
    title = Column(String(500), comment="표 제목/캡션")
    
    # 표 데이터
    raw_content = Column(Text, comment="원본 추출 텍스트")
    structured_data = Column(JSON, comment="구조화된 JSON 데이터")
    markdown_content = Column(Text, comment="마크다운 형식 표")
    
    # 이미지 정보
    image_path = Column(String(500), comment="표 이미지 저장 경로")
    
    # 위치 정보
    page_number = Column(Integer, comment="페이지 번호")
    bbox = Column(JSON, comment="바운딩 박스 좌표 [x1, y1, x2, y2]")
    
    # 메타데이터
    row_count = Column(Integer, comment="행 수")
    col_count = Column(Integer, comment="열 수")
    
    # GPT 분석 결과
    gpt_summary = Column(Text, comment="GPT 생성 표 요약")
    
    # 임베딩 정보
    embedding_id = Column(String(100), comment="외부 벡터 DB 임베딩 ID")
    
    # 타임스탬프
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationship
    document = relationship("Document", back_populates="tables")
    
    # Indexes
    __table_args__ = (
        Index("idx_document_table", "document_id", "table_index"),
    )

    def __repr__(self):
        return f"<Table(id={self.id}, doc_id={self.document_id}, title='{self.title[:30] if self.title else 'N/A'}...')>"


class Figure(Base):
    """
    추출된 그림/도표 메타데이터 및 GPT 설명
    PDF에서 추출한 이미지, 차트, 다이어그램 등
    """
    __tablename__ = "figures"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    
    # 그림 기본 정보
    figure_index = Column(Integer, nullable=False, comment="문서 내 그림 순서")
    title = Column(String(500), comment="그림 제목/캡션")
    figure_type = Column(String(50), comment="그림 유형: chart, diagram, photo, infographic, etc.")
    
    # 이미지 정보
    image_path = Column(String(500), nullable=False, comment="이미지 저장 경로")
    image_format = Column(String(10), comment="이미지 포맷: png, jpg, etc.")
    width = Column(Integer, comment="이미지 너비 (px)")
    height = Column(Integer, comment="이미지 높이 (px)")
    
    # 위치 정보
    page_number = Column(Integer, comment="페이지 번호")
    bbox = Column(JSON, comment="바운딩 박스 좌표 [x1, y1, x2, y2]")
    
    # GPT 분석 결과 (멀티모달)
    gpt_description = Column(Text, comment="GPT Vision 생성 이미지 설명")
    gpt_extracted_text = Column(Text, comment="GPT가 이미지에서 추출한 텍스트")
    gpt_data_points = Column(JSON, comment="GPT가 추출한 데이터 포인트 (차트의 경우)")
    
    # 임베딩 정보
    embedding_id = Column(String(100), comment="외부 벡터 DB 임베딩 ID")
    
    # 타임스탬프
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationship
    document = relationship("Document", back_populates="figures")
    
    # Indexes
    __table_args__ = (
        Index("idx_document_figure", "document_id", "figure_index"),
        Index("idx_figure_type", "figure_type"),
    )

    def __repr__(self):
        return f"<Figure(id={self.id}, doc_id={self.document_id}, type='{self.figure_type}')>"


class Embedding(Base):
    """
    벡터 임베딩 저장 (선택적 - ChromaDB 대신 MySQL에 저장할 경우)
    대규모 데이터의 경우 별도 벡터 DB 권장
    """
    __tablename__ = "embeddings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 소스 정보
    source_type = Column(String(20), nullable=False, comment="소스 유형: text_chunk, table, figure")
    source_id = Column(Integer, nullable=False, comment="소스 테이블의 ID")
    
    # 임베딩 데이터
    embedding_model = Column(String(100), comment="사용된 임베딩 모델명")
    embedding_vector = Column(LargeBinary, comment="임베딩 벡터 (직렬화)")
    embedding_dim = Column(Integer, comment="임베딩 차원")
    
    # 메타데이터
    content_preview = Column(String(500), comment="원본 내용 미리보기")
    
    # 타임스탬프
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Indexes
    __table_args__ = (
        Index("idx_source", "source_type", "source_id"),
    )

    def __repr__(self):
        return f"<Embedding(id={self.id}, source={self.source_type}:{self.source_id})>"
