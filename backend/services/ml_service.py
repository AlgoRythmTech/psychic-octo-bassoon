"""
ML Service for Horizon EchoLife
Integrates diagnostic, predictive, and simulation models
"""

import torch
import asyncio
from typing import Dict, List, Optional, Any
import logging
from pathlib import Path
import json
from datetime import datetime
from transformers import (
    AutoTokenizer, 
    AutoModelForCausalLM,
    BioGptTokenizer,
    BioGptForCausalLM,
    pipeline
)
import numpy as np

logger = logging.getLogger(__name__)

class MLService:
    """Main ML service orchestrating all models"""
    
    def __init__(self):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.models = {}
        self.tokenizers = {}
        self.pipelines = {}
        self.model_configs = {
            "clinical_bert": {
                "model_name": "emilyalsentzer/Bio_ClinicalBERT",
                "task": "text-classification",
                "description": "Clinical notes analysis"
            },
            "biomedical_gpt": {
                "model_name": "microsoft/biogpt",
                "task": "text-generation",
                "description": "Medical text generation and analysis"
            },
            "medical_llama": {
                "model_name": "medalpaca/medalpaca-7b",
                "task": "text-generation",
                "description": "Medical Q&A and diagnosis"
            },
            "pubmed_bert": {
                "model_name": "microsoft/BiomedNLP-PubMedBERT-base-uncased-abstract",
                "task": "text-classification",
                "description": "Medical literature analysis"
            },
            "clinical_longformer": {
                "model_name": "yikuan8/Clinical-Longformer",
                "task": "text-classification",
                "description": "Long clinical document analysis"
            }
        }
        
    async def initialize_models(self):
        """Initialize all medical AI models"""
        logger.info("Initializing Horizon EchoLife ML models...")
        
        # Load each model
        for model_key, config in self.model_configs.items():
            try:
                await self._load_model(model_key, config)
            except Exception as e:
                logger.error(f"Error loading {model_key}: {str(e)}")
                # Continue loading other models
                
        logger.info("ML models initialization complete")
        
    async def _load_model(self, model_key: str, config: Dict):
        """Load a specific model"""
        logger.info(f"Loading {model_key}: {config['description']}")
        
        model_name = config["model_name"]
        
        # Special handling for different model types
        if model_key == "biomedical_gpt":
            # BioGPT requires special tokenizer
            self.tokenizers[model_key] = BioGptTokenizer.from_pretrained(model_name)
            self.models[model_key] = BioGptForCausalLM.from_pretrained(
                model_name,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32
            )
        elif "llama" in model_key.lower():
            # For LLaMA-based models
            self.tokenizers[model_key] = AutoTokenizer.from_pretrained(
                model_name,
                use_fast=True,
                trust_remote_code=True
            )
            self.models[model_key] = AutoModelForCausalLM.from_pretrained(
                model_name,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                device_map="auto" if torch.cuda.is_available() else None,
                trust_remote_code=True
            )
        else:
            # Standard transformers loading
            self.pipelines[model_key] = pipeline(
                config["task"],
                model=model_name,
                device=0 if torch.cuda.is_available() else -1
            )
            
        logger.info(f"Successfully loaded {model_key}")
        
    async def diagnose(self, patient_data: Dict) -> Dict:
        """Perform comprehensive diagnosis using ensemble of models"""
        logger.info(f"Performing diagnosis for patient {patient_data.get('patient_id', 'unknown')}")
        
        # Prepare input text
        input_text = self._prepare_diagnosis_input(patient_data)
        
        # Get predictions from multiple models
        predictions = {}
        
        # Clinical BERT for classification
        if "clinical_bert" in self.pipelines:
            try:
                bert_result = self.pipelines["clinical_bert"](input_text)
                predictions["clinical_bert"] = bert_result
            except Exception as e:
                logger.error(f"Clinical BERT error: {str(e)}")
        
        # BioGPT for detailed analysis
        if "biomedical_gpt" in self.models:
            try:
                gpt_result = await self._generate_biomedical_analysis(input_text)
                predictions["biomedical_gpt"] = gpt_result
            except Exception as e:
                logger.error(f"BioGPT error: {str(e)}")
        
        # Aggregate results
        diagnosis = self._aggregate_diagnoses(predictions)
        
        # Add mandatory disclaimer
        diagnosis["disclaimer"] = (
            "⚠️ Horizon EchoLife may make mistakes. Please always cross-check "
            "with a certified medical professional. This AI diagnosis is meant "
            "to enhance the efficiency of medical professionals, not to replace them."
        )
        
        # Log diagnosis
        self._log_diagnosis(patient_data.get("patient_id", "unknown"), diagnosis)
        
        return diagnosis
        
    async def _generate_biomedical_analysis(self, input_text: str) -> Dict:
        """Generate detailed analysis using BioGPT"""
        model = self.models["biomedical_gpt"]
        tokenizer = self.tokenizers["biomedical_gpt"]
        
        # Prepare prompt
        prompt = f"Clinical analysis of patient presenting with: {input_text}\n\nDiagnosis:"
        
        # Tokenize
        inputs = tokenizer(
            prompt,
            return_tensors="pt",
            max_length=512,
            truncation=True
        ).to(model.device)
        
        # Generate
        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_length=200,
                num_beams=5,
                temperature=0.7,
                do_sample=True,
                top_p=0.9
            )
        
        # Decode
        generated_text = tokenizer.decode(outputs[0], skip_special_tokens=True)
        
        return {
            "analysis": generated_text,
            "confidence": 0.85,  # Would calculate actual confidence
            "model": "biomedical_gpt"
        }
        
    def _prepare_diagnosis_input(self, patient_data: Dict) -> str:
        """Prepare patient data as text input for models"""
        parts = []
        
        # Demographics
        demo = patient_data.get("demographics", {})
        parts.append(f"Patient: {demo.get('age', 'N/A')} year old {demo.get('sex', 'N/A')}")
        
        # Chief complaint
        if "chief_complaint" in patient_data:
            parts.append(f"Chief complaint: {patient_data['chief_complaint']}")
        
        # Vitals
        if "vitals" in patient_data:
            vitals = patient_data["vitals"]
            vitals_str = ", ".join([f"{k}: {v}" for k, v in vitals.items()])
            parts.append(f"Vitals: {vitals_str}")
        
        # Lab results
        if "lab_results" in patient_data:
            labs = patient_data["lab_results"]
            lab_str = ", ".join([f"{k}: {v}" for k, v in labs.items()])
            parts.append(f"Lab results: {lab_str}")
        
        # Medical history
        if "medical_history" in patient_data:
            parts.append(f"Medical history: {', '.join(patient_data['medical_history'])}")
        
        # Medications
        if "medications" in patient_data:
            parts.append(f"Current medications: {', '.join(patient_data['medications'])}")
        
        return " | ".join(parts)
        
    def _aggregate_diagnoses(self, predictions: Dict) -> Dict:
        """Aggregate predictions from multiple models"""
        if not predictions:
            return {
                "primary_diagnosis": "Unable to generate diagnosis",
                "confidence": 0.0,
                "differential_diagnoses": [],
                "recommended_tests": ["Complete blood count", "Basic metabolic panel"],
                "urgency": "routine"
            }
        
        # Extract diagnoses from each model
        all_diagnoses = []
        
        for model_name, result in predictions.items():
            if isinstance(result, list) and len(result) > 0:
                # Classification result
                for item in result:
                    all_diagnoses.append({
                        "diagnosis": item.get("label", "Unknown"),
                        "confidence": item.get("score", 0.0),
                        "model": model_name
                    })
            elif isinstance(result, dict) and "analysis" in result:
                # Generation result
                all_diagnoses.append({
                    "diagnosis": result["analysis"],
                    "confidence": result.get("confidence", 0.0),
                    "model": model_name
                })
        
        # Sort by confidence
        all_diagnoses.sort(key=lambda x: x["confidence"], reverse=True)
        
        # Extract primary and differential diagnoses
        primary = all_diagnoses[0] if all_diagnoses else {"diagnosis": "Inconclusive", "confidence": 0.0}
        differential = [d["diagnosis"] for d in all_diagnoses[1:4]]  # Top 3 alternatives
        
        # Determine urgency based on keywords
        urgency = self._determine_urgency(primary["diagnosis"])
        
        # Recommend tests based on diagnosis
        recommended_tests = self._recommend_tests(primary["diagnosis"], differential)
        
        return {
            "primary_diagnosis": primary["diagnosis"],
            "confidence": primary["confidence"],
            "differential_diagnoses": differential,
            "recommended_tests": recommended_tests,
            "urgency": urgency,
            "model_consensus": len(set(d["model"] for d in all_diagnoses)),
            "timestamp": datetime.utcnow().isoformat()
        }
        
    def _determine_urgency(self, diagnosis: str) -> str:
        """Determine urgency level based on diagnosis"""
        diagnosis_lower = diagnosis.lower()
        
        # Critical conditions
        critical_keywords = ["myocardial infarction", "stroke", "sepsis", "anaphylaxis", 
                           "pulmonary embolism", "cardiac arrest", "respiratory failure"]
        if any(keyword in diagnosis_lower for keyword in critical_keywords):
            return "critical"
        
        # Urgent conditions
        urgent_keywords = ["pneumonia", "acute", "severe", "unstable", "bleeding", 
                          "fracture", "infection", "chest pain"]
        if any(keyword in diagnosis_lower for keyword in urgent_keywords):
            return "urgent"
        
        # Semi-urgent
        semi_urgent_keywords = ["moderate", "concerning", "abnormal", "elevated risk"]
        if any(keyword in diagnosis_lower for keyword in semi_urgent_keywords):
            return "semi-urgent"
        
        return "routine"
        
    def _recommend_tests(self, primary_diagnosis: str, differential: List[str]) -> List[str]:
        """Recommend diagnostic tests based on diagnosis"""
        tests = []
        
        all_diagnoses = [primary_diagnosis] + differential
        diagnosis_text = " ".join(all_diagnoses).lower()
        
        # Cardiac conditions
        if any(term in diagnosis_text for term in ["cardiac", "heart", "myocardial", "angina"]):
            tests.extend(["ECG", "Troponin", "Echocardiogram", "Cardiac enzymes"])
        
        # Respiratory conditions
        if any(term in diagnosis_text for term in ["pneumonia", "respiratory", "lung", "asthma"]):
            tests.extend(["Chest X-ray", "Arterial blood gas", "Sputum culture"])
        
        # Infectious conditions
        if any(term in diagnosis_text for term in ["infection", "sepsis", "fever"]):
            tests.extend(["Blood cultures", "Complete blood count", "CRP", "Procalcitonin"])
        
        # Metabolic conditions
        if any(term in diagnosis_text for term in ["diabetes", "metabolic", "thyroid"]):
            tests.extend(["Glucose", "HbA1c", "Thyroid function tests", "Lipid panel"])
        
        # Neurological conditions
        if any(term in diagnosis_text for term in ["stroke", "neurological", "headache", "seizure"]):
            tests.extend(["CT head", "MRI brain", "EEG"])
        
        # Default tests if none specific
        if not tests:
            tests = ["Complete blood count", "Basic metabolic panel", "Urinalysis"]
        
        # Remove duplicates and limit to top 5
        return list(dict.fromkeys(tests))[:5]
        
    def _log_diagnosis(self, patient_id: str, diagnosis: Dict):
        """Log diagnosis for audit trail"""
        log_entry = {
            "event": "diagnosis_generated",
            "patient_id": patient_id,
            "primary_diagnosis": diagnosis["primary_diagnosis"],
            "confidence": diagnosis["confidence"],
            "urgency": diagnosis["urgency"],
            "timestamp": diagnosis["timestamp"],
            "disclaimer_included": "disclaimer" in diagnosis
        }
        
        # Create logs directory
        log_dir = Path("./logs")
        log_dir.mkdir(exist_ok=True)
        
        # Write to audit log
        with open(log_dir / "diagnoses.jsonl", "a") as f:
            f.write(json.dumps(log_entry) + "\n")
            
    async def predict_health_trajectory(self, patient_data: Dict) -> Dict:
        """Predict future health trajectory"""
        # This would integrate with the health forecaster
        from ml_models.predictive.health_forecaster import HealthForecaster
        
        forecaster = HealthForecaster()
        prediction = forecaster.forecast_health_states(
            patient_data,
            time_horizon_days=365,
            num_simulations=50
        )
        
        return {
            "predictions": prediction.predictions,
            "risk_scores": prediction.risk_scores,
            "recommendations": prediction.recommendations,
            "confidence_intervals": prediction.confidence_intervals,
            "disclaimer": prediction.disclaimer
        }
        
    async def simulate_intervention(self, patient_data: Dict, intervention: Dict) -> Dict:
        """Simulate the effect of a medical intervention"""
        logger.info(f"Simulating intervention: {intervention.get('type', 'unknown')}")
        
        # Monte Carlo simulation for intervention outcomes
        simulations = []
        num_simulations = 100
        
        for _ in range(num_simulations):
            # Simulate intervention effect
            outcome = self._simulate_single_intervention(patient_data, intervention)
            simulations.append(outcome)
        
        # Aggregate results
        aggregated = self._aggregate_simulation_results(simulations)
        
        # Add disclaimer
        aggregated["disclaimer"] = (
            "⚠️ Simulation results are probabilistic estimates. "
            "Actual outcomes may vary. Consult healthcare professionals "
            "before making treatment decisions."
        )
        
        return aggregated
        
    def _simulate_single_intervention(self, patient_data: Dict, intervention: Dict) -> Dict:
        """Simulate a single intervention outcome"""
        # Extract baseline values
        baseline = patient_data.get("current_measurements", {})
        
        # Define intervention effects (simplified model)
        intervention_effects = {
            "medication": {
                "metformin": {"glucose": -20, "hba1c": -0.5, "weight": -2},
                "statin": {"cholesterol_total": -50, "ldl": -40, "hdl": 5},
                "ace_inhibitor": {"systolic_bp": -10, "diastolic_bp": -5}
            },
            "lifestyle": {
                "diet": {"weight": -5, "glucose": -10, "cholesterol_total": -20},
                "exercise": {"weight": -3, "glucose": -15, "systolic_bp": -5},
                "smoking_cessation": {"cardiovascular_risk": -0.1, "lung_function": 10}
            },
            "procedure": {
                "angioplasty": {"cardiovascular_risk": -0.3, "chest_pain": -80},
                "bariatric_surgery": {"weight": -30, "glucose": -40, "hba1c": -1.5}
            }
        }
        
        # Apply intervention effects
        intervention_type = intervention.get("type", "medication")
        intervention_name = intervention.get("name", "")
        
        effects = intervention_effects.get(intervention_type, {}).get(intervention_name, {})
        
        # Create outcome with randomness
        outcome = baseline.copy()
        for metric, effect in effects.items():
            if metric in outcome:
                # Add random variation (±20% of effect)
                variation = effect * np.random.uniform(-0.2, 0.2)
                outcome[metric] = outcome[metric] + effect + variation
            else:
                outcome[metric] = effect
        
        # Add success probability
        outcome["success_probability"] = np.random.uniform(0.7, 0.95)
        outcome["time_to_effect_days"] = int(np.random.uniform(30, 180))
        
        return outcome
        
    def _aggregate_simulation_results(self, simulations: List[Dict]) -> Dict:
        """Aggregate Monte Carlo simulation results"""
        if not simulations:
            return {"error": "No simulation results"}
        
        # Calculate statistics for each metric
        metrics = {}
        success_probs = []
        time_to_effects = []
        
        for sim in simulations:
            success_probs.append(sim.get("success_probability", 0))
            time_to_effects.append(sim.get("time_to_effect_days", 0))
            
            for key, value in sim.items():
                if key not in ["success_probability", "time_to_effect_days"] and isinstance(value, (int, float)):
                    if key not in metrics:
                        metrics[key] = []
                    metrics[key].append(value)
        
        # Calculate aggregated statistics
        aggregated = {
            "expected_outcomes": {},
            "confidence_intervals": {},
            "success_probability": {
                "mean": np.mean(success_probs),
                "ci_95": (np.percentile(success_probs, 2.5), np.percentile(success_probs, 97.5))
            },
            "time_to_effect": {
                "mean_days": np.mean(time_to_effects),
                "ci_95": (np.percentile(time_to_effects, 2.5), np.percentile(time_to_effects, 97.5))
            }
        }
        
        # Calculate per-metric statistics
        for metric, values in metrics.items():
            aggregated["expected_outcomes"][metric] = {
                "mean_change": np.mean(values),
                "std_dev": np.std(values)
            }
            aggregated["confidence_intervals"][metric] = {
                "ci_95": (np.percentile(values, 2.5), np.percentile(values, 97.5))
            }
        
        return aggregated
        
    async def cleanup(self):
        """Cleanup resources"""
        logger.info("Cleaning up ML resources")
        
        # Clear GPU memory if using CUDA
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        # Clear model references
        self.models.clear()
        self.tokenizers.clear()
        self.pipelines.clear()
        
        logger.info("ML cleanup complete")

# Example usage for testing
if __name__ == "__main__":
    async def test_ml_service():
        service = MLService()
        await service.initialize_models()
        
        # Test diagnosis
        patient_data = {
            "patient_id": "TEST003",
            "demographics": {"age": 45, "sex": "female"},
            "chief_complaint": "chest pain and shortness of breath",
            "vitals": {
                "blood_pressure": "140/90",
                "heart_rate": 95,
                "temperature": 37.2,
                "oxygen_saturation": 94
            },
            "lab_results": {
                "troponin": 0.08,
                "d_dimer": 600,
                "wbc": 11000
            },
            "medical_history": ["hypertension", "obesity"],
            "medications": ["lisinopril"]
        }
        
        diagnosis = await service.diagnose(patient_data)
        print("Diagnosis:", json.dumps(diagnosis, indent=2))
        
    asyncio.run(test_ml_service())
