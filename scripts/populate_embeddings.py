#!/usr/bin/env python3
"""
Populate Vector Store Script
MySQL 데이터를 ChromaDB 벡터 저장소로 주입
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.database.connection import get_session_context
from src.database.models import Document, TextChunk, Table
from src.rag.retriever import ESGRetriever
from tqdm import tqdm

def populate():
    print("🚀 Populating Vector Store from MySQL...")
    retriever = ESGRetriever()
    
    with get_session_context() as session:
        # 모든 문서 조회
        documents = session.query(Document).all()
        
        for doc in tqdm(documents, desc="Processing Documents"):
            print(f"\n📄 Processing: {doc.company_name} ({doc.report_year})")
            
            # 1. 텍스트 청크 주입
            chunks = session.query(TextChunk).filter(TextChunk.document_id == doc.id).all()
            if chunks:
                print(f"   📝 Adding {len(chunks)} text chunks...")
                retriever.add_text_chunks(chunks, doc.company_name, doc.report_year)
            
            # 2. 표 데이터 주입
            tables = session.query(Table).filter(Table.document_id == doc.id).all()
            if tables:
                print(f"   📊 Adding {len(tables)} tables...")
                retriever.add_tables(tables, doc.company_name, doc.report_year)
                
    print("\n✅ Vector store population completed!")

if __name__ == "__main__":
    populate()
