"""Main FastAPI application."""

from fastapi import FastAPI, File, UploadFile, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from typing import List, Optional
import uvicorn
import os
from pathlib import Path
import shutil
import logging

from .core.config import settings
from .core.database import MongoDB
from .services.etl.pipeline import DocumentProcessingPipeline

# Configure logging
logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=settings.DESCRIPTION,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize pipeline
pipeline = DocumentProcessingPipeline({
    "ocr_engine": settings.OCR_ENGINE,
    "languages": settings.OCR_LANGUAGES,
})

# Create upload directory
UPLOAD_DIR = Path(settings.UPLOAD_DIR)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@app.on_event("startup")
async def startup_event():
    """Startup event handler."""
    logger.info("Starting application...")
    await MongoDB.connect()
    logger.info("Application started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Shutdown event handler."""
    logger.info("Shutting down application...")
    await MongoDB.disconnect()
    logger.info("Application shut down")


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "AI-Driven Document-to-Database Automation System",
        "version": settings.VERSION,
        "status": "running",
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "version": settings.VERSION,
    }


@app.post("/api/v1/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    document_type: str = "invoice",
    process_immediately: bool = True,
    background_tasks: BackgroundTasks = None,
):
    """Upload and optionally process a document.

    Args:
        file: Document file
        document_type: Type of document (invoice, receipt, etc.)
        process_immediately: Whether to process immediately or queue

    Returns:
        Upload confirmation with document ID
    """
    try:
        # Validate file type
        file_ext = file.filename.split(".")[-1].lower()
        if file_ext not in settings.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"File type .{file_ext} not allowed. Allowed types: {settings.ALLOWED_EXTENSIONS}",
            )

        # Generate unique filename
        import uuid
        document_id = str(uuid.uuid4())
        file_path = UPLOAD_DIR / f"{document_id}.{file_ext}"

        # Save file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        logger.info(f"File uploaded: {file_path}")

        # Process document
        if process_immediately:
            result = pipeline.process_document(str(file_path), document_type)

            # Save to database (MongoDB)
            collection = MongoDB.get_collection("documents")
            await collection.insert_one(result)

            return JSONResponse(
                status_code=200,
                content={
                    "message": "Document uploaded and processed successfully",
                    "document_id": document_id,
                    "status": result["status"],
                    "extracted_data": result.get("extracted_data", {}),
                    "requires_review": result.get("requires_review", False),
                },
            )
        else:
            # Queue for background processing
            if background_tasks:
                background_tasks.add_task(
                    process_document_background, str(file_path), document_type
                )

            return JSONResponse(
                status_code=202,
                content={
                    "message": "Document uploaded and queued for processing",
                    "document_id": document_id,
                },
            )

    except Exception as e:
        logger.error(f"Upload failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


async def process_document_background(file_path: str, document_type: str):
    """Process document in background."""
    try:
        result = pipeline.process_document(file_path, document_type)
        collection = MongoDB.get_collection("documents")
        await collection.insert_one(result)
        logger.info(f"Background processing complete: {result['document_id']}")
    except Exception as e:
        logger.error(f"Background processing failed: {e}", exc_info=True)


@app.post("/api/v1/documents/batch")
async def upload_batch(
    files: List[UploadFile] = File(...),
    document_type: str = "invoice",
):
    """Upload and process multiple documents in batch.

    Args:
        files: List of document files
        document_type: Type of documents

    Returns:
        Batch processing results
    """
    try:
        file_paths = []

        # Save all files
        for file in files:
            import uuid
            document_id = str(uuid.uuid4())
            file_ext = file.filename.split(".")[-1].lower()
            file_path = UPLOAD_DIR / f"{document_id}.{file_ext}"

            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            file_paths.append(str(file_path))

        # Process batch
        batch_result = pipeline.process_batch(file_paths, document_type)

        # Save results to database
        collection = MongoDB.get_collection("batches")
        await collection.insert_one(batch_result)

        return JSONResponse(
            status_code=200,
            content={
                "message": "Batch processed successfully",
                "batch_id": batch_result["batch_id"],
                "total_documents": batch_result["total_documents"],
                "successful": batch_result["successful"],
                "failed": batch_result["failed"],
            },
        )

    except Exception as e:
        logger.error(f"Batch upload failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/documents/{document_id}")
async def get_document(document_id: str):
    """Get document details by ID.

    Args:
        document_id: Document ID

    Returns:
        Document details
    """
    try:
        collection = MongoDB.get_collection("documents")
        document = await collection.find_one({"document_id": document_id})

        if not document:
            raise HTTPException(status_code=404, detail="Document not found")

        # Remove MongoDB _id
        document.pop("_id", None)

        return document

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/documents")
async def list_documents(
    skip: int = 0,
    limit: int = 50,
    document_type: Optional[str] = None,
    status: Optional[str] = None,
):
    """List documents with pagination and filters.

    Args:
        skip: Number of documents to skip
        limit: Maximum number of documents to return
        document_type: Filter by document type
        status: Filter by status

    Returns:
        List of documents
    """
    try:
        collection = MongoDB.get_collection("documents")

        # Build query
        query = {}
        if document_type:
            query["document_type"] = document_type
        if status:
            query["status"] = status

        # Execute query
        cursor = collection.find(query).skip(skip).limit(limit).sort("started_at", -1)
        documents = await cursor.to_list(length=limit)

        # Remove MongoDB _id
        for doc in documents:
            doc.pop("_id", None)

        # Get total count
        total = await collection.count_documents(query)

        return {
            "documents": documents,
            "total": total,
            "skip": skip,
            "limit": limit,
        }

    except Exception as e:
        logger.error(f"Failed to list documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/v1/documents/{document_id}")
async def update_document(document_id: str, updates: dict):
    """Update document data.

    Args:
        document_id: Document ID
        updates: Fields to update

    Returns:
        Updated document
    """
    try:
        collection = MongoDB.get_collection("documents")

        # Update document
        result = await collection.update_one(
            {"document_id": document_id},
            {"$set": updates}
        )

        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Document not found")

        # Get updated document
        document = await collection.find_one({"document_id": document_id})
        document.pop("_id", None)

        return document

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/v1/documents/{document_id}")
async def delete_document(document_id: str):
    """Delete a document.

    Args:
        document_id: Document ID

    Returns:
        Deletion confirmation
    """
    try:
        collection = MongoDB.get_collection("documents")

        result = await collection.delete_one({"document_id": document_id})

        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Document not found")

        return {"message": "Document deleted successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/analytics/summary")
async def get_analytics_summary():
    """Get analytics summary.

    Returns:
        Analytics data
    """
    try:
        collection = MongoDB.get_collection("documents")

        # Get total documents
        total = await collection.count_documents({})

        # Get counts by status
        statuses = await collection.aggregate([
            {"$group": {"_id": "$status", "count": {"$sum": 1}}}
        ]).to_list(length=100)

        # Get counts by document type
        types = await collection.aggregate([
            {"$group": {"_id": "$document_type", "count": {"$sum": 1}}}
        ]).to_list(length=100)

        # Get average processing time
        avg_time = await collection.aggregate([
            {"$group": {"_id": None, "avg_time": {"$avg": "$processing_time"}}}
        ]).to_list(length=1)

        return {
            "total_documents": total,
            "by_status": {item["_id"]: item["count"] for item in statuses},
            "by_type": {item["_id"]: item["count"] for item in types},
            "avg_processing_time": avg_time[0]["avg_time"] if avg_time else 0,
        }

    except Exception as e:
        logger.error(f"Failed to get analytics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/documents/{document_id}/approve")
async def approve_document(document_id: str):
    """Approve a document.

    Args:
        document_id: Document ID

    Returns:
        Approval confirmation
    """
    try:
        collection = MongoDB.get_collection("documents")

        result = await collection.update_one(
            {"document_id": document_id},
            {"$set": {"status": "approved", "requires_review": False}}
        )

        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Document not found")

        return {"message": "Document approved successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to approve document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/documents/{document_id}/reject")
async def reject_document(document_id: str, reason: Optional[str] = None):
    """Reject a document.

    Args:
        document_id: Document ID
        reason: Rejection reason

    Returns:
        Rejection confirmation
    """
    try:
        collection = MongoDB.get_collection("documents")

        update_data = {"status": "rejected"}
        if reason:
            update_data["rejection_reason"] = reason

        result = await collection.update_one(
            {"document_id": document_id},
            {"$set": update_data}
        )

        if result.matched_count == 0:
            raise HTTPException(status_code=404, detail="Document not found")

        return {"message": "Document rejected successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to reject document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
