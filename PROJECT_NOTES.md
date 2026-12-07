[Uploading PROJECT_NOTES.md…]()
# Source review notes

## Academic source files reviewed
- `final_miniproject (1).docx`: project synopsis, abstract, introduction, literature survey, problem statement, objectives, system requirements, advantages/limitations, conclusion, references, and literature comparison table.
- `TYPE 1 DIABETES (1).pptx`: 13-slide project presentation covering the title, abstract, introduction, literature survey, problem statement, objectives, requirements, limitations, conclusion, and references.

## Working-code reference reviewed
- `glucovision_app_fixed.py`: supplied Streamlit Python prototype. The forecasting pipeline in `backend/ml_engine.py` is adapted from its data cleaning, feature construction, model factory, 30/60-minute training/evaluation, feature importance, and alert metrics.

## Deliberately not represented as implemented
TCN, GRU, CNN-GRU, XGBoost, ensemble learning, SHAP, physiological validation, Clarke Error Grid, patient-wise external validation, and OhioT1DM training are described as project aims in the academic documents, but are not implemented in the supplied working code. The new application states this limitation explicitly.
