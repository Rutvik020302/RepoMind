from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from .database import Base

class Repository(Base):
    __tablename__ = "repositories"
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    total_files = Column(Integer, default=0)
    analyzed_files = Column(Integer, default=0)
    files = relationship("SourceFile", back_populates="repository", cascade="all, delete-orphan")

class SourceFile(Base):
    __tablename__ = "source_files"
    id = Column(Integer, primary_key=True, autoincrement=True)
    repository_id = Column(String, ForeignKey("repositories.id"), index=True)
    path = Column(String, nullable=False)
    language = Column(String, nullable=False)
    loc = Column(Integer, default=0)
    function_count = Column(Integer, default=0)
    class_count = Column(Integer, default=0)
    complexity = Column(Float, default=0)
    dependency_count = Column(Integer, default=0)
    risk_score = Column(Float, default=0)
    risk_level = Column(String, default="Low")
    findings_json = Column(Text, default="[]")
    repository = relationship("Repository", back_populates="files")
