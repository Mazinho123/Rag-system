"""
FastAPI Interface for RAG System
Run with: uvicorn api:app --reload
"""

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import os
import shutil
from pathlib import Path

# Import RAG components
import sys
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.config import get_config
from src.rag_pipeline import RAGPipeline

# Initialize FastAPI app
app = FastAPI(
    title="RAG System API",
    description="Retrieval Augmented Generation API with Groq LLM",
    version="1.0.0"
)

# Enable CORS (for frontend access)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global pipeline instance
pipeline = None


# Request/Response Models
class QueryRequest(BaseModel):
    question: str
    k: Optional[int] = 5

class QueryResponse(BaseModel):
    answer: str
    sources: List[dict]
    question: str
    num_sources: int

class BatchQueryRequest(BaseModel):
    questions: List[str]
    k: Optional[int] = 5

class StatusResponse(BaseModel):
    status: str
    message: str

class StatsResponse(BaseModel):
    documents_loaded: int
    chunks_created: int
    llm_model: str
    vector_store_documents: int


# Startup event
@app.on_event("startup")
async def startup_event():
    """Initialize the RAG pipeline on startup"""
    global pipeline
    try:
        config = get_config()
        pipeline = RAGPipeline(
            groq_api_key=config.GROQ_API_KEY,
            vector_store_path=config.VECTOR_STORE_PATH,
            documents_path=config.DOCUMENTS_PATH
        )
        print("✓ RAG Pipeline initialized")
    except Exception as e:
        print(f"✗ Error initializing pipeline: {e}")


# Routes
@app.get("/", response_model=StatusResponse)
async def root():
    """Health check endpoint"""
    return StatusResponse(
        status="ok",
        message="RAG System API is running"
    )


@app.get("/stats", response_model=StatsResponse)
async def get_stats():
    """Get pipeline statistics"""
    if pipeline is None:
        raise HTTPException(status_code=500, detail="Pipeline not initialized")
    
    stats = pipeline.get_pipeline_stats()
    return StatsResponse(
        documents_loaded=stats["documents_loaded"],
        chunks_created=stats["chunks_created"],
        llm_model=stats["llm_model"],
        vector_store_documents=stats["vector_store_stats"].get("total_documents", 0)
    )


@app.post("/load-documents", response_model=StatusResponse)
async def load_documents(directory: Optional[str] = None):
    """Load documents from directory"""
    if pipeline is None:
        raise HTTPException(status_code=500, detail="Pipeline not initialized")
    
    try:
        count = pipeline.load_documents(directory=directory)
        return StatusResponse(
            status="ok",
            message=f"Loaded {count} documents"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/process", response_model=StatusResponse)
async def process_documents():
    """Process loaded documents (chunk and embed)"""
    if pipeline is None:
        raise HTTPException(status_code=500, detail="Pipeline not initialized")
    
    try:
        chunk_count = pipeline.process_documents()
        return StatusResponse(
            status="ok",
            message=f"Created {chunk_count} chunks and embedded them"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    """Ask a question and get an answer"""
    if pipeline is None:
        raise HTTPException(status_code=500, detail="Pipeline not initialized")
    
    try:
        result = pipeline.query(
            question=request.question,
            k=request.k
        )
        return QueryResponse(
            answer=result["answer"],
            sources=result["sources"],
            question=result["question"],
            num_sources=result["num_sources"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/batch-query")
async def batch_query(request: BatchQueryRequest):
    """Ask multiple questions"""
    if pipeline is None:
        raise HTTPException(status_code=500, detail="Pipeline not initialized")
    
    try:
        results = pipeline.batch_query(
            questions=request.questions,
            k=request.k
        )
        return {"results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/upload", response_model=StatusResponse)
async def upload_file(file: UploadFile = File(...)):
    """Upload a document file (PDF or TXT)"""
    if pipeline is None:
        raise HTTPException(status_code=500, detail="Pipeline not initialized")
    
    # Check file type
    if not (file.filename.endswith('.pdf') or file.filename.endswith('.txt')):
        raise HTTPException(status_code=400, detail="Only PDF and TXT files are supported")
    
    try:
        # Save uploaded file
        upload_path = Path("./data") / file.filename
        with open(upload_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        return StatusResponse(
            status="ok",
            message=f"File '{file.filename}' uploaded successfully to ./data"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/reset", response_model=StatusResponse)
async def reset_pipeline():
    """Reset the pipeline and clear vector store"""
    if pipeline is None:
        raise HTTPException(status_code=500, detail="Pipeline not initialized")
    
    try:
        pipeline.reset_pipeline()
        return StatusResponse(
            status="ok",
            message="Pipeline reset successfully"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Run with: uvicorn api:app --reload --port 8000
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
