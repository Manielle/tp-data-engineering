# Démo IaC (jour 3) : le tableau de bord « SLO ShopFlow » décrit en Terraform.
# Terraform pilote ici l'API de Grafana ; le même flux (init, plan, apply, état, dérive)
# s'applique à un bucket S3, un cluster Spark managé ou une base dans le cloud.
terraform {
  required_version = ">= 1.6"
  required_providers {
    grafana = {
      source  = "grafana/grafana"
      version = "~> 4.40"
    }
  }

  # État local (fichier terraform.tfstate) : suffisant pour une démo à une personne.
  # En équipe, l'état va dans un backend partagé et verrouillé, par exemple un bucket S3
  # (SeaweedFS du module FE, AWS, Scaleway...) :
  # backend "s3" {
  #   bucket                      = "tfstate"
  #   key                         = "shopflow/grafana.tfstate"
  #   region                      = "us-east-1"
  #   endpoints                   = { s3 = "http://seaweedfs:8333" }
  #   use_path_style              = true
  #   skip_credentials_validation = true
  #   skip_requesting_account_id  = true
  #   skip_region_validation      = true
  #   use_lockfile                = true
  # }
}

provider "grafana" {
  url  = var.grafana_url
  auth = var.grafana_auth
}
