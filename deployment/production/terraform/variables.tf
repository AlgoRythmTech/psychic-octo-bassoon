# Horizon EchoLife Production Infrastructure Variables

# General Configuration
variable "aws_region" {
  description = "AWS region for resources"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment name"
  type        = string
  default     = "production"
}

variable "project_name" {
  description = "Project name"
  type        = string
  default     = "horizon-echolife"
}

# Network Configuration
variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "availability_zones_count" {
  description = "Number of availability zones to use"
  type        = number
  default     = 3
  validation {
    condition     = var.availability_zones_count >= 2 && var.availability_zones_count <= 3
    error_message = "Availability zones count must be between 2 and 3."
  }
}

# EKS Configuration
variable "eks_version" {
  description = "Kubernetes version for EKS cluster"
  type        = string
  default     = "1.28"
}

variable "eks_public_access_cidrs" {
  description = "List of CIDR blocks that can access the EKS cluster endpoint"
  type        = list(string)
  default     = ["0.0.0.0/0"]  # Restrict this in production
}

variable "eks_node_instance_types" {
  description = "Instance types for EKS node groups"
  type        = list(string)
  default     = ["t3.large", "t3.xlarge"]
}

variable "eks_node_desired_size" {
  description = "Desired number of nodes in EKS node group"
  type        = number
  default     = 3
}

variable "eks_node_max_size" {
  description = "Maximum number of nodes in EKS node group"
  type        = number
  default     = 10
}

variable "eks_node_min_size" {
  description = "Minimum number of nodes in EKS node group"
  type        = number
  default     = 3
}

# RDS Configuration
variable "rds_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.large"
}

variable "rds_allocated_storage" {
  description = "RDS allocated storage in GB"
  type        = number
  default     = 100
}

variable "rds_max_allocated_storage" {
  description = "RDS maximum allocated storage in GB"
  type        = number
  default     = 1000
}

variable "database_name" {
  description = "Name of the database"
  type        = string
  default     = "horizonecholife"
}

variable "database_username" {
  description = "Username for the database"
  type        = string
  default     = "echolife_admin"
  sensitive   = true
}

variable "database_password" {
  description = "Password for the database"
  type        = string
  sensitive   = true
  validation {
    condition     = length(var.database_password) >= 12
    error_message = "Database password must be at least 12 characters long."
  }
}

# Redis Configuration
variable "redis_node_type" {
  description = "Redis node type"
  type        = string
  default     = "cache.r6g.large"
}

variable "redis_num_cache_nodes" {
  description = "Number of cache nodes for Redis"
  type        = number
  default     = 2
}

variable "redis_auth_token" {
  description = "Auth token for Redis cluster"
  type        = string
  sensitive   = true
  validation {
    condition     = length(var.redis_auth_token) >= 16
    error_message = "Redis auth token must be at least 16 characters long."
  }
}

# S3 Configuration
variable "s3_bucket_prefix" {
  description = "Prefix for S3 bucket names"
  type        = string
  default     = "horizon-echolife-prod"
}

# Monitoring & Alerting
variable "enable_detailed_monitoring" {
  description = "Enable detailed CloudWatch monitoring"
  type        = bool
  default     = true
}

variable "alert_email" {
  description = "Email address for alerts"
  type        = string
  default     = "alerts@horizonecholife.com"
}

# Security Configuration
variable "kms_key_deletion_window" {
  description = "KMS key deletion window in days"
  type        = number
  default     = 7
  validation {
    condition     = var.kms_key_deletion_window >= 7 && var.kms_key_deletion_window <= 30
    error_message = "KMS key deletion window must be between 7 and 30 days."
  }
}

# Backup Configuration
variable "rds_backup_retention_period" {
  description = "RDS backup retention period in days"
  type        = number
  default     = 30
  validation {
    condition     = var.rds_backup_retention_period >= 7 && var.rds_backup_retention_period <= 35
    error_message = "RDS backup retention period must be between 7 and 35 days."
  }
}

variable "redis_snapshot_retention_limit" {
  description = "Redis snapshot retention limit in days"
  type        = number
  default     = 7
  validation {
    condition     = var.redis_snapshot_retention_limit >= 1 && var.redis_snapshot_retention_limit <= 45
    error_message = "Redis snapshot retention limit must be between 1 and 45 days."
  }
}

# Cost Optimization
variable "enable_spot_instances" {
  description = "Enable spot instances for non-critical workloads"
  type        = bool
  default     = false
}

variable "enable_schedule_based_scaling" {
  description = "Enable schedule-based auto scaling"
  type        = bool
  default     = true
}

# HIPAA Compliance Settings
variable "hipaa_compliance_mode" {
  description = "Enable HIPAA compliance features"
  type        = bool
  default     = true
}

variable "encryption_at_rest_enabled" {
  description = "Enable encryption at rest for all storage"
  type        = bool
  default     = true
}

variable "encryption_in_transit_enabled" {
  description = "Enable encryption in transit for all communications"
  type        = bool
  default     = true
}

variable "audit_logging_enabled" {
  description = "Enable comprehensive audit logging"
  type        = bool
  default     = true
}

variable "log_retention_days" {
  description = "Number of days to retain logs"
  type        = number
  default     = 90
  validation {
    condition     = var.log_retention_days >= 30
    error_message = "Log retention must be at least 30 days for HIPAA compliance."
  }
}

# Disaster Recovery
variable "multi_az_deployment" {
  description = "Enable multi-AZ deployment for high availability"
  type        = bool
  default     = true
}

variable "cross_region_backup" {
  description = "Enable cross-region backup for disaster recovery"
  type        = bool
  default     = true
}

variable "backup_schedule" {
  description = "Backup schedule (cron format)"
  type        = string
  default     = "0 2 * * *"  # Daily at 2 AM
}

# Performance Configuration
variable "enable_enhanced_monitoring" {
  description = "Enable enhanced monitoring for RDS"
  type        = bool
  default     = true
}

variable "monitoring_interval" {
  description = "Monitoring interval in seconds"
  type        = number
  default     = 60
  validation {
    condition = contains([0, 1, 5, 10, 15, 30, 60], var.monitoring_interval)
    error_message = "Monitoring interval must be one of: 0, 1, 5, 10, 15, 30, 60."
  }
}

# Application Configuration
variable "application_port" {
  description = "Port for the main application"
  type        = number
  default     = 8000
}

variable "ml_service_port" {
  description = "Port for the ML service"
  type        = number
  default     = 8001
}

variable "frontend_port" {
  description = "Port for the frontend service"
  type        = number
  default     = 3000
}

# Domain Configuration
variable "domain_name" {
  description = "Domain name for the application"
  type        = string
  default     = "horizonecholife.com"
}

variable "app_subdomain" {
  description = "Subdomain for the application"
  type        = string
  default     = "app"
}

variable "api_subdomain" {
  description = "Subdomain for the API"
  type        = string
  default     = "api"
}

# SSL/TLS Configuration
variable "certificate_arn" {
  description = "ARN of the SSL certificate (if existing)"
  type        = string
  default     = ""
}

variable "min_tls_version" {
  description = "Minimum TLS version"
  type        = string
  default     = "1.3"
  validation {
    condition = contains(["1.2", "1.3"], var.min_tls_version)
    error_message = "Minimum TLS version must be 1.2 or 1.3."
  }
}

# Scaling Configuration
variable "auto_scaling_enabled" {
  description = "Enable auto scaling for application services"
  type        = bool
  default     = true
}

variable "target_cpu_utilization" {
  description = "Target CPU utilization for auto scaling"
  type        = number
  default     = 70
  validation {
    condition     = var.target_cpu_utilization > 0 && var.target_cpu_utilization <= 100
    error_message = "Target CPU utilization must be between 1 and 100."
  }
}

variable "target_memory_utilization" {
  description = "Target memory utilization for auto scaling"
  type        = number
  default     = 80
  validation {
    condition     = var.target_memory_utilization > 0 && var.target_memory_utilization <= 100
    error_message = "Target memory utilization must be between 1 and 100."
  }
}

# Container Configuration
variable "container_insights_enabled" {
  description = "Enable Container Insights for EKS"
  type        = bool
  default     = true
}

variable "image_pull_policy" {
  description = "Image pull policy for containers"
  type        = string
  default     = "Always"
  validation {
    condition = contains(["Always", "IfNotPresent", "Never"], var.image_pull_policy)
    error_message = "Image pull policy must be Always, IfNotPresent, or Never."
  }
}

# Maintenance Configuration
variable "maintenance_window" {
  description = "Maintenance window for updates (day:hour:minute)"
  type        = string
  default     = "sun:04:00-sun:05:00"
}

variable "backup_window" {
  description = "Backup window (hour:minute-hour:minute)"
  type        = string
  default     = "03:00-04:00"
}

variable "patch_compliance_level" {
  description = "Patch compliance level"
  type        = string
  default     = "HIGH"
  validation {
    condition = contains(["LOW", "MEDIUM", "HIGH", "CRITICAL"], var.patch_compliance_level)
    error_message = "Patch compliance level must be LOW, MEDIUM, HIGH, or CRITICAL."
  }
}
