"""
Horizon EchoLife Model Validation System
Performs formal retrospective validation for clinical readiness
"""

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import (
    roc_auc_score, roc_curve, precision_recall_curve,
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, calibration_curve, brier_score_loss,
    log_loss
)
from sklearn.calibration import calibration_curve
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Tuple, Optional
import json
from datetime import datetime
from pathlib import Path
import logging
from dataclasses import dataclass
from lifelines.utils import concordance_index

logger = logging.getLogger(__name__)

@dataclass
class ValidationMetrics:
    """Container for validation metrics"""
    auc: float
    sensitivity: float
    specificity: float
    precision: float
    f1_score: float
    accuracy: float
    calibration_error: float
    brier_score: float
    positive_predictive_value: float
    negative_predictive_value: float
    confusion_matrix: np.ndarray
    threshold_metrics: Dict[float, Dict[str, float]]
    
    def meets_clinical_requirements(self) -> bool:
        """Check if metrics meet clinical requirements"""
        return (
            self.auc >= 0.85 and
            self.sensitivity >= 0.85 and
            self.specificity >= 0.80 and
            self.calibration_error < 0.1
        )

class ClinicalModelValidator:
    """Validates medical AI models for clinical deployment"""
    
    def __init__(self, output_dir: str = "./artifacts/validation"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.validation_results = {}
        
    def validate_diagnostic_model(
        self, 
        model, 
        test_data: pd.DataFrame,
        target_column: str,
        model_name: str
    ) -> ValidationMetrics:
        """Perform comprehensive validation of diagnostic model"""
        logger.info(f"Validating diagnostic model: {model_name}")
        
        # Get predictions
        X_test = test_data.drop(columns=[target_column])
        y_true = test_data[target_column].values
        
        # Get probability predictions
        if hasattr(model, 'predict_proba'):
            y_prob = model.predict_proba(X_test)[:, 1]
        else:
            # For neural networks
            model.eval()
            with torch.no_grad():
                y_prob = model(torch.FloatTensor(X_test.values)).numpy()
        
        y_pred = (y_prob >= 0.5).astype(int)
        
        # Calculate metrics
        metrics = self._calculate_classification_metrics(y_true, y_pred, y_prob)
        
        # Generate plots
        self._generate_validation_plots(y_true, y_prob, model_name)
        
        # Store results
        self.validation_results[model_name] = {
            'metrics': metrics.__dict__,
            'timestamp': datetime.utcnow().isoformat(),
            'test_size': len(y_true),
            'meets_requirements': metrics.meets_clinical_requirements()
        }
        
        # Generate report
        self._generate_diagnostic_report(model_name, metrics)
        
        return metrics
    
    def validate_predictive_model(
        self,
        model,
        test_data: pd.DataFrame,
        time_column: str,
        event_column: str,
        model_name: str
    ) -> Dict:
        """Validate time-to-event predictive models"""
        logger.info(f"Validating predictive model: {model_name}")
        
        # Get predictions
        X_test = test_data.drop(columns=[time_column, event_column])
        times = test_data[time_column].values
        events = test_data[event_column].values
        
        # Get risk scores
        if hasattr(model, 'predict_risk'):
            risk_scores = model.predict_risk(X_test)
        else:
            # For neural networks
            model.eval()
            with torch.no_grad():
                risk_scores = model(torch.FloatTensor(X_test.values)).numpy().flatten()
        
        # Calculate metrics
        metrics = self._calculate_survival_metrics(times, events, risk_scores)
        
        # Generate plots
        self._generate_survival_plots(times, events, risk_scores, model_name)
        
        # Store results
        self.validation_results[f"{model_name}_predictive"] = {
            'metrics': metrics,
            'timestamp': datetime.utcnow().isoformat(),
            'test_size': len(times)
        }
        
        return metrics
    
    def _calculate_classification_metrics(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        y_prob: np.ndarray
    ) -> ValidationMetrics:
        """Calculate comprehensive classification metrics"""
        
        # Basic metrics
        tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
        
        sensitivity = tp / (tp + fn) if (tp + fn) > 0 else 0
        specificity = tn / (tn + fp) if (tn + fp) > 0 else 0
        ppv = tp / (tp + fp) if (tp + fp) > 0 else 0
        npv = tn / (tn + fn) if (tn + fn) > 0 else 0
        
        # Calibration metrics
        fraction_pos, mean_pred = calibration_curve(y_true, y_prob, n_bins=10)
        calibration_error = np.mean(np.abs(fraction_pos - mean_pred))
        
        # Threshold analysis
        threshold_metrics = {}
        for threshold in [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]:
            y_pred_thresh = (y_prob >= threshold).astype(int)
            tn_t, fp_t, fn_t, tp_t = confusion_matrix(y_true, y_pred_thresh).ravel()
            
            threshold_metrics[threshold] = {
                'sensitivity': tp_t / (tp_t + fn_t) if (tp_t + fn_t) > 0 else 0,
                'specificity': tn_t / (tn_t + fp_t) if (tn_t + fp_t) > 0 else 0,
                'ppv': tp_t / (tp_t + fp_t) if (tp_t + fp_t) > 0 else 0,
                'npv': tn_t / (tn_t + fn_t) if (tn_t + fn_t) > 0 else 0,
            }
        
        return ValidationMetrics(
            auc=roc_auc_score(y_true, y_prob),
            sensitivity=sensitivity,
            specificity=specificity,
            precision=precision_score(y_true, y_pred),
            f1_score=f1_score(y_true, y_pred),
            accuracy=accuracy_score(y_true, y_pred),
            calibration_error=calibration_error,
            brier_score=brier_score_loss(y_true, y_prob),
            positive_predictive_value=ppv,
            negative_predictive_value=npv,
            confusion_matrix=confusion_matrix(y_true, y_pred),
            threshold_metrics=threshold_metrics
        )
    
    def _calculate_survival_metrics(
        self,
        times: np.ndarray,
        events: np.ndarray,
        risk_scores: np.ndarray
    ) -> Dict:
        """Calculate survival analysis metrics"""
        
        # C-index (concordance)
        c_index = concordance_index(times, -risk_scores, events)
        
        # Time-dependent AUC at various time points
        time_points = [30, 90, 180, 365]
        time_auc = {}
        
        for t in time_points:
            # Binary outcome at time t
            y_t = ((times <= t) & (events == 1)).astype(int)
            if y_t.sum() > 0 and y_t.sum() < len(y_t):
                try:
                    auc_t = roc_auc_score(y_t, risk_scores)
                    time_auc[f"{t}_days"] = auc_t
                except:
                    time_auc[f"{t}_days"] = None
        
        # Calibration at different time points
        calibration_results = {}
        for t in time_points:
            y_t = ((times <= t) & (events == 1)).astype(int)
            if y_t.sum() > 10:  # Need enough events
                fraction_pos, mean_pred = calibration_curve(y_t, risk_scores, n_bins=5)
                cal_error = np.mean(np.abs(fraction_pos - mean_pred))
                calibration_results[f"{t}_days"] = cal_error
        
        return {
            'c_index': c_index,
            'time_dependent_auc': time_auc,
            'calibration_by_time': calibration_results,
            'risk_score_distribution': {
                'mean': float(np.mean(risk_scores)),
                'std': float(np.std(risk_scores)),
                'min': float(np.min(risk_scores)),
                'max': float(np.max(risk_scores))
            }
        }
    
    def _generate_validation_plots(
        self,
        y_true: np.ndarray,
        y_prob: np.ndarray,
        model_name: str
    ):
        """Generate comprehensive validation plots"""
        
        fig, axes = plt.subplots(2, 3, figsize=(15, 10))
        fig.suptitle(f'Validation Results: {model_name}', fontsize=16)
        
        # ROC Curve
        fpr, tpr, _ = roc_curve(y_true, y_prob)
        auc = roc_auc_score(y_true, y_prob)
        axes[0, 0].plot(fpr, tpr, label=f'AUC = {auc:.3f}')
        axes[0, 0].plot([0, 1], [0, 1], 'k--')
        axes[0, 0].set_xlabel('False Positive Rate')
        axes[0, 0].set_ylabel('True Positive Rate')
        axes[0, 0].set_title('ROC Curve')
        axes[0, 0].legend()
        axes[0, 0].grid(True, alpha=0.3)
        
        # Precision-Recall Curve
        precision, recall, _ = precision_recall_curve(y_true, y_prob)
        axes[0, 1].plot(recall, precision)
        axes[0, 1].set_xlabel('Recall')
        axes[0, 1].set_ylabel('Precision')
        axes[0, 1].set_title('Precision-Recall Curve')
        axes[0, 1].grid(True, alpha=0.3)
        
        # Calibration Plot
        fraction_pos, mean_pred = calibration_curve(y_true, y_prob, n_bins=10)
        axes[0, 2].plot(mean_pred, fraction_pos, marker='o', label='Model')
        axes[0, 2].plot([0, 1], [0, 1], 'k--', label='Perfect')
        axes[0, 2].set_xlabel('Mean Predicted Probability')
        axes[0, 2].set_ylabel('Fraction of Positives')
        axes[0, 2].set_title('Calibration Plot')
        axes[0, 2].legend()
        axes[0, 2].grid(True, alpha=0.3)
        
        # Confusion Matrix
        y_pred = (y_prob >= 0.5).astype(int)
        cm = confusion_matrix(y_true, y_pred)
        sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', ax=axes[1, 0])
        axes[1, 0].set_xlabel('Predicted')
        axes[1, 0].set_ylabel('Actual')
        axes[1, 0].set_title('Confusion Matrix')
        
        # Probability Distribution
        axes[1, 1].hist(y_prob[y_true == 0], bins=30, alpha=0.5, label='Negative', density=True)
        axes[1, 1].hist(y_prob[y_true == 1], bins=30, alpha=0.5, label='Positive', density=True)
        axes[1, 1].set_xlabel('Predicted Probability')
        axes[1, 1].set_ylabel('Density')
        axes[1, 1].set_title('Probability Distribution by Class')
        axes[1, 1].legend()
        
        # Threshold Analysis
        thresholds = np.arange(0.1, 1.0, 0.05)
        sensitivities = []
        specificities = []
        
        for thresh in thresholds:
            y_pred_thresh = (y_prob >= thresh).astype(int)
            tn, fp, fn, tp = confusion_matrix(y_true, y_pred_thresh).ravel()
            sens = tp / (tp + fn) if (tp + fn) > 0 else 0
            spec = tn / (tn + fp) if (tn + fp) > 0 else 0
            sensitivities.append(sens)
            specificities.append(spec)
        
        axes[1, 2].plot(thresholds, sensitivities, label='Sensitivity')
        axes[1, 2].plot(thresholds, specificities, label='Specificity')
        axes[1, 2].axhline(0.85, color='r', linestyle='--', alpha=0.5, label='Target Sensitivity')
        axes[1, 2].axhline(0.80, color='g', linestyle='--', alpha=0.5, label='Target Specificity')
        axes[1, 2].set_xlabel('Threshold')
        axes[1, 2].set_ylabel('Metric Value')
        axes[1, 2].set_title('Threshold Analysis')
        axes[1, 2].legend()
        axes[1, 2].grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig(self.output_dir / f"{model_name}_validation_plots.png", dpi=300)
        plt.close()
    
    def _generate_survival_plots(
        self,
        times: np.ndarray,
        events: np.ndarray,
        risk_scores: np.ndarray,
        model_name: str
    ):
        """Generate survival analysis plots"""
        
        fig, axes = plt.subplots(2, 2, figsize=(12, 10))
        fig.suptitle(f'Survival Analysis: {model_name}', fontsize=16)
        
        # Risk score distribution by event
        axes[0, 0].boxplot(
            [risk_scores[events == 0], risk_scores[events == 1]],
            labels=['No Event', 'Event']
        )
        axes[0, 0].set_ylabel('Risk Score')
        axes[0, 0].set_title('Risk Score Distribution by Outcome')
        
        # Risk groups survival
        risk_tertiles = np.percentile(risk_scores, [33, 67])
        risk_groups = np.digitize(risk_scores, risk_tertiles)
        
        for i in range(3):
            group_mask = risk_groups == i
            group_times = times[group_mask]
            group_events = events[group_mask]
            event_rate = group_events.mean()
            axes[0, 1].bar(i, event_rate, label=f'Risk Group {i+1}')
        
        axes[0, 1].set_xlabel('Risk Group')
        axes[0, 1].set_ylabel('Event Rate')
        axes[0, 1].set_title('Event Rate by Risk Group')
        axes[0, 1].legend()
        
        # Calibration at 1 year
        time_point = 365
        y_365 = ((times <= time_point) & (events == 1)).astype(int)
        
        if y_365.sum() > 10:
            fraction_pos, mean_pred = calibration_curve(y_365, risk_scores, n_bins=5)
            axes[1, 0].plot(mean_pred, fraction_pos, marker='o', label='Model')
            axes[1, 0].plot([0, 1], [0, 1], 'k--', label='Perfect')
            axes[1, 0].set_xlabel('Mean Predicted Risk')
            axes[1, 0].set_ylabel('Observed Event Rate')
            axes[1, 0].set_title('Calibration at 1 Year')
            axes[1, 0].legend()
            axes[1, 0].grid(True, alpha=0.3)
        
        # Time-dependent AUC
        time_points = [30, 90, 180, 365]
        aucs = []
        
        for t in time_points:
            y_t = ((times <= t) & (events == 1)).astype(int)
            if y_t.sum() > 0 and y_t.sum() < len(y_t):
                try:
                    auc_t = roc_auc_score(y_t, risk_scores)
                    aucs.append(auc_t)
                except:
                    aucs.append(None)
            else:
                aucs.append(None)
        
        valid_points = [(t, a) for t, a in zip(time_points, aucs) if a is not None]
        if valid_points:
            times_plot, aucs_plot = zip(*valid_points)
            axes[1, 1].plot(times_plot, aucs_plot, marker='o')
            axes[1, 1].set_xlabel('Time (days)')
            axes[1, 1].set_ylabel('AUC')
            axes[1, 1].set_title('Time-Dependent AUC')
            axes[1, 1].grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig(self.output_dir / f"{model_name}_survival_plots.png", dpi=300)
        plt.close()
    
    def _generate_diagnostic_report(self, model_name: str, metrics: ValidationMetrics):
        """Generate formal validation report"""
        
        report_content = f"""
# Horizon EchoLife Model Validation Report

**Model**: {model_name}  
**Date**: {datetime.utcnow().strftime('%Y-%m-%d')}  
**Validator**: Clinical Model Validator v1.0  

## Executive Summary

The {model_name} model has undergone comprehensive retrospective validation on held-out test data.

**Clinical Requirements Met**: {'✅ YES' if metrics.meets_clinical_requirements() else '❌ NO'}

## Performance Metrics

### Primary Metrics
- **AUC-ROC**: {metrics.auc:.3f} (Target: ≥0.85) {'✅' if metrics.auc >= 0.85 else '❌'}
- **Sensitivity**: {metrics.sensitivity:.3f} (Target: ≥0.85) {'✅' if metrics.sensitivity >= 0.85 else '❌'}
- **Specificity**: {metrics.specificity:.3f} (Target: ≥0.80) {'✅' if metrics.specificity >= 0.80 else '❌'}
- **Calibration Error**: {metrics.calibration_error:.3f} (Target: <0.10) {'✅' if metrics.calibration_error < 0.10 else '❌'}

### Secondary Metrics
- **Precision**: {metrics.precision:.3f}
- **F1-Score**: {metrics.f1_score:.3f}
- **Accuracy**: {metrics.accuracy:.3f}
- **Brier Score**: {metrics.brier_score:.3f}
- **PPV**: {metrics.positive_predictive_value:.3f}
- **NPV**: {metrics.negative_predictive_value:.3f}

### Confusion Matrix
```
True Negative:  {int(metrics.confusion_matrix[0, 0])}    False Positive: {int(metrics.confusion_matrix[0, 1])}
False Negative: {int(metrics.confusion_matrix[1, 0])}    True Positive:  {int(metrics.confusion_matrix[1, 1])}
```

### Operating Point Analysis

| Threshold | Sensitivity | Specificity | PPV | NPV |
|-----------|------------|-------------|-----|-----|
"""
        
        for threshold, vals in sorted(metrics.threshold_metrics.items()):
            report_content += f"| {threshold:.1f} | {vals['sensitivity']:.3f} | {vals['specificity']:.3f} | {vals['ppv']:.3f} | {vals['npv']:.3f} |\n"
        
        report_content += f"""

## Clinical Safety Assessment

1. **False Negative Rate**: {1 - metrics.sensitivity:.3f}
   - Clinical Impact: Missed diagnoses requiring human review
   
2. **False Positive Rate**: {1 - metrics.specificity:.3f}
   - Clinical Impact: Unnecessary alerts requiring clinical judgment

3. **Calibration**: {'Well-calibrated' if metrics.calibration_error < 0.1 else 'Requires recalibration'}
   - Predicted probabilities {'are' if metrics.calibration_error < 0.1 else 'are NOT'} reliable

## Recommendations

{'✅ Model meets all clinical performance requirements and is suitable for pilot deployment with human oversight.' if metrics.meets_clinical_requirements() else '❌ Model does NOT meet clinical requirements. Further optimization required before deployment.'}

## Validation Data

- Test Set Size: {self.validation_results[model_name]['test_size']} samples
- Validation Date: {self.validation_results[model_name]['timestamp']}
- Validation Framework: Horizon EchoLife Clinical Validator

---

**Important**: This validation report is for internal use only. Clinical deployment requires additional regulatory approval and human oversight protocols.
"""
        
        # Save report
        report_path = self.output_dir / f"{model_name}_validation_report.md"
        with open(report_path, 'w') as f:
            f.write(report_content)
        
        # Also save as PDF if possible
        try:
            import markdown2
            import pdfkit
            
            html = markdown2.markdown(report_content, extras=['tables'])
            pdf_path = self.output_dir / f"{model_name}_validation_report.pdf"
            pdfkit.from_string(html, str(pdf_path))
            logger.info(f"PDF report saved to {pdf_path}")
        except:
            logger.warning("Could not generate PDF report (pdfkit not available)")
    
    def generate_final_validation_package(self):
        """Generate comprehensive validation package for board review"""
        
        summary = {
            'validation_summary': {
                'total_models_validated': len(self.validation_results),
                'models_meeting_requirements': sum(
                    1 for r in self.validation_results.values() 
                    if r.get('meets_requirements', False)
                ),
                'validation_date': datetime.utcnow().isoformat(),
                'validator_version': '1.0'
            },
            'model_results': self.validation_results,
            'clinical_readiness': all(
                r.get('meets_requirements', False) 
                for r in self.validation_results.values()
            )
        }
        
        # Save JSON summary
        summary_path = self.output_dir / 'validation_summary.json'
        with open(summary_path, 'w') as f:
            json.dump(summary, f, indent=2)
        
        # Generate executive summary
        exec_summary = f"""
# Horizon EchoLife Clinical Validation Summary

**Date**: {datetime.utcnow().strftime('%Y-%m-%d')}

## Overall Results

- **Total Models Validated**: {summary['validation_summary']['total_models_validated']}
- **Models Meeting Clinical Requirements**: {summary['validation_summary']['models_meeting_requirements']}
- **Clinical Readiness**: {'✅ READY FOR PILOT' if summary['clinical_readiness'] else '❌ NOT READY'}

## Model Performance Summary

| Model | AUC | Sensitivity | Specificity | Status |
|-------|-----|-------------|-------------|--------|
"""
        
        for model_name, results in self.validation_results.items():
            if 'metrics' in results:
                m = results['metrics']
                exec_summary += f"| {model_name} | {m.get('auc', 0):.3f} | {m.get('sensitivity', 0):.3f} | {m.get('specificity', 0):.3f} | {'✅' if results.get('meets_requirements', False) else '❌'} |\n"
        
        exec_summary += """

## Next Steps

1. Review individual model validation reports
2. Obtain clinical sign-off from Medical Director
3. Proceed with IRB submission for pilot study
4. Initiate security audit process

---

This summary is generated automatically. Please review detailed reports for each model.
"""
        
        exec_path = self.output_dir / 'executive_summary.md'
        with open(exec_path, 'w') as f:
            f.write(exec_summary)
        
        logger.info(f"Validation package generated in {self.output_dir}")
        
        return summary

# Example usage
if __name__ == "__main__":
    validator = ClinicalModelValidator()
    
    # Example: validate a diagnostic model
    # test_data = pd.read_csv("path/to/test_data.csv")
    # model = load_model("path/to/model")
    # metrics = validator.validate_diagnostic_model(model, test_data, "diagnosis", "Clinical_BERT")
    
    # Generate final package
    # validator.generate_final_validation_package()
