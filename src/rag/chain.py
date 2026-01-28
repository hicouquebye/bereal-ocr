"""
RAG Chain Module for ESG Chatbot
질문과 컨텍스트를 결합하여 답변 생성
"""

import os
from typing import List, Dict, Any, Optional
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv

from .retriever import ESGRetriever

load_dotenv()

class ESGChain:
    """ESG 특화 RAG 체인"""
    
    def __init__(self, model_name: str = "gpt-4-turbo-preview"):
        self.llm = ChatOpenAI(
            model=model_name,
            temperature=0,
            openai_api_key=os.getenv("OPENAI_API_KEY")
        )
        self.retriever_engine = ESGRetriever()
        
        # 프롬프트 템플릿 설정
        self.template = """
당신은 ESG(환경, 사회, 지배구조) 보고서 분석 전문가입니다. 
제공된 컨텍스트를 바탕으로 사용자의 질문에 정확하고 전문적으로 답변해 주세요.

지침:
1. 반드시 제공된 컨텍스트에 기반하여 답변하세요. 
2. 컨텍스트에서 정보를 찾을 수 없는 경우, 임의로 지어내지 말고 "제공된 문서에서 관련 정보를 찾을 수 없습니다"라고 답변하세요.
3. 답변 시 관련 섹션이나 페이지 번호를 언급할 수 있다면 언급해 주세요 (메타데이터 활용).
4. 표 데이터가 포함된 경우 분석하여 답변에 포함하세요.

컨텍스트:
{context}

사용자 질문:
{question}

답변:
"""
        self.prompt = ChatPromptTemplate.from_template(self.template)

    def _format_docs(self, docs):
        """검색된 문서들을 하나의 텍스트로 결합"""
        formatted = []
        for d in docs:
            source_info = f"[출처: {d['metadata'].get('company')} {d['metadata'].get('year')} 보고서 / p.{d['metadata'].get('page')}]"
            formatted.append(f"{source_info}\n{d['content']}")
        return "\n\n---\n\n".join(formatted)

    def ask(self, question: str, company: Optional[str] = None):
        """질문에 대한 답변 생성"""
        # 필터링 (특정 회사만 검색하고 싶은 경우)
        filter_dict = {"company": company} if company else None
        
        # 1. 관련 컨텍스트 검색
        docs = self.retriever_engine.search(question, k=5, filter_dict=filter_dict)
        context = self._format_docs(docs)
        
        # 2. LLM 호출 루틴 (간단한 구현)
        chain = (
            {"context": lambda x: context, "question": RunnablePassthrough()}
            | self.prompt
            | self.llm
            | StrOutputParser()
        )
        
        response = chain.invoke(question)
        
        return {
            "answer": response,
            "sources": docs
        }
