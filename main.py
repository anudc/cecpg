import time
import uuid
from typing import Optional

from fastapi import FastAPI, BackgroundTasks, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, String
from sqlalchemy.orm import declarative_base, sessionmaker, Session


# ================================================================
# 1. DATABASE SETUP
# ================================================================

DATABASE_URL = "sqlite:///./jobs.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


class JobModel(Base):
    __tablename__ = "jobs"

    id = Column(String, primary_key=True, index=True)
    product_name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    status = Column(String, default="pending")
    prompt = Column(String, nullable=True)
    result_url = Column(String, nullable=True)


Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# ================================================================
# 2. FASTAPI APPLICATION
# ================================================================

app = FastAPI(
    title="GlitrAI Mini Content Engine",
    version="1.0.0"
)

app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static"
)


# ================================================================
# 3. PYDANTIC SCHEMAS
# ================================================================

class JobCreate(BaseModel):
    product_name: str
    description: Optional[str] = None


class JobResponse(BaseModel):
    job_id: str
    status: str
    prompt: Optional[str] = None
    result_url: Optional[str] = None


# ================================================================
# 4. BACKGROUND JOB PROCESSING
# ================================================================

def process_generation_job(job_id: str):

    # Simulate AI processing
    time.sleep(3)

    db = SessionLocal()

    try:
        job = (
            db.query(JobModel)
            .filter(JobModel.id == job_id)
            .first()
        )

        if job:

            # Generate a simple prompt based on the input
            description = job.description or ""

            generated_prompt = (
                f"Create a professional product image of "
                f"{job.product_name}. "
                f"{description}"
            )

            job.status = "completed"
            job.prompt = generated_prompt

            # Existing image inside static folder
            job.result_url = "/static/florentineoutput.jpeg"

            db.commit()

    finally:
        db.close()


# ================================================================
# 5. ROOT ENDPOINT
# ================================================================

@app.get("/")
def read_root():

    return {
        "message": "GlitrAI Mini Content Engine is running.",
        "ui": "/static/index.html"
    }


# ================================================================
# 6. CREATE GENERATION JOB
# ================================================================

@app.post(
    "/generate",
    response_model=JobResponse
)
def create_job(
    payload: JobCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):

    # Validate product name
    if not payload.product_name.strip():
        raise HTTPException(
            status_code=400,
            detail="Product name cannot be empty."
        )

    # Generate unique job ID
    job_id = str(uuid.uuid4())

    # Create database record
    new_job = JobModel(
        id=job_id,
        product_name=payload.product_name.strip(),
        description=payload.description,
        status="pending",
        prompt=None,
        result_url=None
    )

    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    # Start background processing
    background_tasks.add_task(
        process_generation_job,
        job_id
    )

    return JobResponse(
        job_id=new_job.id,
        status=new_job.status,
        prompt=new_job.prompt,
        result_url=new_job.result_url
    )


# ================================================================
# 7. GET JOB STATUS
# ================================================================

@app.get(
    "/jobs/{job_id}",
    response_model=JobResponse
)
def get_job_status(
    job_id: str,
    db: Session = Depends(get_db)
):

    job = (
        db.query(JobModel)
        .filter(JobModel.id == job_id)
        .first()
    )

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found."
        )

    return JobResponse(
        job_id=job.id,
        status=job.status,
        prompt=job.prompt,
        result_url=job.result_url
    )