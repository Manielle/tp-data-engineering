output "dashboard_url" {
  description = "Lien direct depuis le navigateur de l'hôte"
  value       = "http://localhost:3000/d/${jsondecode(grafana_dashboard.slo.config_json).uid}"
}
