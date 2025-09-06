import axios, { AxiosInstance, AxiosResponse } from 'axios';

const BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

// Create axios instance with base configuration
const apiClient: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor to add auth token
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('horizonecho_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor for error handling
apiClient.interceptors.response.use(
  (response: AxiosResponse) => {
    return response;
  },
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('horizonecho_token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

// API interfaces
export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  token: string;
  user: {
    id: string;
    email: string;
    name: string;
    role: string;
    department?: string;
  };
}

export interface Patient {
  id: string;
  name: string;
  age: number;
  gender: 'male' | 'female' | 'other';
  dateOfBirth: string;
  medicalRecordNumber: string;
  contactInfo: {
    phone: string;
    email: string;
    address: string;
  };
  emergencyContact: {
    name: string;
    relationship: string;
    phone: string;
  };
  vitals?: {
    bloodPressure: string;
    heartRate: number;
    temperature: number;
    respiratoryRate: number;
    oxygenSaturation: number;
  };
}

export interface DiagnosisRequest {
  patientId: string;
  symptoms: string[];
  vitals?: {
    bloodPressure: string;
    heartRate: number;
    temperature: number;
    respiratoryRate: number;
    oxygenSaturation: number;
  };
  labResults?: Record<string, any>;
  medicalHistory?: string[];
  currentMedications?: string[];
}

export interface DiagnosisResponse {
  id: string;
  patientId: string;
  predictions: {
    condition: string;
    probability: number;
    confidence: number;
    severity: 'low' | 'medium' | 'high' | 'critical';
  }[];
  recommendations: string[];
  urgencyLevel: 'low' | 'medium' | 'high' | 'critical';
  confidence: number;
  reasoning: string;
  timestamp: string;
}

export interface PredictionRequest {
  patientId: string;
  timeHorizon: number; // days
  factors: {
    currentConditions: string[];
    riskFactors: string[];
    demographics: {
      age: number;
      gender: string;
      lifestyle: Record<string, any>;
    };
  };
}

export interface PredictionResponse {
  id: string;
  patientId: string;
  predictions: {
    condition: string;
    probability: number;
    timeFrame: string;
    riskLevel: 'low' | 'medium' | 'high' | 'critical';
  }[];
  preventiveMeasures: string[];
  monitoringRecommendations: string[];
  confidence: number;
  timestamp: string;
}

// Auth API
export const authAPI = {
  login: async (email: string, password: string): Promise<LoginResponse> => {
    const response = await apiClient.post('/auth/login', { email, password });
    return response.data;
  },

  logout: async (): Promise<void> => {
    await apiClient.post('/auth/logout');
  },

  getCurrentUser: async () => {
    const response = await apiClient.get('/auth/me');
    return response.data;
  },

  refreshToken: async (): Promise<{ token: string }> => {
    const response = await apiClient.post('/auth/refresh');
    return response.data;
  },
};

// Patient API
export const patientAPI = {
  getPatients: async (params?: { 
    page?: number; 
    limit?: number; 
    search?: string;
    department?: string;
  }): Promise<{ patients: Patient[]; total: number; pages: number }> => {
    const response = await apiClient.get('/patients', { params });
    return response.data;
  },

  getPatientById: async (id: string): Promise<Patient> => {
    const response = await apiClient.get(`/patients/${id}`);
    return response.data;
  },

  createPatient: async (patient: Omit<Patient, 'id'>): Promise<Patient> => {
    const response = await apiClient.post('/patients', patient);
    return response.data;
  },

  updatePatient: async (id: string, patient: Partial<Patient>): Promise<Patient> => {
    const response = await apiClient.put(`/patients/${id}`, patient);
    return response.data;
  },

  deletePatient: async (id: string): Promise<void> => {
    await apiClient.delete(`/patients/${id}`);
  },

  getPatientHistory: async (id: string): Promise<any[]> => {
    const response = await apiClient.get(`/patients/${id}/history`);
    return response.data;
  },
};

// Diagnosis API
export const diagnosisAPI = {
  createDiagnosis: async (request: DiagnosisRequest): Promise<DiagnosisResponse> => {
    const response = await apiClient.post('/diagnosis', request);
    return response.data;
  },

  getDiagnosisById: async (id: string): Promise<DiagnosisResponse> => {
    const response = await apiClient.get(`/diagnosis/${id}`);
    return response.data;
  },

  getPatientDiagnoses: async (patientId: string): Promise<DiagnosisResponse[]> => {
    const response = await apiClient.get(`/patients/${patientId}/diagnoses`);
    return response.data;
  },

  updateDiagnosis: async (id: string, updates: Partial<DiagnosisResponse>): Promise<DiagnosisResponse> => {
    const response = await apiClient.put(`/diagnosis/${id}`, updates);
    return response.data;
  },
};

// Prediction API
export const predictionAPI = {
  createPrediction: async (request: PredictionRequest): Promise<PredictionResponse> => {
    const response = await apiClient.post('/prediction', request);
    return response.data;
  },

  getPredictionById: async (id: string): Promise<PredictionResponse> => {
    const response = await apiClient.get(`/prediction/${id}`);
    return response.data;
  },

  getPatientPredictions: async (patientId: string): Promise<PredictionResponse[]> => {
    const response = await apiClient.get(`/patients/${patientId}/predictions`);
    return response.data;
  },
};

// Dashboard API
export const dashboardAPI = {
  getMetrics: async (): Promise<{
    totalPatients: number;
    activeCases: number;
    criticalAlerts: number;
    diagnosesThisWeek: number;
    accuracyRate: number;
    responseTime: number;
  }> => {
    const response = await apiClient.get('/dashboard/metrics');
    return response.data;
  },

  getRecentActivity: async (): Promise<any[]> => {
    const response = await apiClient.get('/dashboard/recent-activity');
    return response.data;
  },

  getAlerts: async (): Promise<any[]> => {
    const response = await apiClient.get('/dashboard/alerts');
    return response.data;
  },
};

// Reports API
export const reportsAPI = {
  generateReport: async (type: string, params: any): Promise<any> => {
    const response = await apiClient.post('/reports/generate', { type, params });
    return response.data;
  },

  getReports: async (): Promise<any[]> => {
    const response = await apiClient.get('/reports');
    return response.data;
  },

  downloadReport: async (reportId: string): Promise<Blob> => {
    const response = await apiClient.get(`/reports/${reportId}/download`, {
      responseType: 'blob',
    });
    return response.data;
  },
};

export default apiClient;
