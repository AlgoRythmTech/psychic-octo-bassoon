#!/usr/bin/env python3
"""
Horizon EchoLife Security Audit Framework
Comprehensive security assessment for clinical deployment readiness
"""

import os
import subprocess
import json
import socket
import ssl
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple
import logging
import requests
from urllib.parse import urlparse
import yaml

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SecurityAuditFramework:
    """Comprehensive security audit for Horizon EchoLife"""
    
    def __init__(self, project_root: str = None):
        self.project_root = Path(project_root) if project_root else Path(__file__).parent.parent
        self.audit_results = {}
        self.output_dir = self.project_root / 'artifacts' / 'security'
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.critical_findings = []
        self.high_findings = []
        self.medium_findings = []
        self.low_findings = []
    
    def run_comprehensive_audit(self) -> Dict:
        """Run complete security audit"""
        logger.info("Starting comprehensive security audit...")
        
        # 1. Infrastructure Security Scan
        self.audit_infrastructure_security()
        
        # 2. Application Security Assessment
        self.audit_application_security()
        
        # 3. Data Protection Audit
        self.audit_data_protection()
        
        # 4. Network Security Assessment
        self.audit_network_security()
        
        # 5. HIPAA Compliance Check
        self.audit_hipaa_compliance()
        
        # 6. Container Security Scan
        self.audit_container_security()
        
        # 7. Code Security Analysis
        self.audit_code_security()
        
        # Generate comprehensive report
        final_report = self.generate_security_report()
        
        return final_report
    
    def audit_infrastructure_security(self):
        """Audit infrastructure security configuration"""
        logger.info("Auditing infrastructure security...")
        
        findings = []
        
        # Check for sensitive files exposure
        sensitive_patterns = [
            '.env', 'config.yaml', 'secrets.json', 'credentials.txt',
            'private_key.pem', '*.p12', '*.pfx', 'database.conf'
        ]
        
        for pattern in sensitive_patterns:
            found_files = list(self.project_root.rglob(pattern))
            if found_files:
                findings.append({
                    'severity': 'HIGH',
                    'category': 'Information Disclosure',
                    'finding': f'Sensitive configuration files found: {[str(f) for f in found_files]}',
                    'recommendation': 'Move sensitive files outside project directory or add to .gitignore',
                    'impact': 'Potential credential exposure'
                })
        
        # Check file permissions (Unix-like systems)
        try:
            import stat
            sensitive_paths = [
                self.project_root / 'config',
                self.project_root / 'artifacts',
                self.project_root / 'data'
            ]
            
            for path in sensitive_paths:
                if path.exists():
                    path_stat = path.stat()
                    permissions = stat.filemode(path_stat.st_mode)
                    
                    if permissions.endswith('77') or permissions.endswith('66'):
                        findings.append({
                            'severity': 'MEDIUM',
                            'category': 'Access Control',
                            'finding': f'Overly permissive file permissions on {path}: {permissions}',
                            'recommendation': 'Restrict file permissions to owner only (700 for directories, 600 for files)',
                            'impact': 'Unauthorized access to sensitive data'
                        })
        except:
            logger.warning("Could not check file permissions (Windows system)")
        
        # Check for hardcoded secrets in code
        self.scan_for_hardcoded_secrets(findings)
        
        self.audit_results['infrastructure'] = findings
        self.categorize_findings(findings)
    
    def scan_for_hardcoded_secrets(self, findings: List):
        """Scan for hardcoded secrets in source code"""
        secret_patterns = [
            r'password\s*=\s*["\'][^"\']+["\']',
            r'api[_-]?key\s*=\s*["\'][^"\']+["\']',
            r'secret[_-]?key\s*=\s*["\'][^"\']+["\']',
            r'access[_-]?token\s*=\s*["\'][^"\']+["\']',
            r'private[_-]?key\s*=\s*["\'][^"\']+["\']',
            r'aws[_-]?secret\s*=\s*["\'][^"\']+["\']'
        ]
        
        import re
        source_files = list(self.project_root.rglob('*.py')) + list(self.project_root.rglob('*.js'))
        
        for file_path in source_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                for pattern in secret_patterns:
                    matches = re.findall(pattern, content, re.IGNORECASE)
                    if matches:
                        findings.append({
                            'severity': 'CRITICAL',
                            'category': 'Hardcoded Secrets',
                            'finding': f'Potential hardcoded secret in {file_path}: {pattern}',
                            'recommendation': 'Use environment variables or secure secret management',
                            'impact': 'Credential exposure in source code'
                        })
            except:
                continue
    
    def audit_application_security(self):
        """Audit application-level security"""
        logger.info("Auditing application security...")
        
        findings = []
        
        # Check for security headers in web configuration
        self.check_security_headers(findings)
        
        # Check for SQL injection vulnerabilities
        self.check_sql_injection_patterns(findings)
        
        # Check for CSRF protection
        self.check_csrf_protection(findings)
        
        # Check authentication mechanisms
        self.check_authentication_security(findings)
        
        self.audit_results['application'] = findings
        self.categorize_findings(findings)
    
    def check_security_headers(self, findings: List):
        """Check for security headers configuration"""
        required_headers = [
            'X-Content-Type-Options',
            'X-Frame-Options', 
            'X-XSS-Protection',
            'Strict-Transport-Security',
            'Content-Security-Policy'
        ]
        
        # Check if security headers are configured
        config_files = list(self.project_root.rglob('*.py')) + list(self.project_root.rglob('*.js'))
        
        security_headers_found = False
        for file_path in config_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    for header in required_headers:
                        if header.lower() in content.lower():
                            security_headers_found = True
                            break
            except:
                continue
        
        if not security_headers_found:
            findings.append({
                'severity': 'HIGH',
                'category': 'Web Security',
                'finding': 'Security headers not configured',
                'recommendation': f'Implement security headers: {", ".join(required_headers)}',
                'impact': 'Vulnerability to XSS, clickjacking, and other web attacks'
            })
    
    def check_sql_injection_patterns(self, findings: List):
        """Check for potential SQL injection vulnerabilities"""
        import re
        
        dangerous_patterns = [
            r'execute\s*\(\s*["\'][^"\']*\+[^"\']*["\']',
            r'query\s*\(\s*["\'][^"\']*\%s[^"\']*["\']',
            r'format\s*\(\s*["\']SELECT[^"\']*["\']',
        ]
        
        python_files = list(self.project_root.rglob('*.py'))
        
        for file_path in python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                for pattern in dangerous_patterns:
                    if re.search(pattern, content, re.IGNORECASE):
                        findings.append({
                            'severity': 'HIGH',
                            'category': 'Injection Vulnerability',
                            'finding': f'Potential SQL injection pattern in {file_path}',
                            'recommendation': 'Use parameterized queries or ORM',
                            'impact': 'Database compromise and data breach'
                        })
            except:
                continue
    
    def check_csrf_protection(self, findings: List):
        """Check for CSRF protection implementation"""
        # Look for CSRF protection patterns in web framework files
        csrf_patterns = ['csrf_token', 'CSRFProtect', '@csrf.exempt']
        
        web_files = list(self.project_root.rglob('main.py')) + list(self.project_root.rglob('app.py'))
        csrf_found = False
        
        for file_path in web_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    for pattern in csrf_patterns:
                        if pattern.lower() in content.lower():
                            csrf_found = True
                            break
            except:
                continue
        
        if not csrf_found:
            findings.append({
                'severity': 'MEDIUM',
                'category': 'CSRF Vulnerability',
                'finding': 'CSRF protection not detected',
                'recommendation': 'Implement CSRF tokens for state-changing operations',
                'impact': 'Cross-site request forgery attacks'
            })
    
    def check_authentication_security(self, findings: List):
        """Check authentication implementation"""
        auth_patterns = ['bcrypt', 'scrypt', 'pbkdf2', 'argon2']
        weak_patterns = ['md5', 'sha1', 'base64']
        
        auth_files = list(self.project_root.rglob('*auth*.py')) + list(self.project_root.rglob('*user*.py'))
        
        strong_auth_found = False
        weak_auth_found = False
        
        for file_path in auth_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                for pattern in auth_patterns:
                    if pattern in content.lower():
                        strong_auth_found = True
                        
                for pattern in weak_patterns:
                    if pattern in content.lower():
                        weak_auth_found = True
            except:
                continue
        
        if weak_auth_found and not strong_auth_found:
            findings.append({
                'severity': 'HIGH',
                'category': 'Weak Cryptography',
                'finding': 'Weak password hashing algorithm detected',
                'recommendation': 'Use bcrypt, scrypt, or Argon2 for password hashing',
                'impact': 'Password compromise through rainbow table attacks'
            })
    
    def audit_data_protection(self):
        """Audit data protection mechanisms"""
        logger.info("Auditing data protection...")
        
        findings = []
        
        # Check encryption implementation
        self.check_encryption_implementation(findings)
        
        # Check data masking/anonymization
        self.check_data_masking(findings)
        
        # Check backup security
        self.check_backup_security(findings)
        
        self.audit_results['data_protection'] = findings
        self.categorize_findings(findings)
    
    def check_encryption_implementation(self, findings: List):
        """Check if proper encryption is implemented"""
        encryption_patterns = ['cryptography', 'AES', 'RSA', 'encrypt', 'decrypt']
        weak_encryption = ['DES', 'RC4', 'MD5']
        
        crypto_found = False
        weak_crypto_found = False
        
        all_files = list(self.project_root.rglob('*.py'))
        
        for file_path in all_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                for pattern in encryption_patterns:
                    if pattern in content:
                        crypto_found = True
                        
                for pattern in weak_encryption:
                    if pattern in content:
                        weak_crypto_found = True
            except:
                continue
        
        if not crypto_found:
            findings.append({
                'severity': 'HIGH',
                'category': 'Data Encryption',
                'finding': 'No encryption implementation detected',
                'recommendation': 'Implement AES-256 encryption for sensitive data',
                'impact': 'Data exposure if storage is compromised'
            })
            
        if weak_crypto_found:
            findings.append({
                'severity': 'HIGH',
                'category': 'Weak Encryption',
                'finding': 'Weak encryption algorithms detected',
                'recommendation': 'Replace with AES-256 or other strong algorithms',
                'impact': 'Cryptographic vulnerabilities'
            })
    
    def check_data_masking(self, findings: List):
        """Check for data masking implementation"""
        masking_patterns = ['mask', 'anonymize', 'redact', 'phi_filter']
        
        masking_found = False
        all_files = list(self.project_root.rglob('*.py'))
        
        for file_path in all_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    for pattern in masking_patterns:
                        if pattern.lower() in content.lower():
                            masking_found = True
                            break
            except:
                continue
        
        if not masking_found:
            findings.append({
                'severity': 'MEDIUM',
                'category': 'Data Privacy',
                'finding': 'No data masking/anonymization detected',
                'recommendation': 'Implement PHI masking for non-production environments',
                'impact': 'Privacy violations and regulatory non-compliance'
            })
    
    def check_backup_security(self, findings: List):
        """Check backup security configuration"""
        # This is a placeholder - in real implementation, check backup encryption
        findings.append({
            'severity': 'MEDIUM',
            'category': 'Backup Security',
            'finding': 'Backup security configuration not verified',
            'recommendation': 'Ensure backups are encrypted and stored securely',
            'impact': 'Data exposure through backup compromise'
        })
    
    def audit_network_security(self):
        """Audit network security configuration"""
        logger.info("Auditing network security...")
        
        findings = []
        
        # Check TLS configuration
        self.check_tls_configuration(findings)
        
        # Check for open ports (if running)
        self.check_open_ports(findings)
        
        self.audit_results['network'] = findings
        self.categorize_findings(findings)
    
    def check_tls_configuration(self, findings: List):
        """Check TLS/SSL configuration"""
        # Check for TLS configuration in code
        tls_patterns = ['ssl_context', 'TLS', 'https', 'SSL_VERIFY']
        weak_tls = ['SSLv2', 'SSLv3', 'TLSv1.0', 'TLSv1.1']
        
        tls_found = False
        weak_tls_found = False
        
        config_files = list(self.project_root.rglob('*.py')) + list(self.project_root.rglob('*.yaml'))
        
        for file_path in config_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                for pattern in tls_patterns:
                    if pattern in content:
                        tls_found = True
                        
                for pattern in weak_tls:
                    if pattern in content:
                        weak_tls_found = True
            except:
                continue
        
        if not tls_found:
            findings.append({
                'severity': 'HIGH',
                'category': 'Transport Security',
                'finding': 'TLS/SSL configuration not detected',
                'recommendation': 'Implement TLS 1.3 for all communications',
                'impact': 'Data in transit vulnerability'
            })
            
        if weak_tls_found:
            findings.append({
                'severity': 'HIGH',
                'category': 'Weak TLS',
                'finding': 'Weak TLS versions detected',
                'recommendation': 'Upgrade to TLS 1.2 minimum, preferably TLS 1.3',
                'impact': 'Man-in-the-middle attacks'
            })
    
    def check_open_ports(self, findings: List):
        """Check for potentially dangerous open ports"""
        dangerous_ports = [21, 23, 25, 53, 135, 139, 445, 1433, 3306, 5432]
        
        try:
            for port in dangerous_ports:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(1)
                result = sock.connect_ex(('localhost', port))
                
                if result == 0:
                    findings.append({
                        'severity': 'HIGH',
                        'category': 'Open Ports',
                        'finding': f'Dangerous port {port} is open',
                        'recommendation': f'Close port {port} if not required',
                        'impact': 'Potential attack vector'
                    })
                sock.close()
        except:
            pass
    
    def audit_hipaa_compliance(self):
        """Comprehensive HIPAA compliance audit"""
        logger.info("Auditing HIPAA compliance...")
        
        findings = []
        
        # Administrative Safeguards
        self.check_administrative_safeguards(findings)
        
        # Physical Safeguards  
        self.check_physical_safeguards(findings)
        
        # Technical Safeguards
        self.check_technical_safeguards(findings)
        
        self.audit_results['hipaa_compliance'] = findings
        self.categorize_findings(findings)
    
    def check_administrative_safeguards(self, findings: List):
        """Check HIPAA administrative safeguards"""
        # Check for access control policies
        policy_files = list(self.project_root.rglob('*policy*')) + list(self.project_root.rglob('*procedure*'))
        
        if not policy_files:
            findings.append({
                'severity': 'HIGH',
                'category': 'HIPAA Administrative',
                'finding': 'No security policies or procedures documented',
                'recommendation': 'Document security policies and procedures per HIPAA requirements',
                'impact': 'HIPAA compliance violation'
            })
        
        # Check for audit logging
        logging_patterns = ['audit', 'log', 'ActivityLogger', 'access_log']
        logging_found = False
        
        all_files = list(self.project_root.rglob('*.py'))
        for file_path in all_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    for pattern in logging_patterns:
                        if pattern.lower() in content.lower():
                            logging_found = True
                            break
            except:
                continue
        
        if not logging_found:
            findings.append({
                'severity': 'HIGH',
                'category': 'HIPAA Administrative',
                'finding': 'Audit logging not implemented',
                'recommendation': 'Implement comprehensive audit logging for all PHI access',
                'impact': 'Cannot track unauthorized access to PHI'
            })
    
    def check_physical_safeguards(self, findings: List):
        """Check HIPAA physical safeguards"""
        # This is mostly infrastructure-based, but we can check for workstation security
        findings.append({
            'severity': 'MEDIUM',
            'category': 'HIPAA Physical',
            'finding': 'Physical safeguards assessment required',
            'recommendation': 'Conduct physical security assessment of deployment environment',
            'impact': 'Physical access to PHI systems'
        })
    
    def check_technical_safeguards(self, findings: List):
        """Check HIPAA technical safeguards"""
        # Access control
        auth_patterns = ['authenticate', 'authorize', 'login', 'session']
        auth_found = any(
            pattern in str(file_path).lower() 
            for file_path in self.project_root.rglob('*.py')
            for pattern in auth_patterns
        )
        
        if not auth_found:
            findings.append({
                'severity': 'CRITICAL',
                'category': 'HIPAA Technical',
                'finding': 'Access control mechanism not detected',
                'recommendation': 'Implement robust authentication and authorization',
                'impact': 'Unauthorized access to PHI'
            })
        
        # Audit controls (already checked above)
        
        # Integrity controls
        integrity_patterns = ['checksum', 'hash', 'integrity', 'digital_signature']
        integrity_found = False
        
        for file_path in self.project_root.rglob('*.py'):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    for pattern in integrity_patterns:
                        if pattern.lower() in content.lower():
                            integrity_found = True
                            break
            except:
                continue
        
        if not integrity_found:
            findings.append({
                'severity': 'HIGH',
                'category': 'HIPAA Technical',
                'finding': 'Data integrity controls not implemented',
                'recommendation': 'Implement checksums or digital signatures for PHI',
                'impact': 'Cannot detect unauthorized PHI modification'
            })
        
        # Transmission security (already checked in network audit)
    
    def audit_container_security(self):
        """Audit container security if Docker is used"""
        logger.info("Auditing container security...")
        
        findings = []
        
        # Check for Dockerfile
        dockerfile_path = self.project_root / 'Dockerfile'
        if dockerfile_path.exists():
            self.check_dockerfile_security(findings, dockerfile_path)
        
        # Check docker-compose
        compose_files = list(self.project_root.glob('docker-compose*.yml'))
        for compose_file in compose_files:
            self.check_compose_security(findings, compose_file)
        
        if not findings:
            findings.append({
                'severity': 'INFO',
                'category': 'Container Security',
                'finding': 'No container configuration found',
                'recommendation': 'N/A',
                'impact': 'None'
            })
        
        self.audit_results['container'] = findings
        self.categorize_findings(findings)
    
    def check_dockerfile_security(self, findings: List, dockerfile_path: Path):
        """Check Dockerfile security best practices"""
        try:
            with open(dockerfile_path, 'r') as f:
                content = f.read()
            
            # Check for running as root
            if 'USER root' in content or 'USER 0' in content:
                findings.append({
                    'severity': 'HIGH',
                    'category': 'Container Security',
                    'finding': 'Container running as root user',
                    'recommendation': 'Create and use a non-root user in Dockerfile',
                    'impact': 'Container escape vulnerability'
                })
            
            # Check for latest tag usage
            if ':latest' in content:
                findings.append({
                    'severity': 'MEDIUM',
                    'category': 'Container Security', 
                    'finding': 'Using :latest tag for base images',
                    'recommendation': 'Pin specific version tags for base images',
                    'impact': 'Unpredictable builds and potential vulnerabilities'
                })
            
            # Check for secrets in Dockerfile
            secret_indicators = ['password', 'secret', 'key', 'token']
            for indicator in secret_indicators:
                if indicator.lower() in content.lower():
                    findings.append({
                        'severity': 'HIGH',
                        'category': 'Container Security',
                        'finding': 'Potential secrets in Dockerfile',
                        'recommendation': 'Use build-time variables or external secret management',
                        'impact': 'Secret exposure in container image'
                    })
                    break
                    
        except Exception as e:
            findings.append({
                'severity': 'MEDIUM',
                'category': 'Container Security',
                'finding': f'Could not analyze Dockerfile: {e}',
                'recommendation': 'Ensure Dockerfile is readable and properly formatted',
                'impact': 'Cannot assess container security'
            })
    
    def check_compose_security(self, findings: List, compose_file: Path):
        """Check docker-compose security"""
        try:
            with open(compose_file, 'r') as f:
                content = yaml.safe_load(f)
            
            # Check for privileged containers
            for service_name, service_config in content.get('services', {}).items():
                if service_config.get('privileged'):
                    findings.append({
                        'severity': 'HIGH',
                        'category': 'Container Security',
                        'finding': f'Service {service_name} runs in privileged mode',
                        'recommendation': 'Remove privileged flag unless absolutely necessary',
                        'impact': 'Full host access from container'
                    })
                
                # Check for host network mode
                if service_config.get('network_mode') == 'host':
                    findings.append({
                        'severity': 'MEDIUM',
                        'category': 'Container Security',
                        'finding': f'Service {service_name} uses host network',
                        'recommendation': 'Use custom networks instead of host network',
                        'impact': 'Reduced network isolation'
                    })
                    
        except Exception as e:
            findings.append({
                'severity': 'MEDIUM',
                'category': 'Container Security',
                'finding': f'Could not analyze {compose_file}: {e}',
                'recommendation': 'Ensure docker-compose file is valid YAML',
                'impact': 'Cannot assess container security'
            })
    
    def audit_code_security(self):
        """Static code security analysis"""
        logger.info("Auditing code security...")
        
        findings = []
        
        # Check for dangerous Python functions
        self.check_dangerous_functions(findings)
        
        # Check for input validation
        self.check_input_validation(findings)
        
        self.audit_results['code_security'] = findings
        self.categorize_findings(findings)
    
    def check_dangerous_functions(self, findings: List):
        """Check for usage of dangerous Python functions"""
        dangerous_functions = [
            'eval(', 'exec(', 'compile(', '__import__(',
            'pickle.loads(', 'yaml.load(', 'subprocess.call(',
            'os.system(', 'commands.getoutput('
        ]
        
        python_files = list(self.project_root.rglob('*.py'))
        
        for file_path in python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                for func in dangerous_functions:
                    if func in content:
                        findings.append({
                            'severity': 'HIGH',
                            'category': 'Code Security',
                            'finding': f'Dangerous function {func} used in {file_path}',
                            'recommendation': f'Replace {func} with safer alternatives',
                            'impact': 'Code injection and remote code execution'
                        })
            except:
                continue
    
    def check_input_validation(self, findings: List):
        """Check for input validation implementation"""
        validation_patterns = ['validate', 'sanitize', 'clean', 'escape']
        
        validation_found = False
        python_files = list(self.project_root.rglob('*.py'))
        
        for file_path in python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    for pattern in validation_patterns:
                        if pattern.lower() in content.lower():
                            validation_found = True
                            break
            except:
                continue
        
        if not validation_found:
            findings.append({
                'severity': 'MEDIUM',
                'category': 'Input Validation',
                'finding': 'Input validation not detected',
                'recommendation': 'Implement comprehensive input validation and sanitization',
                'impact': 'Injection attacks and data corruption'
            })
    
    def categorize_findings(self, findings: List):
        """Categorize findings by severity"""
        for finding in findings:
            severity = finding['severity']
            if severity == 'CRITICAL':
                self.critical_findings.append(finding)
            elif severity == 'HIGH':
                self.high_findings.append(finding)
            elif severity == 'MEDIUM':
                self.medium_findings.append(finding)
            else:
                self.low_findings.append(finding)
    
    def generate_security_report(self) -> Dict:
        """Generate comprehensive security audit report"""
        logger.info("Generating security audit report...")
        
        total_findings = (len(self.critical_findings) + len(self.high_findings) + 
                         len(self.medium_findings) + len(self.low_findings))
        
        # Determine overall risk level
        if self.critical_findings:
            risk_level = "CRITICAL"
            deployment_recommendation = "❌ DO NOT DEPLOY"
        elif len(self.high_findings) > 5:
            risk_level = "HIGH"
            deployment_recommendation = "⚠️ DEPLOY ONLY AFTER REMEDIATION"
        elif len(self.high_findings) > 0:
            risk_level = "MEDIUM-HIGH"
            deployment_recommendation = "⚠️ CONDITIONAL DEPLOYMENT"
        elif len(self.medium_findings) > 10:
            risk_level = "MEDIUM"
            deployment_recommendation = "✅ ACCEPTABLE WITH MONITORING"
        else:
            risk_level = "LOW"
            deployment_recommendation = "✅ APPROVED FOR DEPLOYMENT"
        
        # Generate executive summary
        executive_summary = f"""
# Horizon EchoLife Security Audit Report
**Date**: {datetime.utcnow().strftime('%Y-%m-%d')}  
**Version**: 1.0  
**Auditor**: Security Audit Framework

## Executive Summary

**Overall Risk Level**: {risk_level}  
**Deployment Recommendation**: {deployment_recommendation}

### Finding Summary
- **Critical**: {len(self.critical_findings)} findings
- **High**: {len(self.high_findings)} findings  
- **Medium**: {len(self.medium_findings)} findings
- **Low**: {len(self.low_findings)} findings
- **Total**: {total_findings} findings

### Key Security Areas Assessed
- ✅ Infrastructure Security
- ✅ Application Security
- ✅ Data Protection
- ✅ Network Security
- ✅ HIPAA Compliance
- ✅ Container Security
- ✅ Code Security

## Critical Findings Requiring Immediate Action
"""
        
        if self.critical_findings:
            for i, finding in enumerate(self.critical_findings, 1):
                executive_summary += f"""
### Critical Finding #{i}: {finding['category']}
- **Issue**: {finding['finding']}
- **Impact**: {finding['impact']}
- **Recommendation**: {finding['recommendation']}
"""
        else:
            executive_summary += "\n✅ No critical findings identified.\n"
        
        executive_summary += f"""

## High Priority Findings
"""
        
        if self.high_findings:
            for i, finding in enumerate(self.high_findings[:5], 1):  # Show top 5
                executive_summary += f"""
### High Priority #{i}: {finding['category']}
- **Issue**: {finding['finding']}
- **Impact**: {finding['impact']}
- **Recommendation**: {finding['recommendation']}
"""
            
            if len(self.high_findings) > 5:
                executive_summary += f"\n*...and {len(self.high_findings) - 5} more high priority findings (see detailed report)*\n"
        else:
            executive_summary += "\n✅ No high priority findings identified.\n"
        
        executive_summary += f"""

## HIPAA Compliance Assessment

### Compliance Status
"""
        
        hipaa_findings = self.audit_results.get('hipaa_compliance', [])
        hipaa_critical = [f for f in hipaa_findings if f['severity'] in ['CRITICAL', 'HIGH']]
        
        if hipaa_critical:
            executive_summary += f"""
⚠️ **HIPAA Compliance Issues Identified**
- {len(hipaa_critical)} critical/high findings require remediation
- Deployment may violate HIPAA regulations
"""
        else:
            executive_summary += """
✅ **HIPAA Compliance Requirements Met**
- No critical compliance issues identified
- Ready for clinical deployment from compliance perspective
"""
        
        executive_summary += f"""

## Remediation Timeline

### Immediate (Week 1)
- Address all {len(self.critical_findings)} critical findings
- Begin remediation of top {min(5, len(self.high_findings))} high priority findings

### Short-term (Week 2-4)  
- Complete all {len(self.high_findings)} high priority findings
- Address {min(10, len(self.medium_findings))} medium priority findings

### Long-term (Month 2-3)
- Complete remaining medium and low priority findings
- Implement continuous security monitoring
- Conduct follow-up penetration testing

## Security Controls Recommendation

### Required for Deployment
1. **Access Control**: Multi-factor authentication mandatory
2. **Encryption**: AES-256 for data at rest and in transit
3. **Audit Logging**: Comprehensive PHI access logging
4. **Network Security**: TLS 1.3 for all communications
5. **Container Security**: Non-root containers with minimal privileges

### Recommended Enhancements
1. **SIEM Integration**: Real-time security monitoring
2. **Vulnerability Scanning**: Automated weekly scans
3. **Penetration Testing**: Quarterly external assessments
4. **Security Training**: Annual staff security awareness training

---

**Next Steps**: Review detailed findings and implement remediation plan before clinical deployment.
"""
        
        # Save executive summary
        exec_report_path = self.output_dir / 'security_audit_executive_summary.md'
        with open(exec_report_path, 'w') as f:
            f.write(executive_summary)
        
        # Generate detailed technical report
        detailed_report = self.generate_detailed_report()
        
        # Save detailed report
        detailed_report_path = self.output_dir / 'security_audit_detailed_report.json'
        with open(detailed_report_path, 'w') as f:
            json.dump(detailed_report, f, indent=2)
        
        # Generate remediation plan
        remediation_plan = self.generate_remediation_plan()
        
        return {
            'executive_summary': executive_summary,
            'detailed_findings': detailed_report,
            'remediation_plan': remediation_plan,
            'risk_level': risk_level,
            'deployment_recommendation': deployment_recommendation,
            'total_findings': total_findings,
            'critical_count': len(self.critical_findings),
            'high_count': len(self.high_findings)
        }
    
    def generate_detailed_report(self) -> Dict:
        """Generate detailed technical report"""
        return {
            'audit_metadata': {
                'timestamp': datetime.utcnow().isoformat(),
                'auditor': 'Horizon EchoLife Security Audit Framework v1.0',
                'scope': 'Complete application security assessment'
            },
            'findings_by_category': self.audit_results,
            'findings_by_severity': {
                'critical': self.critical_findings,
                'high': self.high_findings,
                'medium': self.medium_findings,
                'low': self.low_findings
            },
            'summary_statistics': {
                'total_findings': (len(self.critical_findings) + len(self.high_findings) + 
                                 len(self.medium_findings) + len(self.low_findings)),
                'critical_count': len(self.critical_findings),
                'high_count': len(self.high_findings),
                'medium_count': len(self.medium_findings),
                'low_count': len(self.low_findings)
            }
        }
    
    def generate_remediation_plan(self) -> str:
        """Generate remediation action plan"""
        
        remediation_plan = f"""
# Security Remediation Action Plan
**Date**: {datetime.utcnow().strftime('%Y-%m-%d')}

## Priority 1: Critical Issues (IMMEDIATE - 0-7 days)
"""
        
        if self.critical_findings:
            for i, finding in enumerate(self.critical_findings, 1):
                remediation_plan += f"""
### Action Item #{i}
- **Category**: {finding['category']}
- **Issue**: {finding['finding']}
- **Action Required**: {finding['recommendation']}
- **Assigned To**: Security Team
- **Due Date**: {(datetime.utcnow().replace(day=datetime.utcnow().day + 3)).strftime('%Y-%m-%d')}
- **Verification**: Security team validation required
"""
        else:
            remediation_plan += "\n✅ No critical issues to remediate.\n"
        
        remediation_plan += f"""

## Priority 2: High Risk Issues (URGENT - 7-14 days)
"""
        
        for i, finding in enumerate(self.high_findings[:10], 1):  # Top 10 high findings
            remediation_plan += f"""
### Action Item #{i}
- **Category**: {finding['category']}
- **Issue**: {finding['finding']}
- **Action Required**: {finding['recommendation']}
- **Assigned To**: Development Team
- **Due Date**: {(datetime.utcnow().replace(day=datetime.utcnow().day + 14)).strftime('%Y-%m-%d')}
- **Verification**: Code review and testing required
"""
        
        if len(self.high_findings) > 10:
            remediation_plan += f"\n*Additional {len(self.high_findings) - 10} high priority items documented in detailed report.*\n"
        
        remediation_plan += f"""

## Priority 3: Medium Risk Issues (30 days)
- **Total Items**: {len(self.medium_findings)}
- **Assignment**: Development team will prioritize based on impact
- **Timeline**: Complete within 30 days of deployment
- **Review**: Weekly progress reviews

## Priority 4: Low Risk Issues (60 days)
- **Total Items**: {len(self.low_findings)}
- **Assignment**: Development team ongoing maintenance
- **Timeline**: Address as part of regular maintenance cycle

## Quality Assurance Process
1. **Code Review**: All security fixes require peer review
2. **Testing**: Security fixes must include regression tests
3. **Validation**: Security team validates critical/high fixes
4. **Documentation**: Update security documentation for all changes

## Success Criteria
- [ ] Zero critical findings
- [ ] ≤ 2 high risk findings (with accepted risk)
- [ ] All HIPAA compliance issues resolved
- [ ] External security audit scheduled
- [ ] Continuous monitoring implemented

---

**Security Team Contact**: security@horizonecholife.com  
**Escalation Process**: Critical issues → Security Lead → CTO → Board
"""
        
        # Save remediation plan
        remediation_path = self.output_dir / 'security_remediation_plan.md'
        with open(remediation_path, 'w') as f:
            f.write(remediation_plan)
        
        return remediation_plan

if __name__ == "__main__":
    auditor = SecurityAuditFramework()
    results = auditor.run_comprehensive_audit()
    
    print("\n" + "="*80)
    print("🔐 SECURITY AUDIT COMPLETE")
    print("="*80)
    print(f"📊 Risk Level: {results['risk_level']}")
    print(f"📋 Deployment Recommendation: {results['deployment_recommendation']}")
    print(f"📈 Total Findings: {results['total_findings']}")
    print(f"🚨 Critical: {results['critical_count']} | High: {results['high_count']}")
    print(f"📁 Reports saved to: {auditor.output_dir}")
    print("="*80)
