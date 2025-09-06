"""
Health State Forecasting Module for Horizon EchoLife
Predicts future health states and disease progression
"""

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.preprocessing import StandardScaler
from typing import Dict, List, Tuple, Optional, Any
import logging
from datetime import datetime, timedelta
import json
from pathlib import Path
from dataclasses import dataclass, field
import matplotlib.pyplot as plt
import seaborn as sns

logger = logging.getLogger(__name__)

@dataclass
class HealthPrediction:
    """Container for health state predictions"""
    patient_id: str
    current_state: Dict[str, float]
    predictions: Dict[str, List[float]]  # metric -> [predictions over time]
    risk_scores: Dict[str, float]
    time_horizon_days: int
    confidence_intervals: Dict[str, Tuple[List[float], List[float]]]
    recommendations: List[str]
    disclaimer: str = "⚠️ Horizon EchoLife predictions are probabilistic. Always consult healthcare professionals."
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

class HealthStateForecaster(nn.Module):
    """LSTM-based health state forecasting model"""
    
    def __init__(self, input_dim: int, hidden_dim: int = 128, num_layers: int = 2):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.num_layers = num_layers
        
        # LSTM layers
        self.lstm = nn.LSTM(
            input_dim, 
            hidden_dim, 
            num_layers, 
            batch_first=True,
            dropout=0.2
        )
        
        # Output layers for different health metrics
        self.output_layers = nn.ModuleDict({
            'glucose': nn.Linear(hidden_dim, 1),
            'blood_pressure': nn.Linear(hidden_dim, 2),  # systolic, diastolic
            'cholesterol': nn.Linear(hidden_dim, 3),  # total, LDL, HDL
            'hba1c': nn.Linear(hidden_dim, 1),
            'bmi': nn.Linear(hidden_dim, 1),
            'cardiovascular_risk': nn.Linear(hidden_dim, 1),
            'diabetes_risk': nn.Linear(hidden_dim, 1)
        })
        
        # Uncertainty estimation
        self.uncertainty_layer = nn.Linear(hidden_dim, 1)
        
    def forward(self, x, future_steps=30):
        batch_size = x.size(0)
        
        # Process historical data
        lstm_out, (h_n, c_n) = self.lstm(x)
        
        # Predict future states
        predictions = {metric: [] for metric in self.output_layers.keys()}
        uncertainties = []
        
        # Use last hidden state for predictions
        hidden = (h_n, c_n)
        current_input = x[:, -1:, :]  # Last timestep
        
        for _ in range(future_steps):
            # LSTM forward pass
            lstm_out, hidden = self.lstm(current_input, hidden)
            
            # Generate predictions for each metric
            for metric, layer in self.output_layers.items():
                pred = layer(lstm_out[:, -1, :])
                predictions[metric].append(pred)
            
            # Estimate uncertainty
            uncertainty = torch.sigmoid(self.uncertainty_layer(lstm_out[:, -1, :]))
            uncertainties.append(uncertainty)
            
            # Update input for next step (would include predicted values in practice)
            current_input = lstm_out[:, -1:, :]
        
        # Stack predictions
        for metric in predictions:
            predictions[metric] = torch.stack(predictions[metric], dim=1)
        
        uncertainties = torch.stack(uncertainties, dim=1)
        
        return predictions, uncertainties

class HealthForecaster:
    """Main health forecasting system"""
    
    def __init__(self, model_path: Optional[str] = None):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = None
        self.scaler = StandardScaler()
        self.feature_names = [
            'age', 'sex', 'bmi', 'glucose', 'hba1c', 
            'systolic_bp', 'diastolic_bp', 'cholesterol_total',
            'cholesterol_ldl', 'cholesterol_hdl', 'smoking',
            'exercise_hours', 'family_history_diabetes', 'family_history_cvd'
        ]
        
        if model_path and Path(model_path).exists():
            self.load_model(model_path)
        else:
            self._initialize_model()
    
    def _initialize_model(self):
        """Initialize a new forecasting model"""
        input_dim = len(self.feature_names)
        self.model = HealthStateForecaster(input_dim).to(self.device)
        logger.info("Initialized new health forecasting model")
    
    def prepare_patient_data(self, patient_data: Dict, history_length: int = 10) -> torch.Tensor:
        """Prepare patient data for forecasting"""
        # Extract features
        features = []
        
        # Demographics
        demo = patient_data.get('demographics', {})
        features.append(demo.get('age', 50))
        features.append(1 if demo.get('sex', '').lower() == 'male' else 0)
        
        # Current measurements
        current = patient_data.get('current_measurements', {})
        features.append(current.get('bmi', 25))
        features.append(current.get('glucose', 100))
        features.append(current.get('hba1c', 5.5))
        features.append(current.get('systolic_bp', 120))
        features.append(current.get('diastolic_bp', 80))
        
        # Cholesterol
        cholesterol = current.get('cholesterol', {})
        features.append(cholesterol.get('total', 180))
        features.append(cholesterol.get('ldl', 100))
        features.append(cholesterol.get('hdl', 50))
        
        # Lifestyle
        lifestyle = patient_data.get('lifestyle', {})
        features.append(1 if lifestyle.get('smoking', False) else 0)
        features.append(lifestyle.get('exercise_hours_per_week', 2))
        
        # Family history
        family = patient_data.get('family_history', {})
        features.append(1 if family.get('diabetes', False) else 0)
        features.append(1 if family.get('cardiovascular_disease', False) else 0)
        
        # Create time series (simulate historical data if not available)
        if 'historical_data' in patient_data:
            # Use actual historical data
            time_series = self._process_historical_data(patient_data['historical_data'])
        else:
            # Simulate historical trend
            time_series = self._simulate_historical_data(features, history_length)
        
        # Normalize
        time_series_normalized = self.scaler.fit_transform(time_series)
        
        # Convert to tensor
        tensor = torch.FloatTensor(time_series_normalized).unsqueeze(0).to(self.device)
        
        return tensor
    
    def _simulate_historical_data(self, current_features: List[float], length: int) -> np.ndarray:
        """Simulate historical data with realistic trends"""
        time_series = []
        current = np.array(current_features)
        
        # Generate backwards in time
        for i in range(length, 0, -1):
            # Add some trend and noise
            historical = current.copy()
            
            # Age was younger
            historical[0] -= i * (1/12)  # Monthly increments
            
            # BMI might have been slightly different
            historical[2] += np.random.normal(0, 0.1) * i/length
            
            # Glucose and HbA1c might have been trending
            if current[3] > 100:  # If currently elevated glucose
                historical[3] -= (current[3] - 100) * (i/length) * 0.5
                historical[4] -= (current[4] - 5.5) * (i/length) * 0.5
            
            # Blood pressure trends
            historical[5] += np.random.normal(0, 2) * i/length
            historical[6] += np.random.normal(0, 1) * i/length
            
            time_series.append(historical)
        
        return np.array(time_series)
    
    def forecast_health_states(
        self, 
        patient_data: Dict, 
        time_horizon_days: int = 365,
        num_simulations: int = 100
    ) -> HealthPrediction:
        """Generate health state forecasts with Monte Carlo simulation"""
        logger.info(f"Generating health forecasts for patient {patient_data.get('patient_id', 'unknown')}")
        
        # Prepare data
        input_tensor = self.prepare_patient_data(patient_data)
        
        # Run multiple simulations for uncertainty quantification
        all_predictions = {metric: [] for metric in ['glucose', 'blood_pressure', 'cholesterol', 
                                                     'hba1c', 'bmi', 'cardiovascular_risk', 
                                                     'diabetes_risk']}
        
        with torch.no_grad():
            for _ in range(num_simulations):
                # Add noise for Monte Carlo simulation
                noisy_input = input_tensor + torch.randn_like(input_tensor) * 0.01
                
                # Get predictions
                predictions, uncertainties = self.model(noisy_input, future_steps=time_horizon_days//12)
                
                # Store predictions
                for metric, pred in predictions.items():
                    all_predictions[metric].append(pred.cpu().numpy())
        
        # Calculate statistics
        final_predictions = {}
        confidence_intervals = {}
        
        for metric, preds in all_predictions.items():
            preds_array = np.array(preds).squeeze()
            
            # Mean prediction
            mean_pred = np.mean(preds_array, axis=0)
            final_predictions[metric] = mean_pred.tolist()
            
            # 95% confidence intervals
            lower = np.percentile(preds_array, 2.5, axis=0)
            upper = np.percentile(preds_array, 97.5, axis=0)
            confidence_intervals[metric] = (lower.tolist(), upper.tolist())
        
        # Calculate risk scores
        risk_scores = self._calculate_risk_scores(final_predictions, patient_data)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(risk_scores, final_predictions)
        
        # Extract current state
        current_state = self._extract_current_state(patient_data)
        
        return HealthPrediction(
            patient_id=patient_data.get('patient_id', 'unknown'),
            current_state=current_state,
            predictions=final_predictions,
            risk_scores=risk_scores,
            time_horizon_days=time_horizon_days,
            confidence_intervals=confidence_intervals,
            recommendations=recommendations
        )
    
    def _calculate_risk_scores(self, predictions: Dict, patient_data: Dict) -> Dict[str, float]:
        """Calculate various health risk scores"""
        risk_scores = {}
        
        # Diabetes risk (based on glucose and HbA1c trends)
        glucose_trend = predictions.get('glucose', [100])
        hba1c_trend = predictions.get('hba1c', [5.5])
        
        # Check if values exceed thresholds
        diabetes_risk = 0.0
        if max(glucose_trend) > 126:
            diabetes_risk += 0.4
        if max(hba1c_trend) > 6.5:
            diabetes_risk += 0.4
        if patient_data.get('family_history', {}).get('diabetes', False):
            diabetes_risk += 0.2
        
        risk_scores['diabetes_5_year'] = min(diabetes_risk, 1.0)
        
        # Cardiovascular risk
        cvd_risk = predictions.get('cardiovascular_risk', [0.1])
        risk_scores['cardiovascular_10_year'] = np.mean(cvd_risk[-12:])  # Last year average
        
        # Metabolic syndrome risk
        bmi_trend = predictions.get('bmi', [25])
        bp_trend = predictions.get('blood_pressure', [[120, 80]])
        
        metabolic_risk = 0.0
        if max(bmi_trend) > 30:
            metabolic_risk += 0.25
        if any(bp[0] > 130 or bp[1] > 85 for bp in bp_trend):
            metabolic_risk += 0.25
        if max(glucose_trend) > 100:
            metabolic_risk += 0.25
        # Would check triglycerides and HDL in full implementation
        
        risk_scores['metabolic_syndrome'] = min(metabolic_risk, 1.0)
        
        return risk_scores
    
    def _generate_recommendations(self, risk_scores: Dict, predictions: Dict) -> List[str]:
        """Generate personalized health recommendations"""
        recommendations = []
        
        # Always include medical consultation
        recommendations.append("Schedule regular check-ups with your healthcare provider")
        
        # Diabetes prevention
        if risk_scores.get('diabetes_5_year', 0) > 0.3:
            recommendations.append("Consider diabetes screening and lifestyle modifications")
            if max(predictions.get('glucose', [0])) > 110:
                recommendations.append("Monitor blood glucose levels regularly")
                recommendations.append("Consult nutritionist for dietary planning")
        
        # Cardiovascular health
        if risk_scores.get('cardiovascular_10_year', 0) > 0.2:
            recommendations.append("Cardiovascular risk assessment recommended")
            recommendations.append("Consider lipid profile and cardiac screening")
        
        # Weight management
        bmi_trend = predictions.get('bmi', [25])
        if max(bmi_trend) > 28:
            recommendations.append("Weight management program may be beneficial")
            recommendations.append("Increase physical activity to 150 minutes/week")
        
        # Blood pressure
        bp_trend = predictions.get('blood_pressure', [[120, 80]])
        if any(bp[0] > 130 or bp[1] > 85 for bp in bp_trend):
            recommendations.append("Monitor blood pressure regularly")
            recommendations.append("Reduce sodium intake and manage stress")
        
        return recommendations
    
    def _extract_current_state(self, patient_data: Dict) -> Dict[str, float]:
        """Extract current health state from patient data"""
        current = patient_data.get('current_measurements', {})
        
        return {
            'glucose': current.get('glucose', 100),
            'hba1c': current.get('hba1c', 5.5),
            'bmi': current.get('bmi', 25),
            'systolic_bp': current.get('systolic_bp', 120),
            'diastolic_bp': current.get('diastolic_bp', 80),
            'cholesterol_total': current.get('cholesterol', {}).get('total', 180)
        }
    
    def visualize_forecast(self, prediction: HealthPrediction, save_path: Optional[str] = None):
        """Create visualization of health forecasts"""
        fig, axes = plt.subplots(2, 3, figsize=(15, 10))
        fig.suptitle(f'Health Forecast for Patient {prediction.patient_id}', fontsize=16)
        
        metrics_to_plot = [
            ('glucose', 'Glucose (mg/dL)', axes[0, 0]),
            ('hba1c', 'HbA1c (%)', axes[0, 1]),
            ('bmi', 'BMI', axes[0, 2]),
            ('cardiovascular_risk', 'CVD Risk', axes[1, 0]),
            ('diabetes_risk', 'Diabetes Risk', axes[1, 1])
        ]
        
        time_points = np.linspace(0, prediction.time_horizon_days, 
                                 len(list(prediction.predictions.values())[0]))
        
        for metric, ylabel, ax in metrics_to_plot:
            if metric in prediction.predictions:
                # Plot prediction
                values = prediction.predictions[metric]
                ax.plot(time_points, values, 'b-', label='Forecast')
                
                # Plot confidence intervals if available
                if metric in prediction.confidence_intervals:
                    lower, upper = prediction.confidence_intervals[metric]
                    ax.fill_between(time_points, lower, upper, alpha=0.3, color='blue')
                
                # Mark current value
                if metric in prediction.current_state:
                    ax.scatter(0, prediction.current_state[metric], 
                              color='red', s=100, zorder=5, label='Current')
                
                ax.set_xlabel('Days')
                ax.set_ylabel(ylabel)
                ax.set_title(metric.replace('_', ' ').title())
                ax.legend()
                ax.grid(True, alpha=0.3)
        
        # Risk scores bar plot
        risk_ax = axes[1, 2]
        risks = list(prediction.risk_scores.items())
        risk_names = [r[0].replace('_', ' ').title() for r in risks]
        risk_values = [r[1] for r in risks]
        
        bars = risk_ax.bar(range(len(risks)), risk_values)
        risk_ax.set_xticks(range(len(risks)))
        risk_ax.set_xticklabels(risk_names, rotation=45, ha='right')
        risk_ax.set_ylabel('Risk Score')
        risk_ax.set_title('Risk Assessment')
        risk_ax.set_ylim(0, 1)
        
        # Color bars based on risk level
        for bar, value in zip(bars, risk_values):
            if value < 0.3:
                bar.set_color('green')
            elif value < 0.7:
                bar.set_color('orange')
            else:
                bar.set_color('red')
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        return fig
    
    def save_model(self, path: str):
        """Save the trained model"""
        torch.save({
            'model_state_dict': self.model.state_dict(),
            'scaler': self.scaler,
            'feature_names': self.feature_names
        }, path)
        logger.info(f"Model saved to {path}")
    
    def load_model(self, path: str):
        """Load a trained model"""
        checkpoint = torch.load(path, map_location=self.device)
        
        input_dim = len(checkpoint.get('feature_names', self.feature_names))
        self.model = HealthStateForecaster(input_dim).to(self.device)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.scaler = checkpoint.get('scaler', self.scaler)
        self.feature_names = checkpoint.get('feature_names', self.feature_names)
        
        self.model.eval()
        logger.info(f"Model loaded from {path}")

if __name__ == "__main__":
    # Example usage
    forecaster = HealthForecaster()
    
    # Sample patient data
    patient_data = {
        'patient_id': 'TEST002',
        'demographics': {
            'age': 55,
            'sex': 'male'
        },
        'current_measurements': {
            'bmi': 28.5,
            'glucose': 115,
            'hba1c': 6.2,
            'systolic_bp': 135,
            'diastolic_bp': 88,
            'cholesterol': {
                'total': 210,
                'ldl': 130,
                'hdl': 45
            }
        },
        'lifestyle': {
            'smoking': False,
            'exercise_hours_per_week': 2
        },
        'family_history': {
            'diabetes': True,
            'cardiovascular_disease': False
        }
    }
    
    # Generate forecast
    prediction = forecaster.forecast_health_states(patient_data, time_horizon_days=365)
    
    print(f"Patient {prediction.patient_id} Health Forecast:")
    print(f"Risk Scores: {prediction.risk_scores}")
    print(f"Recommendations: {prediction.recommendations}")
    print(f"Disclaimer: {prediction.disclaimer}")
    
    # Create visualization
    forecaster.visualize_forecast(prediction, "health_forecast.png")
