
import json
import logging
import shutil
import uuid
import zipfile

from pathlib import Path, PurePosixPath
from uuid import UUID

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Depends,
)
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from .config import (
    UPLOAD_DIR,
    MAX_UPLOAD_MB,
    MAX_ZIP_ENTRIES,
    MAX_EXTRACTED_MB,
)
from .database import get_db
from .models import Repository, SourceFile
from .analyzer import analyze_repository


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/repositories",
    tags=["Repositories"],
)


def validate_repository_id(repository_id: str) -> str:
    """Validate repository ID before using it in filesystem paths."""

    try:
        return str(UUID(repository_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid repository ID.",
        )


def safe_extract(zip_path: Path, destination: Path):
    """Validate ZIP contents before extracting files."""

    total_size = 0
    destination = destination.resolve()

    with zipfile.ZipFile(zip_path) as archive:

        entries = archive.infolist()

        if len(entries) > MAX_ZIP_ENTRIES:
            raise HTTPException(
                status_code=413,
                detail=f"ZIP has too many entries; limit is {MAX_ZIP_ENTRIES}.",
            )

        for entry in entries:

            name = entry.filename.replace("\\", "/")
            part = PurePosixPath(name)

            # Prevent absolute paths and directory traversal
            if (
                part.is_absolute()
                or ".." in part.parts
                or (part.parts and ":" in part.parts[0])
            ):
                raise HTTPException(
                    status_code=400,
                    detail="ZIP contains an unsafe path.",
                )

            total_size += entry.file_size

            if total_size > MAX_EXTRACTED_MB * 1024 * 1024:
                raise HTTPException(
                    status_code=413,
                    detail=f"Expanded ZIP exceeds {MAX_EXTRACTED_MB} MB.",
                )

            target = (destination / Path(*part.parts)).resolve()

            if (
                destination not in target.parents
                and target != destination
            ):
                raise HTTPException(
                    status_code=400,
                    detail="ZIP contains an unsafe path.",
                )

        # Extract only after all entries have passed validation
        archive.extractall(destination)


@router.post("/upload")
async def upload_repository(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload, extract, analyze, and save a repository."""

    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a .zip file.",
        )

    repo_id = str(uuid.uuid4())

    repo_dir = UPLOAD_DIR / repo_id
    repo_dir.mkdir(parents=True, exist_ok=False)

    zip_path = repo_dir / "upload.zip"

    try:

        # Save uploaded ZIP with a size limit
        size = 0

        with zip_path.open("wb") as output:

            while chunk := await file.read(1024 * 1024):

                size += len(chunk)

                if size > MAX_UPLOAD_MB * 1024 * 1024:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Upload exceeds {MAX_UPLOAD_MB} MB.",
                    )

                output.write(chunk)

        # Validate ZIP archive
        if not zipfile.is_zipfile(zip_path):
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is not a valid ZIP archive.",
            )

        # Extract repository
        source_dir = repo_dir / "source"
        source_dir.mkdir()

        safe_extract(zip_path, source_dir)

        zip_path.unlink(missing_ok=True)

        # Detect repository root
        dirs = [
            path for path in source_dir.iterdir()
            if path.is_dir()
        ]

        root_files = [
            path for path in source_dir.iterdir()
            if path.is_file()
        ]

        analysis_root = (
            dirs[0]
            if len(dirs) == 1 and not root_files
            else source_dir
        )

        # Analyze repository
        result = analyze_repository(analysis_root)

        name = Path(file.filename).stem[:200]

        # Write report before committing database records.
        # If report generation fails, the DB transaction is not committed.
        report_path = repo_dir / "report.json"

        report_path.write_text(
            json.dumps(result, indent=2),
            encoding="utf-8",
        )

        # Save repository record
        db.add(
            Repository(
                id=repo_id,
                name=name,
                total_files=result["total_files"],
                analyzed_files=result["analyzed_files"],
            )
        )

        # Save analyzed source-file records
        for item in result["files"]:

            db.add(
                SourceFile(
                    repository_id=repo_id,
                    path=item["path"],
                    language=item["language"],
                    loc=item["loc"],
                    function_count=item["function_count"],
                    class_count=item["class_count"],
                    complexity=item["complexity"],
                    dependency_count=item["dependency_count"],
                    risk_score=item["risk_score"],
                    risk_level=item["risk_level"],
                    findings_json=json.dumps(item["findings"]),
                )
            )

        db.commit()

        return {
            "repository_id": repo_id,
            "repository_name": name,
            "total_files": result["total_files"],
            "analyzed_files": result["analyzed_files"],
            "message": "Repository uploaded and analyzed.",
        }

    except Exception as exc:

        db.rollback()

        # Remove partially uploaded or analyzed repository files
        shutil.rmtree(repo_dir, ignore_errors=True)

        if isinstance(exc, HTTPException):
            raise

        if isinstance(exc, zipfile.BadZipFile):
            raise HTTPException(
                status_code=400,
                detail="Invalid or corrupted ZIP archive.",
            )

        logger.exception("Repository analysis failed")

        raise HTTPException(
            status_code=500,
            detail="Repository analysis failed. Please check the ZIP file and try again.",
        )

    finally:
        await file.close()


@router.get("/{repository_id}")
def repository_detail(
    repository_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve repository analysis results."""

    repository_id = validate_repository_id(repository_id)

    repo = db.get(Repository, repository_id)

    if not repo:
        raise HTTPException(
            status_code=404,
            detail="Repository not found.",
        )

    rows = (
        db.query(SourceFile)
        .filter(SourceFile.repository_id == repository_id)
        .all()
    )

    report_file = UPLOAD_DIR / repository_id / "report.json"

    report = {}

    if report_file.exists():
        report = json.loads(
            report_file.read_text(encoding="utf-8")
        )

    levels = [row.risk_level for row in rows]
    scores = [row.risk_score for row in rows]

    return {
        "repository_id": repo.id,
        "repository_name": repo.name,
        "total_files": repo.total_files,
        "analyzed_files": repo.analyzed_files,
        "high_risk": levels.count("High"),
        "medium_risk": levels.count("Medium"),
        "low_risk": levels.count("Low"),
        "average_risk": (
            round(sum(scores) / len(scores), 1)
            if scores
            else 0
        ),
        "languages": report.get("languages", {}),
        "dependency_edges": report.get("dependency_edges", 0),
        "files": report.get("files", []),
        "findings": report.get("findings", []),
    }


@router.get("/{repository_id}/report")
def repository_report(
    repository_id: str,
    db: Session = Depends(get_db),
):
    """Download repository analysis report."""

    repository_id = validate_repository_id(repository_id)

    repo = db.get(Repository, repository_id)

    if not repo:
        raise HTTPException(
            status_code=404,
            detail="Repository not found.",
        )

    report_path = UPLOAD_DIR / repository_id / "report.json"

    if not report_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Report not found.",
        )

    try:
        report = json.loads(
            report_path.read_text(encoding="utf-8")
        )

        return JSONResponse(content=report)

    except (json.JSONDecodeError, OSError):
        logger.exception(
            "Could not read report for repository %s",
            repository_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Could not read repository report.",
        )
