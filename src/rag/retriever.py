"""
Retriever Module for ESG RAG
사용자 질문에 관련된 컨텍스트 검색
"""

import os
from typing import List, Dict, Any, Optional
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings
from sqlalchemy.orm import Session
from dotenv import load_dotenv

from src.database.models import TextChunk, Table, Document
from config.settings import settings

load_dotenv()

class ESGRetriever:
    """ESG 문서 및 테이블 검색기"""
    
    def __init__(self, persist_directory: str = "data/embeddings/chroma"):
        self.persist_directory = persist_directory
        self.embeddings = OpenAIEmbeddings(
            model="text-embedding-3-small",
            openai_api_key=os.getenv("OPENAI_API_KEY")
        )
        
        # 벡터 저장소 초기화 (없으면 새로 생성됨)
        self.vector_store = Chroma(
            persist_directory=self.persist_directory,
            embedding_function=self.embeddings,
            collection_name="esg_chunks"
        )

    def add_text_chunks(self, chunks: List[TextChunk], company_name: str, year: int):
        """텍스트 청크를 벡터 저장소에 추가"""
        texts = [c.content for c in chunks]
        metadatas = [
            {
                "id": c.id, 
                "doc_id": c.document_id, 
                "page": c.page_number, 
                "company": company_name, 
                "year": year,
                "type": "text"
            } 
            for c in chunks
        ]
        ids = [f"text_{c.id}" for c in chunks]
        
        self.vector_store.add_texts(texts=texts, metadatas=metadatas, ids=ids)

    def add_tables(self, tables: List[Table], company_name: str, year: int):
        """표 데이터를 벡터 저장소에 추가 (Markdown 활용)"""
        # 표는 마크다운 형식이나 요약(GPT summary가 있다면)으로 검색 효율을 높임
        texts = [t.markdown_content if t.markdown_content else t.raw_content for t in tables]
        metadatas = [
            {
                "id": t.id, 
                "doc_id": t.document_id, 
                "page": t.page_number, 
                "company": company_name, 
                "year": year,
                "type": "table"
            } 
            for t in tables
        ]
        ids = [f"table_{t.id}" for t in tables]
        
        self.vector_store.add_texts(texts=texts, metadatas=metadatas, ids=ids)

    def search(self, query: str, k: int = 5, filter_dict: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """유사도 검색"""
        results = self.vector_store.similarity_search_with_relevance_scores(
            query, k=k, filter=filter_dict
        )
        
        formatted_results = []
        for doc, score in results:
            formatted_results.append({
                "content": doc.page_content,
                "metadata": doc.metadata,
                "score": score
            })
        
        return formatted_results
