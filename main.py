import time
import uuid
from typing import Optional
from fastapi import FastAPI, BackgroundTasks, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

# ------------------------------------------------------------------
# 1. Database Setup (SQLite)
# ------------------------------------------------------------------
DATABASE_URL = "sqlite:///./jobs.db"

engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class JobModel(Base):
    __tablename__ = "jobs"

    id = Column(String, primary_index=True, primary_key=True)
    product_name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    status = Column(String, default="pending")
    result_url = Column(String, nullable=True)


Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ------------------------------------------------------------------
# 2. FastAPI Application Initialization & Static Mount
# ------------------------------------------------------------------
app = FastAPI(title="Mini Content Engine API")

# Serve files from the static directory (index.html, florentineoutput.jpeg)
app.mount("/static", StaticFiles(directory="static"), name="static")


# ------------------------------------------------------------------
# 3. Pydantic Schemas
# ------------------------------------------------------------------
class JobCreate(BaseModel):
    product_name: str
    description: Optional[str] = None


class JobResponse(BaseModel):
    job_id: str
    status: str
    result_url: Optional[str] = None


# ------------------------------------------------------------------
# 4. Background Task Processing
# ------------------------------------------------------------------
def process_generation_job(job_id: str):
    """
    Simulates AI image generation, running in a background thread.
    After 3 seconds, sets job status to completed and assigns image URL.
    """
    # Wait 3 seconds to simulate AI image processing
    time.sleep(3)

    db = SessionLocal()
    try:
        job = db.query(JobModel).filter(JobModel.id == job_id).first()
        if job:
            job.status = "completed"
            job.result_url = "/static/florentineoutput.jpeg"
            db.commit()
    finally:
        db.close()


# ------------------------------------------------------------------
# 5. API Endpoints
# ------------------------------------------------------------------
@app.get("/")
def read_root():
    """Serves index.html or welcome message."""
    return {"message": "Glitr AI Mini Content Engine Running. Access UI at /static/index.html"}


@app.post("/generate", response_model=JobResponse)
def create_job(
    payload: JobCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Creates a new generation task, saves it as pending,
    and launches background processing.
    """
    job_id = str(uuid.uuid4())
    
    new_job = JobModel(
        id=job_id,
        product_name=payload.product_name,
        description=payload.description,
        status="pending",
        result_url=None
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    # Schedule the simulation job in the background
    background_tasks.add_task(process_generation_job, job_id)

    return JobResponse(job_id=job_id, status=new_job.status, result_url=new_job.result_url)


@app.get("/jobs/{job_id}", response_model=JobResponse)
def get_job_status(job_id: str, db: Session = Depends(get_db)):
    """
    Poll endpoint used by the frontend to check current job status.
    """
    job = db.query(JobModel).filter(JobModel.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobResponse(
        job_id=job.id,
        status=job.status,
        result_url=job.result_url
    )