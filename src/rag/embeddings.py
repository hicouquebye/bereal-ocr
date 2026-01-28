"""
Embedding Module for ESG RAG
텍스트 및 데이터 임베딩 생성 및 관리
"""

import os
from typing import List, Union, Optional
import numpy as np
from sqlalchemy.orm import Session
from langchain_openai import OpenAIEmbeddings
from dotenv import load_dotenv

from src.database.models import Embedding as EmbeddingModel
from config.settings import settings

load_dotenv()

class EmbeddingEngine:
    """임베딩 생성 및 데이터베이스 저장 엔진"""
    
    def __init__(self, model_name: str = "text-embedding-3-small"):
        self.api_key = os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables")
        
        self.embeddings = OpenAIEmbeddings(
            model=model_name,
            openai_api_key=self.api_key
        )
        self.model_name = model_name

    def embed_text(self, text: str) -> List[float]:
        """단일 텍스트 임베딩 생성"""
        return self.embeddings.embed_query(text)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """복수 텍스트 임베딩 생성 (벌크 처리)"""
        return self.embeddings.embed_documents(texts)

    def save_to_db(
        self, 
        session: Session, 
        source_type: str, 
        source_id: int, 
        text_content: str
    ) -> EmbeddingModel:
        """임베딩 생성 후 MySQL에 저장"""
        vector = self.embed_text(text_content)
        
        # 벡터를 바이너리로 직렬화 (간단한 방식)
        vector_np = np.array(vector, dtype=np.float32)
        vector_blob = vector_np.tobytes()
        
        db_embedding = EmbeddingModel(
            source_type=source_type,
            source_id=source_id,
            embedding_model=self.model_name,
            embedding_vector=vector_blob,
            embedding_dim=len(vector),
            content_preview=text_content[:500] # 미리보기 저장
        )
        
        session.add(db_embedding)
        session.commit()
        session.refresh(db_embedding)
        return db_embedding

    @staticmethod
    def deserialize_vector(vector_blob: bytes) -> np.ndarray:
        """바이너리 데이터를 numpy 배열로 복원"""
        return np.frombuffer(vector_blob, dtype=np.float32)
