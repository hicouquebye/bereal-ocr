"""
PDF Parser Module using Docling
Docling 기반 PDF 파싱 및 추출 모듈
"""

import os
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

from tqdm import tqdm
from PIL import Image

# Docling imports
try:
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        PdfPipelineOptions,
        TableFormerMode,
        EasyOcrOptions,
    )
    from docling_core.types.doc import DoclingDocument, TableItem, PictureItem
    DOCLING_AVAILABLE = True
except ImportError:
    DOCLING_AVAILABLE = False
    print("Warning: Docling not available, using fallback PyMuPDF")

# Fallback to PyMuPDF
try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False


class PDFParser:
    """
    PDF 문서 파싱 클래스
    Docling을 기본으로 사용하고, 실패시 PyMuPDF로 폴백
    """
    
    def __init__(
        self,
        output_dir: Optional[Path] = None,
        use_ocr: bool = True,
        extract_tables: bool = True,
        extract_figures: bool = True,
    ):
        """
        Args:
            output_dir: 추출 결과 저장 디렉토리
            use_ocr: OCR 사용 여부
            extract_tables: 표 추출 여부
            extract_figures: 그림 추출 여부
        """
        self.output_dir = output_dir
        self.use_ocr = use_ocr
        self.extract_tables = extract_tables
        self.extract_figures = extract_figures
        
        self._converter = None
        
    def _init_docling_converter(self):
        """Docling DocumentConverter 초기화"""
        if not DOCLING_AVAILABLE:
            return None
            
        pipeline_options = PdfPipelineOptions()
        pipeline_options.do_ocr = self.use_ocr
        pipeline_options.do_table_structure = self.extract_tables
        pipeline_options.table_structure_options.mode = TableFormerMode.ACCURATE
        
        if self.use_ocr:
            pipeline_options.ocr_options = EasyOcrOptions(
                lang=["ko", "en"],
                force_full_page_ocr=False,
            )
        
        converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
            }
        )
        
        return converter
    
    @staticmethod
    def calculate_file_hash(file_path: str) -> str:
        """파일 SHA256 해시 계산"""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    
    @staticmethod
    def get_file_info(file_path: str) -> Dict[str, Any]:
        """파일 기본 정보 추출"""
        path = Path(file_path)
        stat = path.stat()
        
        return {
            "file_name": path.name,
            "file_path": str(path.absolute()),
            "file_size": stat.st_size,
            "file_hash": PDFParser.calculate_file_hash(file_path),
        }
    
    def parse_with_docling(self, pdf_path: str) -> Optional[Dict[str, Any]]:
        """Docling을 사용한 PDF 파싱"""
        if not DOCLING_AVAILABLE:
            return None
            
        try:
            if self._converter is None:
                print("🔧 Initializing Docling converter...")
                self._converter = self._init_docling_converter()
            
            print(f"📄 Parsing PDF with Docling: {pdf_path}")
            result = self._converter.convert(pdf_path)
            
            doc: DoclingDocument = result.document
            
            # 텍스트 청크 추출
            text_chunks = self._extract_text_chunks_docling(doc)
            
            # 표 추출
            tables = self._extract_tables_docling(doc, pdf_path) if self.extract_tables else []
            
            # 그림 추출
            figures = self._extract_figures_docling(doc, pdf_path) if self.extract_figures else []
            
            # 총 페이지 수 계산
            total_pages = None
            if hasattr(doc, 'num_pages'):
                np = doc.num_pages
                total_pages = np() if callable(np) else np
            elif hasattr(doc, 'pages') and doc.pages:
                total_pages = len(doc.pages)
            
            return {
                "text_chunks": text_chunks,
                "tables": tables,
                "figures": figures,
                "total_pages": total_pages,
                "metadata": {
                    "parser": "docling",
                    "parsed_at": datetime.utcnow().isoformat(),
                }
            }
            
        except Exception as e:
            print(f"❌ Docling parsing failed: {e}")
            return None
    
    def _extract_text_chunks_docling(self, doc: 'DoclingDocument') -> List[Dict[str, Any]]:
        """Docling 문서에서 텍스트 청크 추출"""
        chunks = []
        chunk_index = 0
        
        # 마크다운으로 변환하여 텍스트 추출
        try:
            markdown_text = doc.export_to_markdown()
            
            # 섹션별로 분리
            current_section = ""
            current_content = []
            
            for line in markdown_text.split('\n'):
                if line.startswith('#'):
                    # 이전 섹션 저장
                    if current_content:
                        content = '\n'.join(current_content).strip()
                        if content:
                            chunks.append({
                                "chunk_index": chunk_index,
                                "content": content,
                                "content_type": "paragraph",
                                "section_title": current_section,
                                "page_number": None,  # Docling에서 페이지 매핑 필요
                            })
                            chunk_index += 1
                    
                    current_section = line.lstrip('#').strip()
                    current_content = []
                else:
                    current_content.append(line)
            
            # 마지막 섹션 저장
            if current_content:
                content = '\n'.join(current_content).strip()
                if content:
                    chunks.append({
                        "chunk_index": chunk_index,
                        "content": content,
                        "content_type": "paragraph",
                        "section_title": current_section,
                        "page_number": None,
                    })
                    
        except Exception as e:
            print(f"Warning: Text extraction error: {e}")
        
        return chunks
    
    def _extract_tables_docling(self, doc: 'DoclingDocument', pdf_path: str) -> List[Dict[str, Any]]:
        """Docling 문서에서 표 추출"""
        tables = []
        
        try:
            if hasattr(doc, 'tables'):
                for idx, table in enumerate(doc.tables):
                    table_data = {
                        "table_index": idx,
                        "title": getattr(table, 'caption', None),
                        "raw_content": str(table) if table else None,
                        "structured_data": None,
                        "markdown_content": None,
                        "page_number": getattr(table, 'page_no', None),
                        "bbox": None,
                        "row_count": None,
                        "col_count": None,
                    }
                    
                    # 마크다운 형식으로 변환 시도
                    if hasattr(table, 'export_to_markdown'):
                        table_data["markdown_content"] = table.export_to_markdown()
                    
                    # 구조화된 데이터 추출 시도
                    if hasattr(table, 'data') and table.data:
                        table_data["structured_data"] = table.data
                        if isinstance(table.data, list):
                            table_data["row_count"] = len(table.data)
                            if table.data and isinstance(table.data[0], list):
                                table_data["col_count"] = len(table.data[0])
                    
                    tables.append(table_data)
                    
        except Exception as e:
            print(f"Warning: Table extraction error: {e}")
        
        return tables
    
    def _extract_figures_docling(self, doc: 'DoclingDocument', pdf_path: str) -> List[Dict[str, Any]]:
        """Docling 문서에서 그림 추출"""
        figures = []
        
        try:
            if hasattr(doc, 'pictures'):
                for idx, picture in enumerate(doc.pictures):
                    figure_data = {
                        "figure_index": idx,
                        "title": getattr(picture, 'caption', None),
                        "figure_type": "image",
                        "page_number": getattr(picture, 'page_no', None),
                        "bbox": None,
                        "image_path": None,
                    }
                    
                    # 이미지 저장
                    if self.output_dir and hasattr(picture, 'image'):
                        figures_dir = self.output_dir / "figures"
                        figures_dir.mkdir(parents=True, exist_ok=True)
                        
                        image_filename = f"figure_{idx:03d}.png"
                        image_path = figures_dir / image_filename
                        
                        try:
                            picture.image.save(str(image_path))
                            figure_data["image_path"] = str(image_path)
                            figure_data["image_format"] = "png"
                        except Exception as img_err:
                            print(f"Warning: Failed to save figure {idx}: {img_err}")
                    
                    figures.append(figure_data)
                    
        except Exception as e:
            print(f"Warning: Figure extraction error: {e}")
        
        return figures
    
    def parse_with_pymupdf(self, pdf_path: str) -> Optional[Dict[str, Any]]:
        """PyMuPDF를 사용한 PDF 파싱 (폴백)"""
        if not PYMUPDF_AVAILABLE:
            print("❌ PyMuPDF not available")
            return None
            
        try:
            print(f"📄 Parsing PDF with PyMuPDF: {pdf_path}")
            doc = fitz.open(pdf_path)
            
            text_chunks = []
            tables = []
            figures = []
            chunk_index = 0
            table_index = 0
            figure_index = 0
            
            for page_num in tqdm(range(len(doc)), desc="Processing pages"):
                page = doc[page_num]
                
                # 텍스트 추출
                text = page.get_text("text")
                if text.strip():
                    # 단락으로 분리
                    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
                    for para in paragraphs:
                        if len(para) > 20:  # 너무 짧은 텍스트 제외
                            text_chunks.append({
                                "chunk_index": chunk_index,
                                "content": para,
                                "content_type": "paragraph",
                                "page_number": page_num + 1,
                                "section_title": None,
                            })
                            chunk_index += 1
                
                # 표 추출 (PyMuPDF의 표 감지)
                try:
                    page_tables = page.find_tables()
                    for table in page_tables:
                        if table.extract():
                            tables.append({
                                "table_index": table_index,
                                "title": None,
                                "raw_content": str(table.extract()),
                                "structured_data": table.extract(),
                                "markdown_content": self._table_to_markdown(table.extract()),
                                "page_number": page_num + 1,
                                "bbox": list(table.bbox) if hasattr(table, 'bbox') else None,
                                "row_count": len(table.extract()),
                                "col_count": len(table.extract()[0]) if table.extract() else 0,
                            })
                            table_index += 1
                except Exception as table_err:
                    pass  # 표 추출 실패 무시
                
                # 페이지 전체를 이미지로 저장 (New ✨)
                if self.output_dir:
                    pages_dir = self.output_dir / "pages"
                    pages_dir.mkdir(parents=True, exist_ok=True)
                    
                    page_img_path = pages_dir / f"page_{page_num + 1:03d}.png"
                    # 2배율(144 DPI)로 렌더링하여 가독성 확보
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                    pix.save(str(page_img_path))

                # 이미지 추출 (그림/차트)
                if self.extract_figures and self.output_dir:
                    image_list = page.get_images()
                    for img_idx, img in enumerate(image_list):
                        try:
                            xref = img[0]
                            base_image = doc.extract_image(xref)
                            image_bytes = base_image["image"]
                            image_ext = base_image["ext"]
                            
                            figures_dir = self.output_dir / "figures"
                            figures_dir.mkdir(parents=True, exist_ok=True)
                            
                            image_filename = f"page{page_num + 1:03d}_fig{img_idx:02d}.{image_ext}"
                            image_path = figures_dir / image_filename
                            
                            with open(image_path, "wb") as f:
                                f.write(image_bytes)
                            
                            figures.append({
                                "figure_index": figure_index,
                                "title": None,
                                "figure_type": "image",
                                "image_path": str(image_path),
                                "image_format": image_ext,
                                "page_number": page_num + 1,
                                "bbox": None,
                            })
                            figure_index += 1
                            
                        except Exception as img_err:
                            pass  # 이미지 추출 실패 무시
            
            total_pages = len(doc)
            doc.close()
            
            return {
                "text_chunks": text_chunks,
                "tables": tables,
                "figures": figures,
                "total_pages": total_pages,
                "metadata": {
                    "parser": "pymupdf",
                    "parsed_at": datetime.utcnow().isoformat(),
                }
            }
            
        except Exception as e:
            print(f"❌ PyMuPDF parsing failed: {e}")
            return None
    
    @staticmethod
    def _table_to_markdown(table_data: List[List]) -> str:
        """표 데이터를 마크다운으로 변환"""
        if not table_data:
            return ""
        
        markdown_lines = []
        
        # 헤더
        header = table_data[0] if table_data else []
        markdown_lines.append("| " + " | ".join(str(cell) if cell else "" for cell in header) + " |")
        markdown_lines.append("| " + " | ".join(["---"] * len(header)) + " |")
        
        # 데이터 행
        for row in table_data[1:]:
            markdown_lines.append("| " + " | ".join(str(cell) if cell else "" for cell in row) + " |")
        
        return "\n".join(markdown_lines)
    
    def parse(self, pdf_path: str, force_parser: Optional[str] = None) -> Dict[str, Any]:
        """
        PDF 파싱 메인 함수
        
        Args:
            pdf_path: PDF 파일 경로
            force_parser: 강제할 파서 ('docling' 또는 'pymupdf')
        """
        file_info = self.get_file_info(pdf_path)
        
        # 출력 디렉토리 설정
        if self.output_dir:
            self.output_dir = Path(self.output_dir)
            self.output_dir.mkdir(parents=True, exist_ok=True)
        
        result = None
        
        # 1. PyMuPDF 강제 모드
        if force_parser == 'pymupdf':
            result = self.parse_with_pymupdf(pdf_path)
            
        # 2. Docling 강제 모드
        elif force_parser == 'docling':
            result = self.parse_with_docling(pdf_path)
            
        # 3. 기본 모드 (Docling -> PyMuPDF)
        else:
            if DOCLING_AVAILABLE:
                result = self.parse_with_docling(pdf_path)
                # 결과가 너무 부실하면 (예: 텍스트 청크 5개 미만) 폴백 고려
                if result and len(result.get("text_chunks", [])) < 5:
                    print("⚠️ Docling result is too small. Falling back to PyMuPDF...")
                    result = None
            
            if result is None and PYMUPDF_AVAILABLE:
                result = self.parse_with_pymupdf(pdf_path)
        
        if result is None:
            raise RuntimeError("Failed to parse PDF with any available parser")
        
        # 파일 정보 추가
        result["file_info"] = file_info
        
        return result


def parse_pdf(
    pdf_path: str,
    output_dir: Optional[str] = None,
    use_ocr: bool = True,
) -> Dict[str, Any]:
    """
    편의 함수: PDF 파싱
    
    Args:
        pdf_path: PDF 파일 경로
        output_dir: 출력 디렉토리
        use_ocr: OCR 사용 여부
        
    Returns:
        파싱 결과 딕셔너리
    """
    parser = PDFParser(
        output_dir=Path(output_dir) if output_dir else None,
        use_ocr=use_ocr,
    )
    return parser.parse(pdf_path)
