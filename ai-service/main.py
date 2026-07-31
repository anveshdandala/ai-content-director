from fastapi import FastAPI
from routes.guide import router as guide_router
from routes.validate import router as validate_router

app = FastAPI(title="AI Content Director — AI Service")

app.include_router(guide_router)
app.include_router(validate_router)

@app.get("/")
def root():
    return {"message": "AI service is running"}
