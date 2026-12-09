resource "grafana_folder" "shopflow" {
  uid   = "shopflow-iac"
  title = "ShopFlow (géré par Terraform)"
}

locals {
  datasource = { type = "prometheus", uid = var.prometheus_uid }

  # Une tuile par entrée de var.kpis : ajouter un indicateur = une ligne de variable
  kpi_panels = [
    for i, name in sort(keys(var.kpis)) : {
      id         = 10 + i
      type       = "stat"
      title      = name
      datasource = local.datasource
      gridPos    = { x = 6 * i, y = 6, w = 6, h = 5 }
      targets    = [{ refId = "A", datasource = local.datasource, expr = var.kpis[name] }]
    }
  ]

  freshness_panel = {
    id         = 1
    type       = "stat"
    title      = "Âge des données gold (h) · SLO ${var.freshness_slo_hours} h"
    datasource = local.datasource
    gridPos    = { x = 0, y = 0, w = 8, h = 6 }
    targets = [{
      refId      = "A"
      datasource = local.datasource
      expr       = "(time() - max(shopflow_spark_last_success_timestamp_seconds)) / 3600"
    }]
    fieldConfig = {
      defaults = {
        unit     = "h"
        decimals = 1
        thresholds = {
          mode = "absolute"
          steps = [
            { color = "green", value = null },
            { color = "red", value = var.freshness_slo_hours },
          ]
        }
      }
      overrides = []
    }
  }

  duration_panel = {
    id         = 2
    type       = "timeseries"
    title      = "Durée du job Spark par profil"
    datasource = local.datasource
    gridPos    = { x = 8, y = 0, w = 16, h = 6 }
    targets = [{
      refId        = "A"
      datasource   = local.datasource
      expr         = "max by (profile) (shopflow_spark_duration_seconds)"
      legendFormat = "{{profile}}"
    }]
    fieldConfig = { defaults = { unit = "s" }, overrides = [] }
  }
}

resource "grafana_dashboard" "slo" {
  folder = grafana_folder.shopflow.uid
  config_json = jsonencode({
    uid           = "shopflow-slo-iac"
    title         = "ShopFlow · SLO (Terraform)"
    tags          = ["shopflow", "terraform"]
    schemaVersion = 39
    refresh       = "30s"
    time          = { from = "now-24h", to = "now" }
    panels        = concat([local.freshness_panel, local.duration_panel], local.kpi_panels)
  })
}
