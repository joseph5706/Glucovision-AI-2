from __future__ import annotations

import io
import os
from typing import Optional

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ml_engine import analyze_dataframe, infer_columns, make_demo_data

app = FastAPI(
    title="GlucoVision AI API",
    version="2.0.0",
    description="Research prototype API for CGM glucose forecasting and model evaluation.",
)

origins = os.getenv("CORS_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in origins if origin.strip()],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"name": "GlucoVision AI API", "version": "2.0.0", "docs": "/docs"}


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "glucovision-api", "version": "2.0.0"}


@app.post("/api/columns")
async def columns(file: UploadFile = File(...)):
    try:
        content = await file.read()
        df = pd.read_csv(io.BytesIO(content), nrows=10)
        if df.empty and len(df.columns) == 0:
            raise ValueError("The CSV appears to be empty.")
        return {"columns": [str(c) for c in df.columns], "suggestions": infer_columns([str(c) for c in df.columns])}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not inspect CSV: {exc}") from exc


@app.post("/api/analyze")
async def analyze(
    source: str = Form("sample"),
    interval: int = Form(5),
    model_name: str = Form("Random Forest"),
    time_col: Optional[str] = Form(None),
    glucose_col: Optional[str] = Form(None),
    insulin_col: Optional[str] = Form(None),
    carbs_col: Optional[str] = Form(None),
    range_name: str = Form("All readings"),
    custom_low: float = Form(70.0),
    custom_high: float = Form(180.0),
    file: Optional[UploadFile] = File(None),
):
    try:
        if source == "sample":
            df = make_demo_data()
            time_col, glucose_col, insulin_col, carbs_col = "timestamp", "glucose", "insulin", "carbs"
            demo_mode = True
        else:
            if file is None:
                raise ValueError("Choose a CSV file before running the analysis.")
            content = await file.read()
            df = pd.read_csv(io.BytesIO(content))
            if not glucose_col:
                guessed = infer_columns([str(c) for c in df.columns])
                glucose_col = guessed["glucose"]
                time_col = time_col or guessed["timestamp"]
                insulin_col = insulin_col or guessed["insulin"]
                carbs_col = carbs_col or guessed["carbs"]
            demo_mode = False
        result = analyze_dataframe(
            df=df,
            time_col=time_col or None,
            glucose_col=glucose_col,
            insulin_col=insulin_col or None,
            carbs_col=carbs_col or None,
            interval=interval,
            model_name=model_name,
            range_name=range_name,
            custom_low=custom_low,
            custom_high=custom_high,
            demo_mode=demo_mode,
        )
        return JSONResponse(result)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
