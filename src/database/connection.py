"""
Database Connection Module
MySQL 데이터베이스 연결 및 세션 관리
"""

import os
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from dotenv import load_dotenv

from .models import Base

# Load environment variables
load_dotenv()


def get_database_url() -> str:
    """
    환경변수에서 데이터베이스 URL 생성
    """
    host = os.getenv("MYSQL_HOST", "localhost")
    port = os.getenv("MYSQL_PORT", "3306")
    user = os.getenv("MYSQL_USER", "root")
    password = os.getenv("MYSQL_PASSWORD", "")
    database = os.getenv("MYSQL_DATABASE", "esg_rag_db")
    
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"


def get_engine(echo: bool = False):
    """
    SQLAlchemy 엔진 생성
    
    Args:
        echo: SQL 쿼리 로깅 여부
        
    Returns:
        SQLAlchemy Engine
    """
    database_url = get_database_url()
    
    engine = create_engine(
        database_url,
        echo=echo,
        poolclass=QueuePool,
        pool_size=5,
        max_overflow=10,
        pool_pre_ping=True,  # 연결 상태 확인
        pool_recycle=3600,   # 1시간마다 연결 재생성
    )
    
    return engine


def get_session_factory(engine=None):
    """
    세션 팩토리 생성
    """
    if engine is None:
        engine = get_engine()
    
    return sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_session() -> Generator[Session, None, None]:
    """
    데이터베이스 세션 제너레이터 (FastAPI 의존성 주입용)
    
    Yields:
        SQLAlchemy Session
    """
    SessionLocal = get_session_factory()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@contextmanager
def get_session_context() -> Generator[Session, None, None]:
    """
    컨텍스트 매니저를 사용한 세션 관리
    
    Usage:
        with get_session_context() as session:
            session.query(Document).all()
    """
    SessionLocal = get_session_factory()
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def init_db(engine=None, drop_existing: bool = False) -> None:
    """
    데이터베이스 초기화 - 테이블 생성
    
    Args:
        engine: SQLAlchemy 엔진 (None이면 새로 생성)
        drop_existing: 기존 테이블 삭제 후 재생성 여부
    """
    if engine is None:
        engine = get_engine(echo=True)
    
    if drop_existing:
        print("⚠️  Dropping existing tables...")
        Base.metadata.drop_all(bind=engine)
    
    print("📦 Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("✅ Database initialized successfully!")


def check_connection() -> bool:
    """
    데이터베이스 연결 테스트
    
    Returns:
        연결 성공 여부
    """
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("✅ Database connection successful!")
        return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False


if __name__ == "__main__":
    # 연결 테스트
    check_connection()
