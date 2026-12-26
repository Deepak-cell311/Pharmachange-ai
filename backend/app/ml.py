"""Offline synthetic-data text classifiers. No hosted model or network calls."""
from __future__ import annotations

import hashlib
import json
import os
import random
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.pipeline import make_pipeline, FeatureUnion

VERSION = "synthetic-v1"
ARTIFACTS = Path(os.getenv("MODEL_DIR", Path(__file__).resolve().parents[1] / "artifacts"))
AREAS = {
    "Manufacturing": ["move tablet compression to an alternate manufacturing facility", "transfer sterile filling to a new production line", "replace a granulation mixer in the manufacturing suite", "increase commercial batch scale at the approved plant", "modify drying equipment and operating parameters", "relocate packaging production to another site", "change manufacturing process hold time", "introduce a new coating machine", "revise equipment cleaning cycle in production", "move drug product manufacturing to a contract plant", "change production line speed and fill volume", "adjust in-process tablet compression settings"],
    "Quality Control": ["revise analytical assay method for release testing", "change quality control laboratory instrumentation", "update impurity test specification and detection limit", "implement a new stability testing protocol", "replace dissolution testing equipment", "revise sampling procedure for finished product testing", "update chromatographic system suitability criteria", "change analytical method validation approach", "qualify a reference standard in the QC laboratory", "modify microbial test acceptance criteria", "update release assay sample preparation", "transfer analytical testing to a qualified laboratory"],
    "Regulatory Affairs": ["revise carton labeling and patient leaflet wording", "update product information in the marketing authorization dossier", "change registered legal manufacturer name in submission documents", "correct administrative information in a regulatory filing", "update approved labeling translations for multiple markets", "revise submission module document references", "replace package insert text following agency correspondence", "align market-specific artwork with approved product information", "update regulatory submission commitments register", "correct dossier administrative forms and contact details", "revise labeling presentation for a new pack size", "update authorization holder address on registered documents"],
    "Supply Chain": ["replace active ingredient supplier with a qualified vendor", "introduce an alternate raw material source", "change distribution warehouse and logistics provider", "qualify new packaging material vendor", "update cold-chain transportation route and carrier", "change supplier quality agreement and sourcing arrangement", "relocate finished goods storage to an alternate warehouse", "revise incoming supplier qualification process", "change component material supply contract", "introduce backup distributor for commercial shipments", "replace vendor responsible for primary packaging components", "update transport packaging for temperature-controlled distribution"],
    "Quality Systems": ["revise deviation investigation procedure and CAPA workflow", "update change control approval matrix and SOP", "replace electronic quality management system", "modify document control and training procedure", "update periodic quality review workflow", "revise audit finding escalation process", "introduce electronic signature procedure in quality records", "change quality incident investigation template", "revise CAPA effectiveness verification process", "update controlled document lifecycle procedure", "change quality system access review and role permissions", "update SOP training assignment workflow"],
}
PRIORITIES = {
    "Routine": ["editorial clarification only, no product or process impact identified", "administrative correction with no change to approved specifications", "formatting and document reference alignment, evidence already complete", "minor wording correction, documented scope limited to internal records", "replacement of duplicate records without altering a process"],
    "Elevated": ["cross-functional review requested, supporting evidence is incomplete", "implementation planned but validation documents remain outstanding", "multiple functions affected and impact assessment is pending", "new supplier or process requires a documented qualification discussion", "supporting records and owner sign-off are not yet available"],
    "Urgent review": ["potential product quality impact, implementation has already started", "unresolved critical evidence gap with immediate production impact", "reported deviation and uncertain affected batches, escalate for human review", "a possible safety or quality signal requires immediate expert assessment", "unverified change is in use and affected scope is unknown"],
}
CHECKLISTS = {
    "Manufacturing": ["Change description and affected process", "Engineering/validation assessment", "Manufacturing and quality reviewer sign-off", "Implementation and training plan"],
    "Quality Control": ["Method/specification comparison", "Validation or verification evidence", "Stability/release testing assessment", "QC and quality reviewer sign-off"],
    "Regulatory Affairs": ["Affected markets and product records", "Current vs proposed document comparison", "Regulatory owner assessment", "Approved document version and sign-off"],
    "Supply Chain": ["Supplier or logistics impact assessment", "Qualification and quality agreement evidence", "Material/transport specifications comparison", "Supply chain and quality reviewer sign-off"],
    "Quality Systems": ["Existing vs revised procedure", "Affected roles and records", "Training and access impact assessment", "Quality system owner sign-off"],
    "Manual triage": ["Document the change scope", "Identify affected owner(s)", "Request evidence and human assessment"],
}

def dataset() -> list[dict]:
    rng = random.Random(42)
    rows = []
    prefixes = ["Proposed change:", "Change request:", "Impact assessment for", "Review requested:", "Planned update:"]
    # All generated data is fictional. Hold out entire scenario groups.
    for area, scenarios in AREAS.items():
        for i, scenario in enumerate(scenarios):
            for priority, phrases in PRIORITIES.items():
                for j, phrase in enumerate(phrases):
                    rows.append({"text": f"{rng.choice(prefixes)} {scenario}. {phrase}.", "area": area,
                                 "priority": priority, "scenario_group": f"{area}-{i}", "priority_group": f"{priority}-{j}"})
    rng.shuffle(rows)
    return rows

def train() -> dict:
    rows = dataset()
    texts = [r["text"] for r in rows]
    groups = [r["scenario_group"] for r in rows]
    # Stratified by area at scenario level: deterministic held-out scenarios.
    holdout = {f"{area}-{i}" for area in AREAS for i in (2, 7, 10)}
    priority_holdout = {f"{priority}-3" for priority in PRIORITIES}
    tr = [i for i, g in enumerate(groups) if g not in holdout and rows[i]["priority_group"] not in priority_holdout]
    te = [i for i, g in enumerate(groups) if g in holdout and rows[i]["priority_group"] in priority_holdout]
    assert not ({groups[i] for i in tr} & {groups[i] for i in te})
    assert not ({rows[i]["priority_group"] for i in tr} & {rows[i]["priority_group"] for i in te})
    result = {"version": VERSION, "source": "synthetic fictional templates", "samples": len(rows),
              "train_samples": len(tr), "test_samples": len(te), "held_out_scenarios": len(holdout), "held_out_priority_templates": len(priority_holdout),
              "unused_mixed_partitions": len(rows)-len(tr)-len(te), "models": {}}
    models = {}
    for target in ("area", "priority"):
        # All text transforms are fitted on the training partition only.
        model = make_pipeline(FeatureUnion([("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)), ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=2))]),
                              LogisticRegression(max_iter=1000, C=5.0, random_state=42))
        model.fit([texts[i] for i in tr], [rows[i][target] for i in tr])
        y = [rows[i][target] for i in te]
        pred = model.predict([texts[i] for i in te])
        classes = list(model.classes_)
        result["models"][target] = {
            "macro_f1": float(f1_score(y, pred, average="macro")),
            "classes": classes, "confusion_matrix": confusion_matrix(y, pred, labels=classes).tolist(),
            "per_class": classification_report(y, pred, output_dict=True, zero_division=0),
        }
        models[target] = model
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    joblib.dump({"version": VERSION, "models": models}, ARTIFACTS / "models.joblib", compress=3)
    (ARTIFACTS / "metrics.json").write_text(json.dumps(result, indent=2))
    return result

class Predictor:
    def __init__(self):
        # Only load artifacts generated by our own training pipeline.
        bundle = joblib.load(ARTIFACTS / "models.joblib")
        self.version = bundle["version"]
        self.models = bundle["models"]

    def predict(self, text: str) -> dict:
        result = {}
        for target, model in self.models.items():
            prob = model.predict_proba([text])[0]
            ranked = sorted(zip(model.classes_, prob), key=lambda p: p[1], reverse=True)
            label, score = ranked[0]
            result[target] = {"suggestion": str(label), "confidence": round(float(score), 3),
                              "alternatives": [{"label": str(k), "score": round(float(v), 3)} for k, v in ranked[1:3]]}
        a = result["area"]
        p = result["priority"]
        # Conservative abstention. Models are not calibrated for real-world decisions.
        area = a["suggestion"] if a["confidence"] >= .50 else "Manual triage"
        priority = p["suggestion"] if p["confidence"] >= .60 else "Manual review"
        return {"area": area, "priority": priority, "area_model": a, "priority_model": p,
                "checklist": CHECKLISTS[area], "model_version": self.version,
                "requires_human_review": True, "abstained": area == "Manual triage" or priority == "Manual review"}

def cache_key(text: str, version: str) -> str:
    return f"pharmachange:prediction:{version}:" + hashlib.sha256(" ".join(text.split()).casefold().encode()).hexdigest()

if __name__ == "__main__":
    report = train()
    print(json.dumps({k: v["macro_f1"] for k, v in report["models"].items()}, indent=2))
