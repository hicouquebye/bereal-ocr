#!/usr/bin/env python3
"""
Database Initialization Script
MySQL 데이터베이스 및 테이블 초기화
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from dotenv import load_dotenv

from src.database.models import Base
from src.database.connection import get_database_url, get_engine, init_db


def create_database_if_not_exists():
    """
    데이터베이스가 없으면 생성
    """
    load_dotenv()
    
    host = os.getenv("MYSQL_HOST", "localhost")
    port = os.getenv("MYSQL_PORT", "3306")
    user = os.getenv("MYSQL_USER", "root")
    password = os.getenv("MYSQL_PASSWORD", "")
    database = os.getenv("MYSQL_DATABASE", "esg_rag_db")
    
    # 데이터베이스 없이 서버에 연결
    server_url = f"mysql+pymysql://{user}:{password}@{host}:{port}/?charset=utf8mb4"
    
    try:
        engine = create_engine(server_url)
        with engine.connect() as conn:
            # 데이터베이스 존재 확인
            result = conn.execute(text(f"SHOW DATABASES LIKE '{database}'"))
            exists = result.fetchone() is not None
            
            if not exists:
                print(f"📦 Creating database '{database}'...")
                conn.execute(text(f"CREATE DATABASE `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
                conn.commit()
                print(f"✅ Database '{database}' created successfully!")
            else:
                print(f"ℹ️  Database '{database}' already exists.")
                
        return True
        
    except OperationalError as e:
        print(f"❌ Failed to connect to MySQL server: {e}")
        print("\n🔧 Please check:")
        print("   1. MySQL server is running")
        print("   2. .env file has correct MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD")
        return False


def initialize_tables(drop_existing: bool = False):
    """
    테이블 초기화
    """
    try:
        engine = get_engine(echo=True)
        
        if drop_existing:
            print("\n⚠️  WARNING: Dropping all existing tables...")
            confirm = input("Are you sure? (yes/no): ")
            if confirm.lower() != "yes":
                print("Cancelled.")
                return False
            Base.metadata.drop_all(bind=engine)
            print("🗑️  Tables dropped.")
        
        print("\n📦 Creating tables...")
        Base.metadata.create_all(bind=engine)
        
        # 테이블 목록 출력
        print("\n✅ Tables created successfully!")
        print("\n📋 Created tables:")
        for table_name in Base.metadata.tables.keys():
            print(f"   - {table_name}")
            
        return True
        
    except Exception as e:
        print(f"❌ Failed to create tables: {e}")
        return False


def main():
    """
    메인 실행 함수
    """
    import argparse
    
    parser = argparse.ArgumentParser(description="Initialize ESG RAG Database")
    parser.add_argument("--drop", action="store_true", help="Drop existing tables before creating")
    parser.add_argument("--skip-db-create", action="store_true", help="Skip database creation")
    args = parser.parse_args()
    
    print("=" * 50)
    print("🚀 ESG RAG Database Initialization")
    print("=" * 50)
    
    # Step 1: Create database
    if not args.skip_db_create:
        if not create_database_if_not_exists():
            sys.exit(1)
    
    # Step 2: Create tables
    if not initialize_tables(drop_existing=args.drop):
        sys.exit(1)
    
    print("\n" + "=" * 50)
    print("🎉 Database initialization completed!")
    print("=" * 50)


if __name__ == "__main__":
    main()
