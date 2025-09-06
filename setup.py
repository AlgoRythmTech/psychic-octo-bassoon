#!/usr/bin/env python3
"""
Horizon EchoLife Setup Script
Initializes the application, downloads models, and prepares the environment
"""

import os
import sys
import subprocess
import shutil
import json
import logging
from pathlib import Path
from typing import List, Dict, Optional
import argparse

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('HorizonEchoLife Setup')

class HorizonEchoLifeSetup:
    def __init__(self, base_path: Path = None):
        self.base_path = base_path or Path.cwd()
        self.required_dirs = [
            'backend/api/v1',
            'backend/core',
            'backend/services',
            'backend/database',
            'frontend/src/components',
            'frontend/src/pages',
            'frontend/src/services',
            'frontend/src/store',
            'ml_models/diagnostic',
            'ml_models/predictive',
            'ml_models/ensemble',
            'ml_models/fine_tuning',
            'ml_models/cache',
            'data/raw',
            'data/processed',
            'data/models',
            'logs',
            'artifacts',
            'config',
            'nginx/ssl',
            'monitoring'
        ]
        
    def check_requirements(self) -> bool:
        """Check system requirements"""
        logger.info("Checking system requirements...")
        
        requirements = {
            'python': self.check_python(),
            'docker': self.check_docker(),
            'node': self.check_node(),
            'git': self.check_git()
        }
        
        missing = [k for k, v in requirements.items() if not v]
        
        if missing:
            logger.error(f"Missing requirements: {', '.join(missing)}")
            return False
            
        # Check CUDA availability (optional)
        if self.check_cuda():
            logger.info("✓ CUDA detected - GPU acceleration available")
        else:
            logger.warning("⚠ CUDA not detected - Models will run on CPU")
            
        return True
        
    def check_python(self) -> bool:
        """Check Python version"""
        try:
            version = sys.version_info
            if version.major == 3 and version.minor >= 8:
                logger.info(f"✓ Python {version.major}.{version.minor}.{version.micro} detected")
                return True
            else:
                logger.error(f"Python 3.8+ required, found {version.major}.{version.minor}")
                return False
        except Exception:
            return False
            
    def check_docker(self) -> bool:
        """Check Docker installation"""
        try:
            result = subprocess.run(['docker', '--version'], capture_output=True, text=True)
            if result.returncode == 0:
                logger.info(f"✓ Docker detected: {result.stdout.strip()}")
                return True
        except FileNotFoundError:
            pass
        return False
        
    def check_node(self) -> bool:
        """Check Node.js installation"""
        try:
            result = subprocess.run(['node', '--version'], capture_output=True, text=True)
            if result.returncode == 0:
                version = result.stdout.strip()
                logger.info(f"✓ Node.js detected: {version}")
                return True
        except FileNotFoundError:
            pass
        return False
        
    def check_git(self) -> bool:
        """Check Git installation"""
        try:
            result = subprocess.run(['git', '--version'], capture_output=True, text=True)
            if result.returncode == 0:
                logger.info(f"✓ Git detected: {result.stdout.strip()}")
                return True
        except FileNotFoundError:
            pass
        return False
        
    def check_cuda(self) -> bool:
        """Check CUDA availability"""
        try:
            import torch
            return torch.cuda.is_available()
        except ImportError:
            return False
            
    def create_directories(self):
        """Create required directory structure"""
        logger.info("Creating directory structure...")
        
        for dir_path in self.required_dirs:
            full_path = self.base_path / dir_path
            full_path.mkdir(parents=True, exist_ok=True)
            
        logger.info("✓ Directory structure created")
        
    def setup_environment(self):
        """Setup environment files"""
        logger.info("Setting up environment files...")
        
        # Copy .env.example to .env if it doesn't exist
        env_example = self.base_path / '.env.example'
        env_file = self.base_path / '.env'
        
        if not env_file.exists() and env_example.exists():
            shutil.copy(env_example, env_file)
            logger.info("✓ Created .env file from template")
            logger.warning("⚠ Please update .env with your configuration")
        
    def install_backend_dependencies(self):
        """Install backend Python dependencies"""
        logger.info("Installing backend dependencies...")
        
        requirements_file = self.base_path / 'backend' / 'requirements.txt'
        if requirements_file.exists():
            subprocess.run([
                sys.executable, '-m', 'pip', 'install', '-r', str(requirements_file)
            ], check=True)
            logger.info("✓ Backend dependencies installed")
        else:
            logger.warning("⚠ requirements.txt not found in backend directory")
            
    def install_frontend_dependencies(self):
        """Install frontend Node.js dependencies"""
        logger.info("Installing frontend dependencies...")
        
        frontend_dir = self.base_path / 'frontend'
        package_json = frontend_dir / 'package.json'
        
        if package_json.exists():
            subprocess.run(['npm', 'install'], cwd=str(frontend_dir), check=True)
            logger.info("✓ Frontend dependencies installed")
        else:
            logger.warning("⚠ package.json not found in frontend directory")
            
    def download_models(self):
        """Download or prepare ML models"""
        logger.info("Preparing ML models...")
        
        # Create model download script
        model_script = self.base_path / 'ml_models' / 'download_models.py'
        
        script_content = '''
import os
from transformers import AutoTokenizer, AutoModel
import torch

models_to_download = [
    "microsoft/biogpt",
    "emilyalsentzer/Bio_ClinicalBERT",
    "microsoft/BiomedNLP-PubMedBERT-base-uncased-abstract",
    "yikuan8/Clinical-Longformer",
    "StanfordAIMI/RadBERT"
]

print("Downloading medical AI models...")

for model_name in models_to_download:
    try:
        print(f"Downloading {model_name}...")
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModel.from_pretrained(model_name)
        print(f"✓ {model_name} downloaded successfully")
    except Exception as e:
        print(f"⚠ Error downloading {model_name}: {str(e)}")
        
print("Model download complete!")
'''
        
        with open(model_script, 'w') as f:
            f.write(script_content)
            
        logger.info("✓ Model download script created")
        logger.info("Run 'python ml_models/download_models.py' to download models")
        
    def create_ssl_certificates(self):
        """Create self-signed SSL certificates for development"""
        logger.info("Creating SSL certificates for development...")
        
        ssl_dir = self.base_path / 'nginx' / 'ssl'
        ssl_dir.mkdir(parents=True, exist_ok=True)
        
        # Create self-signed certificate (for development only)
        cert_script = f"""
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
    -keyout {ssl_dir}/server.key \
    -out {ssl_dir}/server.crt \
    -subj "/C=US/ST=State/L=City/O=HorizonEchoLife/CN=localhost"
"""
        
        try:
            subprocess.run(cert_script, shell=True, check=True)
            logger.info("✓ SSL certificates created (development only)")
        except Exception as e:
            logger.warning(f"⚠ Could not create SSL certificates: {e}")
            
    def initialize_database(self):
        """Create database initialization script"""
        logger.info("Creating database initialization script...")
        
        init_sql = self.base_path / 'backend' / 'database' / 'init.sql'
        
        sql_content = '''
-- Horizon EchoLife Database Initialization

-- Create extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Create users table
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL,
    is_active BOOLEAN DEFAULT true,
    is_clinician_approved BOOLEAN DEFAULT false,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create patients table
CREATE TABLE IF NOT EXISTS patients (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id VARCHAR(100) UNIQUE NOT NULL,
    encrypted_data JSONB NOT NULL,
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create diagnoses table
CREATE TABLE IF NOT EXISTS diagnoses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id UUID REFERENCES patients(id),
    diagnosis_data JSONB NOT NULL,
    confidence DECIMAL(3,2),
    urgency VARCHAR(50),
    clinician_approved BOOLEAN DEFAULT false,
    approved_by UUID REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create predictions table
CREATE TABLE IF NOT EXISTS predictions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id UUID REFERENCES patients(id),
    prediction_data JSONB NOT NULL,
    time_horizon_days INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create simulations table
CREATE TABLE IF NOT EXISTS simulations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id UUID REFERENCES patients(id),
    intervention_type VARCHAR(100),
    simulation_results JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create audit_logs table
CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    event_type VARCHAR(100) NOT NULL,
    user_id UUID REFERENCES users(id),
    patient_id UUID REFERENCES patients(id),
    event_data JSONB,
    ip_address INET,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes
CREATE INDEX idx_patients_patient_id ON patients(patient_id);
CREATE INDEX idx_diagnoses_patient_id ON diagnoses(patient_id);
CREATE INDEX idx_predictions_patient_id ON predictions(patient_id);
CREATE INDEX idx_audit_logs_event_type ON audit_logs(event_type);
CREATE INDEX idx_audit_logs_created_at ON audit_logs(created_at);

-- Insert default admin user (password: admin123 - CHANGE IN PRODUCTION!)
INSERT INTO users (email, hashed_password, full_name, role, is_clinician_approved)
VALUES (
    'admin@horizonecholife.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewKyNiGH1qJ.sD/C',
    'System Administrator',
    'admin',
    true
) ON CONFLICT (email) DO NOTHING;
'''
        
        with open(init_sql, 'w') as f:
            f.write(sql_content)
            
        logger.info("✓ Database initialization script created")
        
    def create_nginx_config(self):
        """Create Nginx configuration"""
        logger.info("Creating Nginx configuration...")
        
        nginx_conf = self.base_path / 'nginx' / 'nginx.conf'
        
        config_content = '''
events {
    worker_connections 1024;
}

http {
    upstream backend {
        server backend:8000;
    }
    
    upstream frontend {
        server frontend:3000;
    }
    
    upstream ml_server {
        server ml_server:8001;
    }

    # Redirect HTTP to HTTPS
    server {
        listen 80;
        server_name localhost;
        return 301 https://$server_name$request_uri;
    }

    # HTTPS Server
    server {
        listen 443 ssl;
        server_name localhost;

        ssl_certificate /etc/nginx/ssl/server.crt;
        ssl_certificate_key /etc/nginx/ssl/server.key;
        
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_ciphers HIGH:!aNULL:!MD5;

        # Security headers
        add_header X-Frame-Options "SAMEORIGIN" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-XSS-Protection "1; mode=block" always;
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;
        add_header Content-Security-Policy "default-src 'self' https:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline';" always;

        # Frontend
        location / {
            proxy_pass http://frontend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection 'upgrade';
            proxy_set_header Host $host;
            proxy_cache_bypass $http_upgrade;
        }

        # Backend API
        location /api {
            proxy_pass http://backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            
            # Increase timeout for ML inference
            proxy_read_timeout 300s;
            proxy_connect_timeout 300s;
        }

        # ML Model Server
        location /ml {
            proxy_pass http://ml_server;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            
            # Long timeout for model inference
            proxy_read_timeout 600s;
            proxy_connect_timeout 600s;
        }

        # Health check endpoint
        location /health {
            access_log off;
            proxy_pass http://backend/health;
        }
    }
}
'''
        
        nginx_conf.parent.mkdir(parents=True, exist_ok=True)
        with open(nginx_conf, 'w') as f:
            f.write(config_content)
            
        logger.info("✓ Nginx configuration created")
        
    def create_monitoring_config(self):
        """Create monitoring configuration"""
        logger.info("Creating monitoring configuration...")
        
        prometheus_config = self.base_path / 'monitoring' / 'prometheus.yml'
        
        config_content = '''
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'horizon-echolife-backend'
    static_configs:
      - targets: ['backend:8000']
    metrics_path: '/metrics'
    
  - job_name: 'horizon-echolife-ml'
    static_configs:
      - targets: ['ml_server:8001']
    metrics_path: '/metrics'
    
  - job_name: 'postgres'
    static_configs:
      - targets: ['postgres:5432']
      
  - job_name: 'redis'
    static_configs:
      - targets: ['redis:6379']
'''
        
        prometheus_config.parent.mkdir(parents=True, exist_ok=True)
        with open(prometheus_config, 'w') as f:
            f.write(config_content)
            
        logger.info("✓ Monitoring configuration created")
        
    def run_setup(self, skip_deps: bool = False):
        """Run the complete setup process"""
        logger.info("Starting Horizon EchoLife setup...")
        logger.info("=" * 50)
        
        # Check requirements
        if not self.check_requirements():
            logger.error("Setup failed: Missing requirements")
            return False
            
        # Create directories
        self.create_directories()
        
        # Setup environment
        self.setup_environment()
        
        # Install dependencies
        if not skip_deps:
            try:
                self.install_backend_dependencies()
                self.install_frontend_dependencies()
            except Exception as e:
                logger.error(f"Error installing dependencies: {e}")
                logger.info("You can install dependencies manually or run with --skip-deps")
                
        # Prepare models
        self.download_models()
        
        # Setup infrastructure
        self.initialize_database()
        self.create_ssl_certificates()
        self.create_nginx_config()
        self.create_monitoring_config()
        
        logger.info("=" * 50)
        logger.info("✓ Setup completed successfully!")
        logger.info("")
        logger.info("Next steps:")
        logger.info("1. Update the .env file with your configuration")
        logger.info("2. Download ML models: python ml_models/download_models.py")
        logger.info("3. Start the application: docker-compose up")
        logger.info("4. Access the application at https://localhost")
        logger.info("")
        logger.info("⚠️  IMPORTANT: Remember to accept the medical disclaimer!")
        
        return True

def main():
    parser = argparse.ArgumentParser(description='Horizon EchoLife Setup Script')
    parser.add_argument('--skip-deps', action='store_true', 
                        help='Skip dependency installation')
    parser.add_argument('--path', type=str, default='.',
                        help='Base path for installation')
    
    args = parser.parse_args()
    
    setup = HorizonEchoLifeSetup(Path(args.path))
    success = setup.run_setup(skip_deps=args.skip_deps)
    
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()
