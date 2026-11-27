"""
Simple FastAPI fixture application for DocAI integration testing.
This file is intentionally simple to test parsing and indexing.
"""
from fastapi import FastAPI, HTTPException
from utils import DataProcessor

app = FastAPI(title="TestAPI", description="A simple test API", version="1.0.0")
processor = DataProcessor(name="fixture-processor")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "TestAPI"}


@app.get("/items/{item_id}")
async def get_item(item_id: int):
    """Get an item by its ID."""
    if item_id <= 0:
        raise HTTPException(status_code=422, detail="item_id must be positive")
    result = processor.process(item_id)
    return {"item_id": item_id, "result": result, "processor": processor.name}


@app.post("/items")
async def create_item(data: dict):
    """Create a new item."""
    if "name" not in data:
        raise HTTPException(status_code=422, detail="Field 'name' is required")
    processed = processor.process(data)
    return {"created": True, "data": processed}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
