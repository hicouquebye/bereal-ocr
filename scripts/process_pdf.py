#!/usr/bin/env python3
"""
PDF Processing Pipeline Script
PDF 파일 처리 및 DB 저장 파이프라인
"""

import sys
import os
import argparse
from pathlib import Path
from datetime import datetime
from typing import Optional

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()

from src.extraction.pdf_parser import PDFParser
from src.database.connection import get_session_context, check_connection
from src.database.crud import DocumentCRUD, TextChunkCRUD, TableCRUD, FigureCRUD


def process_pdf(
    pdf_path: str,
    company_name: str,
    report_year: int,
    output_base_dir: Optional[str] = None,
    use_ocr: bool = False,
    skip_existing: bool = True,
    force_parser: Optional[str] = None,
) -> dict:
    """
    PDF 파일 처리 및 DB 저장
    
    Args:
        pdf_path: PDF 파일 경로
        company_name: 회사명
        report_year: 보고서 연도
        output_base_dir: 출력 기본 디렉토리
        use_ocr: OCR 사용 여부
        skip_existing: 이미 처리된 파일 건너뛰기
        force_parser: 사용할 파서 강제 지정
        
    Returns:
        처리 결과 딕셔너리
    """
    pdf_path = Path(pdf_path)
    
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")
    
    print("\n" + "=" * 60)
    print(f"📄 Processing: {pdf_path.name}")
    print(f"   Company: {company_name}")
    print(f"   Year: {report_year}")
    print(f"   Parser: {force_parser or 'auto'}")
    print("=" * 60)
    
    # 출력 디렉토리 설정
    if output_base_dir is None:
        output_base_dir = project_root / "data" / "processed"
    else:
        output_base_dir = Path(output_base_dir)
    
    output_dir = output_base_dir / f"{company_name}_{report_year}"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. 파일 해시 계산 및 중복 체크
    file_hash = PDFParser.calculate_file_hash(str(pdf_path))
    
    with get_session_context() as session:
        existing_doc = DocumentCRUD.get_by_hash(session, file_hash)
        if existing_doc and skip_existing:
            print(f"⏭️  File already processed (ID: {existing_doc.id}). Skipping...")
            return {
                "status": "skipped",
                "document_id": existing_doc.id,
                "message": "File already exists in database",
            }
    
    # 2. PDF 파싱
    print("\n📖 Step 1: Parsing PDF...")
    parser = PDFParser(
        output_dir=output_dir,
        use_ocr=use_ocr,
        extract_tables=True,
        extract_figures=True,
    )
    
    try:
        parsed_data = parser.parse(str(pdf_path), force_parser=force_parser)
    except Exception as e:
        print(f"❌ Parsing failed: {e}")
        return {
            "status": "failed",
            "error": str(e),
        }
    
    file_info = parsed_data["file_info"]
    text_chunks = parsed_data.get("text_chunks", [])
    tables = parsed_data.get("tables", [])
    figures = parsed_data.get("figures", [])
    
    print(f"   ✅ Text chunks: {len(text_chunks)}")
    print(f"   ✅ Tables: {len(tables)}")
    print(f"   ✅ Figures: {len(figures)}")
    
    # 3. DB 저장
    print("\n💾 Step 2: Saving to database...")
    
    with get_session_context() as session:
        # Document 생성
        document = DocumentCRUD.create(
            session=session,
            file_name=file_info["file_name"],
            file_path=file_info["file_path"],
            file_size=file_info["file_size"],
            file_hash=file_info["file_hash"],
            company_name=company_name,
            report_year=report_year,
            total_pages=parsed_data.get("total_pages"),
            report_type="ESG",
            language="ko",
        )
        doc_id = document.id
        print(f"   📄 Document created (ID: {doc_id})")
        
        # Text chunks 저장
        if text_chunks:
            print(f"   📝 Saving {len(text_chunks)} text chunks...")
            for chunk in tqdm(text_chunks, desc="   Text chunks", leave=False):
                TextChunkCRUD.create(
                    session=session,
                    document_id=doc_id,
                    chunk_index=chunk["chunk_index"],
                    content=chunk["content"],
                    content_type=chunk.get("content_type", "paragraph"),
                    page_number=chunk.get("page_number"),
                    section_title=chunk.get("section_title"),
                )
        
        # Tables 저장
        if tables:
            print(f"   📊 Saving {len(tables)} tables...")
            for table in tqdm(tables, desc="   Tables", leave=False):
                TableCRUD.create(
                    session=session,
                    document_id=doc_id,
                    table_index=table["table_index"],
                    title=table.get("title"),
                    raw_content=table.get("raw_content"),
                    structured_data=table.get("structured_data"),
                    markdown_content=table.get("markdown_content"),
                    image_path=table.get("image_path"),
                    page_number=table.get("page_number"),
                    bbox=table.get("bbox"),
                    row_count=table.get("row_count"),
                    col_count=table.get("col_count"),
                )
        
        # Figures 저장
        if figures:
            print(f"   🖼️  Saving {len(figures)} figures...")
            for figure in tqdm(figures, desc="   Figures", leave=False):
                if figure.get("image_path"):  # 이미지 경로가 있는 경우만
                    FigureCRUD.create(
                        session=session,
                        document_id=doc_id,
                        figure_index=figure["figure_index"],
                        image_path=figure["image_path"],
                        title=figure.get("title"),
                        figure_type=figure.get("figure_type"),
                        image_format=figure.get("image_format"),
                        page_number=figure.get("page_number"),
                        bbox=figure.get("bbox"),
                    )
        
        # 상태 업데이트
        DocumentCRUD.update_status(session, doc_id, "completed")
    
    print("\n" + "=" * 60)
    print("🎉 Processing completed successfully!")
    print(f"   Document ID: {doc_id}")
    print(f"   Output directory: {output_dir}")
    print("=" * 60)
    
    return {
        "status": "completed",
        "document_id": doc_id,
        "text_chunks_count": len(text_chunks),
        "tables_count": len(tables),
        "figures_count": len(figures),
        "output_dir": str(output_dir),
    }


def main():
    parser = argparse.ArgumentParser(description="Process ESG PDF files")
    parser.add_argument("--pdf", type=str, help="Path to PDF file")
    parser.add_argument("--company", type=str, help="Company name")
    parser.add_argument("--year", type=int, help="Report year")
    parser.add_argument("--ocr", action="store_true", help="Enable OCR")
    parser.add_argument("--force", action="store_true", help="Force reprocess existing files")
    parser.add_argument("--all", action="store_true", help="Process all PDFs in data/raw")
    parser.add_argument("--parser", type=str, choices=["docling", "pymupdf"], help="Force specific parser")
    
    args = parser.parse_args()
    
    # DB 연결 확인
    print("🔌 Checking database connection...")
    if not check_connection():
        print("❌ Database connection failed. Please check your settings.")
        sys.exit(1)
    
    if args.all:
        # data/raw 디렉토리의 모든 PDF 처리
        raw_dir = project_root / "data" / "raw"
        pdf_files = list(raw_dir.glob("*.pdf"))
        
        if not pdf_files:
            print(f"No PDF files found in {raw_dir}")
            sys.exit(0)
        
        print(f"\n📁 Found {len(pdf_files)} PDF files in {raw_dir}")
        
        for pdf_path in pdf_files:
            # 파일명에서 회사명과 연도 추출 시도
            filename = pdf_path.stem
            parts = filename.split("_")
            
            if len(parts) >= 2:
                try:
                    year = int(parts[0])
                    company = "_".join(parts[1:])
                except ValueError:
                    company = parts[0]
                    year = 2024
            else:
                company = filename
                year = 2024
            
            try:
                result = process_pdf(
                    pdf_path=str(pdf_path),
                    company_name=company,
                    report_year=year,
                    use_ocr=args.ocr,
                    skip_existing=not args.force,
                    force_parser=args.parser,
                )
                print(f"Result: {result}")
            except Exception as e:
                print(f"❌ Error processing {pdf_path}: {e}")
                continue
    
    elif args.pdf:
        # 단일 PDF 처리
        if not args.company:
            print("❌ --company is required when processing a single PDF")
            sys.exit(1)
        
        result = process_pdf(
            pdf_path=args.pdf,
            company_name=args.company,
            report_year=args.year or 2024,
            use_ocr=args.ocr,
            skip_existing=not args.force,
            force_parser=args.parser,
        )
        print(f"\nResult: {result}")
    
    else:
        # 기본: data/raw의 첫 번째 PDF 처리
        raw_dir = project_root / "data" / "raw"
        pdf_files = list(raw_dir.glob("*.pdf"))
        
        if pdf_files:
            pdf_path = pdf_files[0]
            filename = pdf_path.stem
            parts = filename.split("_")
            
            if len(parts) >= 2:
                try:
                    year = int(parts[0])
                    company = "_".join(parts[1:])
                except ValueError:
                    company = parts[0]
                    year = 2024
            else:
                company = filename
                year = 2024
            
            print(f"\n🎯 Processing default PDF: {pdf_path.name}")
            print(f"   Detected: Company={company}, Year={year}")
            
            result = process_pdf(
                pdf_path=str(pdf_path),
                company_name=company,
                report_year=year,
                use_ocr=args.ocr,
                skip_existing=not args.force,
                force_parser=args.parser,
            )
            print(f"\nResult: {result}")
        else:
            print(f"No PDF files found in {raw_dir}")
            print("Usage: python process_pdf.py --pdf <path> --company <name> --year <year>")
            print("   or: python process_pdf.py --all")


if __name__ == "__main__":
    main()
