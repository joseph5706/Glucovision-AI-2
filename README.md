[README.md](https://github.com/user-attachments/files/35961164/README.md)
# GlucoVision AI 2.0

A standalone web application for the academic research prototype **“Interpretable TCN for Glucose Forecasting and Hypo-/Hyperglycemia Detection in Type 1 Diabetes.”** This version replaces the Streamlit UI with a responsive HTML/CSS/JavaScript frontend and a Python FastAPI backend.

> **Research prototype only — not a medical device.** Do not use its forecasts, flags, charts, or metrics to make insulin, food, medication, or treatment decisions. Follow a clinician's care plan and prescribed monitoring method.

## Project structure

```text
GlucoVision_AI_2.0/
├── index.html             # Dashboard UI
├── style.css              # Responsive dark visual system
├── app.js                 # UI state, CSV mapping, API calls, charts
├── config.js              # Python API base URL
├── vercel.json            # Static frontend deployment config
├── render.yaml            # Render Python API deployment config
├── backend/
│   ├── main.py            # FastAPI endpoints
│   ├── ml_engine.py       # Data preparation, features, training, metrics
│   └── requirements.txt
└── README.md
```

## Implemented functionality preserved from the supplied Python prototype

- Sample dataset generation (synthetic demo data, never a real patient record).
- CSV upload and mapping of timestamp, glucose, insulin, and carbohydrate columns.
- CGM sampling interval selection: 5, 10, or 15 minutes.
- Random Forest (`RandomForestRegressor`).
- Extra Trees (`ExtraTreesRegressor`).
- “Gradient Boosting” option implemented by the supplied code as `HistGradientBoostingRegressor`.
- 30-minute and 60-minute forecasts.
- 70 mg/dL low and 180 mg/dL high reference thresholds.
- Time in range, mean glucose, estimated GMI, glucose trend, recent records.
- Tree-model feature importance (not SHAP).
- Chronological 80/20 holdout evaluation: RMSE, MAE, alert precision, alert sensitivity, and alert F1.

The existing modelling logic is kept in `backend/ml_engine.py`; the user interface and request handling have been separated from it. The app recomputes the evaluation and latest forecasts when the user changes the model, interval, range, or CSV mapping.

## Research-scope distinction

The synopsis/presentation propose a wider benchmark involving OhioT1DM, simple baselines, XGBoost, GRU, CNN-GRU, TCN, ensembles, SHAP, physiological consistency checks, and Clarke Error Grid analysis. Those items are **not implemented in the supplied working Python prototype**, so this version does not claim to provide them. They can be added as separate research milestones once the corresponding datasets, training code, and validation are available.

The OhioT1DM dataset is not included. Access to it is subject to the dataset's research data-use agreement. The built-in sample is generated synthetic data. Uploaded CSV data is processed by the Python API and is not persisted by this application.

## Run locally

Requirements: Python 3.10+ and a modern browser.

1. Open a terminal in the `backend` folder.
2. Create and activate a virtual environment.
3. Install dependencies and start the API:

   ```bash
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn main:app --reload --host 127.0.0.1 --port 8000
   ```

4. In a second terminal, open the project root and serve the frontend:

   ```bash
   python -m http.server 5500
   ```

5. Visit `http://127.0.0.1:5500`. The local frontend defaults to `http://127.0.0.1:8000` for the API.
6. API health and interactive docs: `http://127.0.0.1:8000/api/health` and `http://127.0.0.1:8000/docs`.

Do not open `index.html` directly with `file://`; use the local HTTP server.

## Deploy the Python API to Render

1. Push this project to GitHub.
2. In Render, create a **Blueprint** from the repository, or create a new **Web Service**.
3. If using `render.yaml`, Render reads the service configuration automatically. The API service uses `backend` as its root directory, installs `backend/requirements.txt`, and starts `uvicorn main:app --host 0.0.0.0 --port $PORT`.
4. After deployment, copy the Render service URL, for example `https://your-glucovision-api.onrender.com`.
5. Check `https://YOUR-RENDER-URL/api/health` returns `{"status":"ok", ...}`.

For production, set the Render environment variable `CORS_ORIGINS` to your exact Vercel frontend origin, e.g. `https://your-project.vercel.app`. The default `*` is convenient for initial testing but should be narrowed for production.

## Deploy the frontend to Vercel

1. In `config.js`, replace the empty API URL with the deployed Render URL:

   ```js
   window.GLUCO_API_BASE = "https://your-glucovision-api.onrender.com";
   ```

2. Commit and push the change.
3. Import the GitHub repository into Vercel.
4. Use the repository root as the project root. No build command is required; this is a static frontend.
5. Deploy. Open the Vercel URL and test the sample dataset and CSV upload.
6. Set `CORS_ORIGINS` on Render to the Vercel origin and redeploy the API if you had initially left it as `*`.

## API endpoints

- `GET /api/health` — service health.
- `POST /api/columns` — inspect uploaded CSV headers and suggest column mappings.
- `POST /api/analyze` — analyze the sample dataset or an uploaded CSV. Accepts multipart form fields for source, sampling interval, estimator, column mappings, and selected range.

## Input CSV format

A CSV needs at least 80 valid glucose readings. A timestamp column is recommended. Insulin and carbohydrate columns are optional; when absent, those inputs are treated as zero. The user chooses the correct column mapping in the interface. Glucose values are expected in mg/dL.

## Important methodological notes

- Evaluation uses a chronological 80/20 split, as in the supplied implementation; it is not patient-wise external validation.
- The models are trained when an analysis request is made. This is a demonstration workflow, not a production inference service with pre-trained model artifacts.
- “Time in range” uses the 70–180 mg/dL interval. “Estimated GMI” is calculated from the mean glucose using the formula present in the supplied source.
- Alert precision/sensitivity/F1 are computed by classifying values outside the reference band. They do not establish clinical safety.
- Feature importance is estimator-level relative importance. It is not SHAP and does not prove causation.
- The app has no authentication, patient account storage, clinical integration, or persistent uploaded-file storage. Do not upload identifiable patient information to a public demo deployment.

## Credits / academic context

Prepared for the VVIT Department of Artificial Intelligence and Machine Learning project synopsis and presentation. Project title: **Interpretable TCN for Glucose Forecasting and Hypo-/Hyperglycemia Detection in Type 1 Diabetes**.
