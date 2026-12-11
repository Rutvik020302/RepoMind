import json
import shutil
import uuid
import zipfile
from pathlib import Path, PurePosixPath
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from .config import UPLOAD_DIR, MAX_UPLOAD_MB, MAX_ZIP_ENTRIES, MAX_EXTRACTED_MB
from .database import get_db
from .models import Repository, SourceFile
from .analyzer import analyze_repository

router = APIRouter(prefix="/api/repositories", tags=["Repositories"])

def safe_extract(zip_path: Path, destination: Path):
    total_size = 0
    with zipfile.ZipFile(zip_path) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_ZIP_ENTRIES:
            raise HTTPException(413, f"ZIP has too many entries; limit is {MAX_ZIP_ENTRIES}.")
        for entry in entries:
            name = entry.filename.replace("\\", "/")
            part = PurePosixPath(name)
            if part.is_absolute() or ".." in part.parts or (part.parts and ":" in part.parts[0]):
                raise HTTPException(400, "ZIP contains an unsafe path.")
            total_size += entry.file_size
            if total_size > MAX_EXTRACTED_MB * 1024 * 1024:
                raise HTTPException(413, f"Expanded ZIP exceeds {MAX_EXTRACTED_MB} MB.")
            target = (destination / Path(*part.parts)).resolve()
            if destination.resolve() not in target.parents and target != destination.resolve():
                raise HTTPException(400, "ZIP contains an unsafe path.")
        archive.extractall(destination)

@router.post("/upload")
async def upload_repository(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(400, "Please upload a .zip file.")
    repo_id = str(uuid.uuid4())
    repo_dir = UPLOAD_DIR / repo_id
    repo_dir.mkdir(parents=True)
    zip_path = repo_dir / "upload.zip"
    try:
        size = 0
        with zip_path.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_MB * 1024 * 1024:
                    raise HTTPException(413, f"Upload exceeds {MAX_UPLOAD_MB} MB.")
                out.write(chunk)
        if not zipfile.is_zipfile(zip_path):
            raise HTTPException(400, "Uploaded file is not a valid ZIP archive.")
        source_dir = repo_dir / "source"
        source_dir.mkdir()
        safe_extract(zip_path, source_dir)
        zip_path.unlink(missing_ok=True)
        dirs = [p for p in source_dir.iterdir() if p.is_dir()]
        root_files = [p for p in source_dir.iterdir() if p.is_file()]
        analysis_root = dirs[0] if len(dirs) == 1 and not root_files else source_dir
        result = analyze_repository(analysis_root)
        name = Path(file.filename).stem[:200]
        db.add(Repository(id=repo_id, name=name, total_files=result["total_files"],
                          analyzed_files=result["analyzed_files"]))
        for item in result["files"]:
            db.add(SourceFile(repository_id=repo_id, path=item["path"], language=item["language"],
                loc=item["loc"], function_count=item["function_count"], class_count=item["class_count"],
                complexity=item["complexity"], dependency_count=item["dependency_count"],
                risk_score=item["risk_score"], risk_level=item["risk_level"],
                findings_json=json.dumps(item["findings"])))
        db.commit()
        (repo_dir / "report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        return {"repository_id": repo_id, "repository_name": name, "total_files": result["total_files"],
                "analyzed_files": result["analyzed_files"], "message": "Repository uploaded and analyzed."}
    except Exception as exc:
        db.rollback()
        shutil.rmtree(repo_dir, ignore_errors=True)
        if isinstance(exc, HTTPException):
            raise
        if isinstance(exc, zipfile.BadZipFile):
            raise HTTPException(400, "Invalid or corrupted ZIP archive.")
        raise HTTPException(500, f"Analysis failed: {exc}")
    finally:
        await file.close()

@router.get("/{repository_id}")
def repository_detail(repository_id: str, db: Session = Depends(get_db)):
    repo = db.get(Repository, repository_id)
    if not repo:
        raise HTTPException(404, "Repository not found.")
    rows = db.query(SourceFile).filter(SourceFile.repository_id == repository_id).all()
    report_file = UPLOAD_DIR / repository_id / "report.json"
    report = json.loads(report_file.read_text(encoding="utf-8")) if report_file.exists() else {}
    levels = [r.risk_level for r in rows]
    scores = [r.risk_score for r in rows]
    return {"repository_id": repo.id, "repository_name": repo.name, "total_files": repo.total_files,
        "analyzed_files": repo.analyzed_files, "high_risk": levels.count("High"),
        "medium_risk": levels.count("Medium"), "low_risk": levels.count("Low"),
        "average_risk": round(sum(scores)/len(scores), 1) if scores else 0,
        "languages": report.get("languages", {}), "dependency_edges": report.get("dependency_edges", 0),
        "files": report.get("files", []), "findings": report.get("findings", [])}

@router.get("/{repository_id}/report")
def repository_report(repository_id: str):
    path = UPLOAD_DIR / repository_id / "report.json"
    if not path.exists():
        raise HTTPException(404, "Report not found.")
    return JSONResponse(content=json.loads(path.read_text(encoding="utf-8")))
