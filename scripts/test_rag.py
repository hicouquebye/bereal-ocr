#!/usr/bin/env python3
"""
Test RAG Chatbot Script
구축된 RAG 엔진 테스트
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.rag.chain import ESGChain
from dotenv import load_dotenv

load_dotenv()

def main():
    print("🤖 ESG RAG Chatbot Test")
    print("-" * 50)
    
    chain = ESGChain()
    
    # 테스트 질문 목록
    questions = [
        "현대건설의 ESG 비전은 무엇인가요?",
        "현대건설의 온실가스 배출량 감축 목표가 어떻게 되나요?",
        "안전관리와 관련된 핵심 성과 지표(KPI)는 무엇이 있나요?"
    ]
    
    for q in questions:
        print(f"\n🙋 질문: {q}")
        print("⏳ 분석 중...")
        
        result = chain.ask(q, company="현대건설")
        
        print(f"🤖 답변: {result['answer']}")
        print("\n📚 참고 출처:")
        for idx, src in enumerate(result['sources']):
            page = src['metadata'].get('page')
            type_ = src['metadata'].get('type')
            preview = src['content'][:100].replace('\n', ' ')
            print(f"   [{idx+1}] {type_} (Page {page}) - {preview}...")
        print("-" * 50)

if __name__ == "__main__":
    main()
