variable "grafana_url" {
  description = "URL de Grafana vue depuis le conteneur Terraform"
  type        = string
  default     = "http://grafana:3000"
}

variable "grafana_auth" {
  description = "Identifiants admin (démo). En réel : jeton de compte de service, jamais dans le code"
  type        = string
  default     = "admin:admin"
  sensitive   = true
}

variable "prometheus_uid" {
  description = "uid de la source de données provisionnée (config/grafana/provisioning)"
  type        = string
  default     = "prometheus"
}

variable "freshness_slo_hours" {
  description = "SLO de fraîcheur de la gold (heures). Le modifier pour montrer un plan « update in-place »"
  type        = number
  default     = 26

  validation {
    condition     = var.freshness_slo_hours > 0 && var.freshness_slo_hours <= 48
    error_message = "Le SLO de fraîcheur doit être compris entre 1 et 48 h."
  }
}

variable "kpis" {
  description = "Une tuile par indicateur métier poussé par le job Spark (Pushgateway)"
  type        = map(string)
  default = {
    "Lignes valides"   = "max(shopflow_spark_rows_valid)"
    "Lignes rejetées"  = "max(shopflow_spark_rows_rejected)"
    "Durée du job (s)" = "max(shopflow_spark_duration_seconds)"
  }
}
