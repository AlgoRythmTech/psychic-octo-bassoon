"""
Medical LLM Fine-tuning Module for Horizon EchoLife
Fine-tunes multiple open-source LLMs for medical diagnostics
"""

import torch
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    AutoModelForSequenceClassification,
    TrainingArguments,
    Trainer,
    DataCollatorForLanguageModeling,
    BitsAndBytesConfig
)
from peft import LoraConfig, get_peft_model, TaskType, prepare_model_for_kbit_training
from datasets import Dataset, load_dataset
import numpy as np
from typing import Dict, List, Tuple, Optional
import logging
import json
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

class MedicalLLMFineTuner:
    """Fine-tunes open-source LLMs for medical applications"""
    
    # Define the models we'll fine-tune
    BASE_MODELS = {
        "biomedical": "microsoft/BiomedNLP-PubMedBERT-base-uncased-abstract-fulltext",
        "clinical": "emilyalsentzer/Bio_ClinicalBERT",
        "general_medical": "medicalai/ClinicalBERT",
        "radiology": "StanfordAIMI/RadBERT",
        "genomics": "AIRI-Institute/gena-lm-bert-base-lastln-t2t"
    }
    
    def __init__(self, output_dir: str = "./fine_tuned_models"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        
    def prepare_medical_dataset(self, data_path: str, task_type: str) -> Dataset:
        """Prepare medical dataset for fine-tuning"""
        logger.info(f"Preparing dataset for {task_type} task")
        
        # Load medical training data
        if Path(data_path).exists():
            with open(data_path, 'r') as f:
                data = json.load(f)
        else:
            # Use synthetic data for demonstration
            data = self._generate_synthetic_medical_data(task_type)
        
        # Convert to HuggingFace dataset
        dataset = Dataset.from_dict(data)
        
        # Add medical disclaimer to all outputs
        def add_disclaimer(example):
            if 'output' in example:
                example['output'] += "\n\n⚠️ Disclaimer: Horizon EchoLife may make mistakes. Please always cross-check with a certified medical professional."
            return example
        
        dataset = dataset.map(add_disclaimer)
        
        return dataset
    
    def _generate_synthetic_medical_data(self, task_type: str) -> Dict:
        """Generate synthetic medical training data"""
        if task_type == "diagnosis":
            return {
                "input": [
                    "Patient presents with elevated HbA1c of 8.5%, fasting glucose 145 mg/dL, BMI 32",
                    "ECG shows ST elevation in leads II, III, aVF with reciprocal changes",
                    "MRI shows hyperintense T2 signal in white matter with periventricular distribution",
                    "Lab results: WBC 15k, neutrophils 85%, CRP elevated, procalcitonin positive",
                    "Genomic analysis reveals BRCA1 mutation with family history of breast cancer"
                ],
                "output": [
                    "Findings consistent with Type 2 Diabetes Mellitus. Recommend comprehensive metabolic panel and diabetic education.",
                    "Acute inferior wall myocardial infarction. Immediate cardiac catheterization indicated.",
                    "Multiple sclerosis with active demyelination. Consider high-dose corticosteroids.",
                    "Bacterial infection likely. Blood cultures and broad-spectrum antibiotics recommended.",
                    "High risk for hereditary breast/ovarian cancer. Genetic counseling and enhanced screening advised."
                ]
            }
        elif task_type == "risk_prediction":
            return {
                "input": [
                    "55yo male, smoker, HTN, cholesterol 250, family history CAD",
                    "45yo female, BMI 28, gestational diabetes history, sedentary lifestyle",
                    "70yo, previous stroke, AFib on warfarin, recent falls",
                    "35yo, BRCA2+, nulliparous, OCPs x 10 years",
                    "60yo, cirrhosis, varices, recent hepatic encephalopathy"
                ],
                "output": [
                    "10-year cardiovascular risk: HIGH (>20%). Aggressive risk factor modification needed.",
                    "5-year diabetes risk: MODERATE-HIGH (35%). Lifestyle intervention recommended.",
                    "1-year stroke recurrence risk: HIGH. Optimize anticoagulation and fall prevention.",
                    "Lifetime breast cancer risk: 69%. Discuss prophylactic measures.",
                    "6-month mortality risk: HIGH. Consider transplant evaluation."
                ]
            }
        else:
            return {"input": [], "output": []}
    
    def setup_lora_config(self, model_type: str) -> LoraConfig:
        """Configure LoRA for efficient fine-tuning"""
        task_type_map = {
            "biomedical": TaskType.SEQ_CLS,
            "clinical": TaskType.SEQ_CLS,
            "general_medical": TaskType.CAUSAL_LM,
            "radiology": TaskType.SEQ_CLS,
            "genomics": TaskType.SEQ_CLS
        }
        
        return LoraConfig(
            task_type=task_type_map.get(model_type, TaskType.SEQ_CLS),
            r=16,  # LoRA rank
            lora_alpha=32,
            lora_dropout=0.1,
            bias="none",
            target_modules=["query", "value", "key", "dense"] if "bert" in model_type.lower() else ["q_proj", "v_proj"],
        )
    
    def fine_tune_model(self, model_type: str, dataset: Dataset) -> Tuple[Any, Any]:
        """Fine-tune a specific medical model"""
        logger.info(f"Fine-tuning {model_type} model: {self.BASE_MODELS[model_type]}")
        
        # Load tokenizer and model
        tokenizer = AutoTokenizer.from_pretrained(self.BASE_MODELS[model_type])
        
        # Add padding token if needed
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        
        # Load model with quantization for efficiency
        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )
        
        if "causal" in model_type:
            model = AutoModelForCausalLM.from_pretrained(
                self.BASE_MODELS[model_type],
                quantization_config=bnb_config if torch.cuda.is_available() else None,
                device_map="auto" if torch.cuda.is_available() else None,
                trust_remote_code=True
            )
        else:
            model = AutoModelForSequenceClassification.from_pretrained(
                self.BASE_MODELS[model_type],
                num_labels=5,  # For multi-class medical classification
                quantization_config=bnb_config if torch.cuda.is_available() else None,
                device_map="auto" if torch.cuda.is_available() else None,
                trust_remote_code=True
            )
        
        # Prepare model for k-bit training
        if torch.cuda.is_available():
            model = prepare_model_for_kbit_training(model)
        
        # Apply LoRA
        lora_config = self.setup_lora_config(model_type)
        model = get_peft_model(model, lora_config)
        
        # Training arguments
        training_args = TrainingArguments(
            output_dir=str(self.output_dir / f"{model_type}_finetuned"),
            num_train_epochs=3,
            per_device_train_batch_size=4,
            per_device_eval_batch_size=4,
            warmup_steps=100,
            logging_steps=50,
            save_strategy="epoch",
            evaluation_strategy="epoch",
            save_total_limit=2,
            load_best_model_at_end=True,
            report_to="none",
            remove_unused_columns=False,
            fp16=torch.cuda.is_available(),
            gradient_checkpointing=True,
        )
        
        # Tokenize dataset
        def tokenize_function(examples):
            inputs = tokenizer(
                examples["input"],
                truncation=True,
                padding="max_length",
                max_length=512,
                return_tensors="pt"
            )
            
            if "output" in examples:
                targets = tokenizer(
                    examples["output"],
                    truncation=True,
                    padding="max_length",
                    max_length=512,
                    return_tensors="pt"
                )
                inputs["labels"] = targets["input_ids"]
            
            return inputs
        
        tokenized_dataset = dataset.map(tokenize_function, batched=True)
        
        # Data collator
        data_collator = DataCollatorForLanguageModeling(
            tokenizer=tokenizer,
            mlm=False,
        )
        
        # Trainer
        trainer = Trainer(
            model=model,
            args=training_args,
            train_dataset=tokenized_dataset,
            eval_dataset=tokenized_dataset,  # In production, use separate eval set
            tokenizer=tokenizer,
            data_collator=data_collator,
        )
        
        # Train
        logger.info(f"Starting training for {model_type}")
        trainer.train()
        
        # Save model
        model.save_pretrained(self.output_dir / f"{model_type}_finetuned")
        tokenizer.save_pretrained(self.output_dir / f"{model_type}_finetuned")
        
        # Log completion
        self._log_training_completion(model_type)
        
        return model, tokenizer
    
    def _log_training_completion(self, model_type: str):
        """Log training completion for audit trail"""
        log_entry = {
            "event": "model_fine_tuning_completed",
            "model_type": model_type,
            "base_model": self.BASE_MODELS[model_type],
            "output_path": str(self.output_dir / f"{model_type}_finetuned"),
            "timestamp": datetime.utcnow().isoformat(),
            "device": str(self.device)
        }
        
        with open(self.output_dir / "training_log.jsonl", "a") as f:
            f.write(json.dumps(log_entry) + "\n")
    
    def fine_tune_all_models(self, data_dir: str = "./medical_training_data"):
        """Fine-tune all medical models"""
        logger.info("Starting fine-tuning of all medical models")
        
        models = {}
        
        for model_type in self.BASE_MODELS.keys():
            try:
                # Prepare dataset for each model type
                dataset = self.prepare_medical_dataset(
                    f"{data_dir}/{model_type}_data.json",
                    "diagnosis" if "clinical" in model_type else "risk_prediction"
                )
                
                # Fine-tune model
                model, tokenizer = self.fine_tune_model(model_type, dataset)
                models[model_type] = {
                    "model": model,
                    "tokenizer": tokenizer,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
                logger.info(f"Successfully fine-tuned {model_type} model")
                
            except Exception as e:
                logger.error(f"Error fine-tuning {model_type}: {str(e)}")
                continue
        
        return models
    
    def validate_model(self, model, tokenizer, test_cases: List[Dict]) -> Dict:
        """Validate fine-tuned model with medical test cases"""
        results = []
        
        for test_case in test_cases:
            inputs = tokenizer(
                test_case["input"],
                return_tensors="pt",
                truncation=True,
                padding=True,
                max_length=512
            ).to(model.device)
            
            with torch.no_grad():
                outputs = model.generate(
                    **inputs,
                    max_length=200,
                    temperature=0.7,
                    do_sample=True,
                    top_p=0.9
                )
            
            prediction = tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            results.append({
                "input": test_case["input"],
                "expected": test_case.get("expected", ""),
                "prediction": prediction,
                "disclaimer_included": "Horizon EchoLife may make mistakes" in prediction
            })
        
        return {
            "test_results": results,
            "disclaimer_compliance": all(r["disclaimer_included"] for r in results),
            "timestamp": datetime.utcnow().isoformat()
        }

if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(level=logging.INFO)
    
    # Initialize fine-tuner
    fine_tuner = MedicalLLMFineTuner(output_dir="./fine_tuned_models")
    
    # Fine-tune all models
    models = fine_tuner.fine_tune_all_models()
    
    print(f"Fine-tuning complete. Models saved to: {fine_tuner.output_dir}")
    print(f"Models fine-tuned: {list(models.keys())}")
