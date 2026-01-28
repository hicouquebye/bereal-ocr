"""
FastAPI Server for ESG RAG Chatbot
API 엔드포인트 정의
"""

import os
import sys
from pathlib import Path

# 프로젝트 루트를 Python 경로에 추가
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from typing import List, Dict, Any, Optional
from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.database.connection import get_session
from src.database import crud
from src.rag.chain import ESGChain
from src.extraction.pdf_parser import PDFParser
from config.settings import settings

app = FastAPI(title="ESG RAG Chatbot API", version="1.0.0")

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# RAG 엔진 초기화
rag_engine = ESGChain()

# Pydantic 모델
class ChatRequest(BaseModel):
    message: str
    company: Optional[str] = None

class ChatResponse(BaseModel):
    answer: str
    sources: List[Dict[str, Any]]

@app.get("/")
def read_root():
    return {"message": "ESG RAG Chatbot API is running"}

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """RAG 기반 질의응답"""
    try:
        result = rag_engine.ask(request.message, company=request.company)
        return ChatResponse(
            answer=result["answer"],
            sources=result["sources"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/documents")
def list_documents(db: Session = Depends(get_session)):
    """저장된 문서 목록 조회"""
    docs = crud.DocumentCRUD.get_all(db)
    return docs

@app.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    company: str = Form(...),
    year: int = Form(...),
    db: Session = Depends(get_session)
):
    """새 PDF 업로드 및 파이프라인 실행 (간단화된 버전)"""
    # 1. 파일 저장
    file_path = os.path.join(settings.raw_data_dir, file.filename)
    with open(file_path, "wb") as f:
        f.write(await file.read())
    
    return {"message": f"File {file.filename} uploaded. Processing started in background.", "path": file_path}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
