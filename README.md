# ESG RAG Chatbot - ESG 보고서 RAG 챗봇 및 데이터 파이프라인

## 📋 프로젝트 개요

ESG 보고서를 PDF에서 추출하여 MySQL에 저장하고, RAG(Retrieval-Augmented Generation) 기반 챗봇으로 질의응답이 가능한 시스템입니다.

### 주요 기능
- 📄 PDF 문서 파싱 및 텍스트 추출 (Docling 기반)
- 📊 표(Table) 및 그림(Figure) 추출
- 🗄️ MySQL 데이터베이스 저장
- 🔍 벡터 검색 기반 RAG
- 💬 ESG 관련 질의응답 챗봇

## 📁 프로젝트 구조

```
/home/dmin/bereal-ocr/
├── data/
│   ├── raw/              # 원본 PDF 파일
│   ├── processed/        # 처리된 데이터
│   └── embeddings/       # 벡터 임베딩
├── src/
│   ├── database/         # 데이터베이스 모듈
│   ├── extraction/       # PDF 추출 모듈
│   ├── rag/              # RAG 엔진
│   ├── api/              # FastAPI 백엔드
│   └── utils/            # 유틸리티
├── scripts/              # 실행 스크립트
├── config/               # 설정 파일
├── tests/                # 테스트
├── .env                  # 환경변수
├── requirements.txt      # 의존성
└── README.md
```

## 🚀 시작하기

### 1. 가상환경 설정

```bash
# 가상환경 생성
python -m venv venv

# 활성화 (Linux/Mac)
source venv/bin/activate

# 의존성 설치
pip install -r requirements.txt
```

### 2. 환경변수 설정

`.env` 파일을 수정하여 MySQL 및 OpenAI API 키를 설정합니다:

```env
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=esg_rag_db

OPENAI_API_KEY=your_openai_key
```

### 3. 데이터베이스 초기화

```bash
# MySQL 서버가 실행 중인지 확인 후
python scripts/init_db.py
```

### 4. PDF 처리

```bash
python scripts/process_pdf.py
```

## 🗄️ 데이터베이스 스키마

| 테이블 | 설명 |
|--------|------|
| `documents` | 원본 PDF 문서 메타데이터 |
| `text_chunks` | 추출된 텍스트 청크 |
| `tables` | 추출된 표 데이터 |
| `figures` | 그림/도표 메타데이터 |
| `embeddings` | 벡터 임베딩 (선택) |

## 📚 참고 문서

- [Notion 설계서](https://www.notion.so/ESG-RAG-2f2c3ef5a76480c7b708eebcb20ff842)
- [Docling Documentation](https://ds4sd.github.io/docling/)
- [LangChain Documentation](https://python.langchain.com/)

## 📝 라이선스

MIT License
