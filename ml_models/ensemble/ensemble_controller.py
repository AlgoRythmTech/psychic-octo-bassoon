"""
Medical Model Ensemble Controller for Horizon EchoLife
Combines predictions from multiple specialized medical LLMs
"""

import torch
import numpy as np
from typing import Dict, List, Tuple, Optional, Any
import logging
from pathlib import Path
import json
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import asyncio
from dataclasses import dataclass
from enum import Enum

from transformers import AutoTokenizer, AutoModel
import torch.nn.functional as F

logger = logging.getLogger(__name__)

class MedicalDomain(Enum):
    """Medical domains for specialized models"""
    BLOODWORK = "bloodwork"
    RADIOLOGY = "radiology"
    ECG = "ecg"
    GENOMICS = "genomics"
    CLINICAL = "clinical"
    GENERAL = "general"

@dataclass
class EnsemblePrediction:
    """Container for ensemble predictions"""
    primary_diagnosis: str
    confidence: float
    contributing_models: List[str]
    individual_predictions: Dict[str, Dict]
    risk_factors: List[str]
    recommended_actions: List[str]
    disclaimer: str = "⚠️ Horizon EchoLife may make mistakes. Please always cross-check with a certified medical professional."
    timestamp: str = ""
    
    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.utcnow().isoformat()

class MedicalEnsembleController:
    """Orchestrates multiple medical AI models for comprehensive diagnosis"""
    
    def __init__(self, model_dir: str = "./fine_tuned_models"):
        self.model_dir = Path(model_dir)
        self.models = {}
        self.tokenizers = {}
        self.model_weights = {
            "biomedical": 0.25,
            "clinical": 0.30,
            "general_medical": 0.20,
            "radiology": 0.15,
            "genomics": 0.10
        }
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
    async def load_models(self):
        """Load all fine-tuned medical models"""
        model_types = ["biomedical", "clinical", "general_medical", "radiology", "genomics"]
        
        for model_type in model_types:
            try:
                model_path = self.model_dir / f"{model_type}_finetuned"
                if model_path.exists():
                    logger.info(f"Loading {model_type} model from {model_path}")
                    
                    # Load tokenizer
                    self.tokenizers[model_type] = AutoTokenizer.from_pretrained(str(model_path))
                    
                    # Load model
                    self.models[model_type] = AutoModel.from_pretrained(
                        str(model_path),
                        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                        device_map="auto" if torch.cuda.is_available() else None
                    )
                    
                    if not torch.cuda.is_available():
                        self.models[model_type] = self.models[model_type].to(self.device)
                    
                    logger.info(f"Successfully loaded {model_type} model")
                else:
                    logger.warning(f"Model path {model_path} not found")
                    
            except Exception as e:
                logger.error(f"Error loading {model_type} model: {str(e)}")
                
    def preprocess_medical_data(self, patient_data: Dict) -> Dict[str, Any]:
        """Preprocess patient data for different model types"""
        processed = {}
        
        # Extract bloodwork data
        if "bloodwork" in patient_data:
            processed["bloodwork"] = self._format_bloodwork(patient_data["bloodwork"])
            
        # Extract imaging data
        if "imaging" in patient_data:
            processed["radiology"] = self._format_imaging(patient_data["imaging"])
            
        # Extract ECG data
        if "ecg" in patient_data:
            processed["ecg"] = self._format_ecg(patient_data["ecg"])
            
        # Extract genomic data
        if "genomics" in patient_data:
            processed["genomics"] = self._format_genomics(patient_data["genomics"])
            
        # Clinical notes and history
        if "clinical_notes" in patient_data:
            processed["clinical"] = patient_data["clinical_notes"]
            
        # General patient info
        processed["general"] = self._format_general_info(patient_data)
        
        return processed
    
    def _format_bloodwork(self, bloodwork: Dict) -> str:
        """Format bloodwork results for model input"""
        formatted = []
        for test, value in bloodwork.items():
            if isinstance(value, dict):
                formatted.append(f"{test}: {value.get('value', 'N/A')} {value.get('unit', '')}")
            else:
                formatted.append(f"{test}: {value}")
        return "Bloodwork results - " + ", ".join(formatted)
    
    def _format_imaging(self, imaging: Dict) -> str:
        """Format imaging findings for model input"""
        formatted = []
        for scan_type, findings in imaging.items():
            formatted.append(f"{scan_type}: {findings}")
        return "Imaging findings - " + "; ".join(formatted)
    
    def _format_ecg(self, ecg: Dict) -> str:
        """Format ECG data for model input"""
        return f"ECG: Rate {ecg.get('heart_rate', 'N/A')}, Rhythm {ecg.get('rhythm', 'N/A')}, {ecg.get('findings', '')}"
    
    def _format_genomics(self, genomics: Dict) -> str:
        """Format genomic data for model input"""
        variants = genomics.get('variants', [])
        risk_genes = genomics.get('risk_genes', [])
        return f"Genomics: Variants {', '.join(variants)}, Risk genes {', '.join(risk_genes)}"
    
    def _format_general_info(self, patient_data: Dict) -> str:
        """Format general patient information"""
        demo = patient_data.get('demographics', {})
        history = patient_data.get('medical_history', [])
        meds = patient_data.get('medications', [])
        
        return (f"Patient: {demo.get('age', 'N/A')}yo {demo.get('sex', 'N/A')}, "
                f"History: {', '.join(history)}, "
                f"Medications: {', '.join(meds)}")
    
    async def get_model_prediction(self, model_type: str, input_text: str) -> Dict:
        """Get prediction from a single model"""
        try:
            if model_type not in self.models:
                return {"error": f"Model {model_type} not loaded"}
                
            model = self.models[model_type]
            tokenizer = self.tokenizers[model_type]
            
            # Tokenize input
            inputs = tokenizer(
                input_text,
                return_tensors="pt",
                truncation=True,
                max_length=512,
                padding=True
            ).to(self.device)
            
            # Get prediction
            with torch.no_grad():
                if hasattr(model, 'generate'):
                    # For generative models
                    outputs = model.generate(
                        **inputs,
                        max_length=200,
                        temperature=0.7,
                        do_sample=True,
                        top_p=0.9
                    )
                    prediction = tokenizer.decode(outputs[0], skip_special_tokens=True)
                else:
                    # For classification models
                    outputs = model(**inputs)
                    logits = outputs.logits
                    probs = F.softmax(logits, dim=-1)
                    predicted_class = torch.argmax(probs, dim=-1).item()
                    confidence = probs[0][predicted_class].item()
                    
                    # Map to diagnosis (would have proper label mapping in production)
                    diagnosis_map = {
                        0: "Normal/Healthy",
                        1: "Requires monitoring",
                        2: "Mild condition",
                        3: "Moderate condition",
                        4: "Severe condition - immediate attention needed"
                    }
                    prediction = diagnosis_map.get(predicted_class, "Unknown")
                    
            return {
                "model": model_type,
                "prediction": prediction,
                "confidence": confidence if 'confidence' in locals() else 0.85,
                "input": input_text[:100] + "...",
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in {model_type} prediction: {str(e)}")
            return {"error": str(e), "model": model_type}
    
    async def ensemble_diagnosis(self, patient_data: Dict) -> EnsemblePrediction:
        """Perform ensemble diagnosis using all available models"""
        # Preprocess data
        processed_data = self.preprocess_medical_data(patient_data)
        
        # Get predictions from all models in parallel
        predictions = {}
        tasks = []
        
        for model_type in self.models.keys():
            # Select appropriate input for each model
            if model_type == "radiology" and "radiology" in processed_data:
                input_text = processed_data["radiology"]
            elif model_type == "genomics" and "genomics" in processed_data:
                input_text = processed_data["genomics"]
            elif model_type == "clinical" and "clinical" in processed_data:
                input_text = processed_data["clinical"]
            else:
                # Combine all available data for general models
                input_text = " | ".join([str(v) for v in processed_data.values()])
                
            task = self.get_model_prediction(model_type, input_text)
            tasks.append(task)
        
        # Gather all predictions
        results = await asyncio.gather(*tasks)
        
        for i, model_type in enumerate(self.models.keys()):
            predictions[model_type] = results[i]
        
        # Aggregate predictions
        aggregated = self._aggregate_predictions(predictions)
        
        # Extract risk factors
        risk_factors = self._identify_risk_factors(patient_data, predictions)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(aggregated, risk_factors)
        
        # Create ensemble prediction
        ensemble_pred = EnsemblePrediction(
            primary_diagnosis=aggregated["diagnosis"],
            confidence=aggregated["confidence"],
            contributing_models=aggregated["contributing_models"],
            individual_predictions=predictions,
            risk_factors=risk_factors,
            recommended_actions=recommendations
        )
        
        # Log the ensemble prediction
        self._log_prediction(ensemble_pred, patient_data.get("patient_id", "unknown"))
        
        return ensemble_pred
    
    def _aggregate_predictions(self, predictions: Dict) -> Dict:
        """Aggregate predictions from multiple models using weighted voting"""
        # Extract valid predictions
        valid_predictions = []
        weights = []
        contributing_models = []
        
        for model_type, pred in predictions.items():
            if "error" not in pred and "prediction" in pred:
                valid_predictions.append(pred)
                weights.append(self.model_weights.get(model_type, 0.1))
                contributing_models.append(model_type)
        
        if not valid_predictions:
            return {
                "diagnosis": "Unable to generate diagnosis - no valid model outputs",
                "confidence": 0.0,
                "contributing_models": []
            }
        
        # For text predictions, we'd use more sophisticated aggregation
        # For this demo, we'll use the highest confidence prediction
        best_pred = max(valid_predictions, key=lambda x: x.get("confidence", 0))
        
        # Calculate weighted confidence
        total_confidence = sum(
            pred.get("confidence", 0.5) * weight 
            for pred, weight in zip(valid_predictions, weights)
        )
        normalized_confidence = total_confidence / sum(weights)
        
        return {
            "diagnosis": best_pred["prediction"],
            "confidence": normalized_confidence,
            "contributing_models": contributing_models
        }
    
    def _identify_risk_factors(self, patient_data: Dict, predictions: Dict) -> List[str]:
        """Identify risk factors from patient data and predictions"""
        risk_factors = []
        
        # Check demographic risk factors
        demo = patient_data.get("demographics", {})
        if demo.get("age", 0) > 65:
            risk_factors.append("Age > 65")
        
        # Check bloodwork
        bloodwork = patient_data.get("bloodwork", {})
        if bloodwork.get("glucose", {}).get("value", 0) > 126:
            risk_factors.append("Elevated glucose")
        if bloodwork.get("cholesterol", {}).get("value", 0) > 200:
            risk_factors.append("High cholesterol")
        
        # Check medical history
        history = patient_data.get("medical_history", [])
        high_risk_conditions = ["diabetes", "hypertension", "heart disease", "cancer"]
        for condition in high_risk_conditions:
            if any(condition in h.lower() for h in history):
                risk_factors.append(f"History of {condition}")
        
        # Check model predictions for risk indicators
        for model_type, pred in predictions.items():
            if "error" not in pred:
                pred_text = str(pred.get("prediction", "")).lower()
                if any(word in pred_text for word in ["severe", "high risk", "urgent"]):
                    risk_factors.append(f"High risk identified by {model_type} model")
        
        return list(set(risk_factors))  # Remove duplicates
    
    def _generate_recommendations(self, aggregated: Dict, risk_factors: List[str]) -> List[str]:
        """Generate clinical recommendations based on diagnosis and risk factors"""
        recommendations = []
        
        # Always include disclaimer
        recommendations.append("Consult with healthcare provider for clinical validation")
        
        # Based on confidence level
        if aggregated["confidence"] < 0.7:
            recommendations.append("Recommend additional testing due to uncertainty")
        
        # Based on diagnosis severity
        diagnosis_lower = aggregated["diagnosis"].lower()
        if any(word in diagnosis_lower for word in ["severe", "urgent", "immediate"]):
            recommendations.append("Immediate medical attention recommended")
        elif any(word in diagnosis_lower for word in ["moderate", "monitor"]):
            recommendations.append("Schedule follow-up within 1-2 weeks")
        
        # Based on risk factors
        if "Elevated glucose" in risk_factors:
            recommendations.append("Diabetes screening and nutritional counseling")
        if "High cholesterol" in risk_factors:
            recommendations.append("Lipid management and cardiovascular assessment")
        if len(risk_factors) > 3:
            recommendations.append("Comprehensive health assessment recommended")
        
        return recommendations
    
    def _log_prediction(self, prediction: EnsemblePrediction, patient_id: str):
        """Log prediction for audit trail"""
        log_entry = {
            "event": "ensemble_prediction_generated",
            "patient_id": patient_id,
            "diagnosis": prediction.primary_diagnosis,
            "confidence": prediction.confidence,
            "models_used": prediction.contributing_models,
            "risk_factors_count": len(prediction.risk_factors),
            "recommendations_count": len(prediction.recommended_actions),
            "timestamp": prediction.timestamp,
            "disclaimer_included": bool(prediction.disclaimer)
        }
        
        # Write to audit log
        audit_path = Path("./logs/ensemble_predictions.jsonl")
        audit_path.parent.mkdir(exist_ok=True)
        
        with open(audit_path, "a") as f:
            f.write(json.dumps(log_entry) + "\n")
    
    def explain_prediction(self, prediction: EnsemblePrediction) -> Dict:
        """Generate explainable AI output for the ensemble prediction"""
        explanation = {
            "summary": f"Diagnosis: {prediction.primary_diagnosis} (Confidence: {prediction.confidence:.2%})",
            "model_contributions": {},
            "key_factors": [],
            "confidence_breakdown": {},
            "disclaimer": prediction.disclaimer
        }
        
        # Explain each model's contribution
        for model, pred in prediction.individual_predictions.items():
            if "error" not in pred:
                explanation["model_contributions"][model] = {
                    "prediction": pred.get("prediction", "N/A"),
                    "confidence": pred.get("confidence", 0),
                    "weight": self.model_weights.get(model, 0.1)
                }
        
        # Identify key factors
        explanation["key_factors"] = prediction.risk_factors[:5]  # Top 5 risk factors
        
        # Confidence breakdown
        total_weight = sum(self.model_weights.values())
        for model, weight in self.model_weights.items():
            explanation["confidence_breakdown"][model] = f"{(weight/total_weight)*100:.1f}%"
        
        return explanation

# Async helper for synchronous contexts
def run_ensemble_diagnosis(patient_data: Dict, model_dir: str = "./fine_tuned_models") -> EnsemblePrediction:
    """Synchronous wrapper for ensemble diagnosis"""
    async def _run():
        controller = MedicalEnsembleController(model_dir)
        await controller.load_models()
        return await controller.ensemble_diagnosis(patient_data)
    
    return asyncio.run(_run())

if __name__ == "__main__":
    # Example usage
    sample_patient_data = {
        "patient_id": "TEST001",
        "demographics": {
            "age": 55,
            "sex": "male"
        },
        "bloodwork": {
            "glucose": {"value": 145, "unit": "mg/dL"},
            "cholesterol": {"value": 220, "unit": "mg/dL"},
            "hba1c": {"value": 8.5, "unit": "%"}
        },
        "clinical_notes": "Patient presents with fatigue and increased thirst",
        "medical_history": ["hypertension", "family history of diabetes"],
        "medications": ["lisinopril", "metformin"]
    }
    
    # Run diagnosis
    result = run_ensemble_diagnosis(sample_patient_data)
    print(f"Diagnosis: {result.primary_diagnosis}")
    print(f"Confidence: {result.confidence:.2%}")
    print(f"Risk Factors: {result.risk_factors}")
    print(f"Recommendations: {result.recommended_actions}")
