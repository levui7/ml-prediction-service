terraform {
  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "~> 0.60"
    }
  }
}

provider "proxmox" {
  endpoint  = var.pm_api_url
  api_token = "${var.pm_api_token_id}=${var.pm_api_token_secret}"
  insecure  = true
}

variable "pm_api_url" {
  type = string
}

variable "pm_api_token_id" {
  type = string
}

variable "pm_api_token_secret" {
  type      = string
  sensitive = true
}

variable "ssh_public_key" {
  type = string
}

resource "proxmox_virtual_environment_vm" "db_server" {
  name      = "tf-vm1-db"
  node_name = "pve"
  tags      = ["db", "ml-project", "terraform"]

  clone {
    vm_id = 9000
    full  = false
  }

  cpu {
    cores = 2
  }

  memory {
    dedicated = 2048
  }

  network_device {
    bridge = "vmbr0"
  }

  initialization {
    ip_config {
      ipv4 {
        address = "172.23.44.111/20"
        gateway = "172.23.44.1"
      }
    }

    user_account {
      username = "medvedeva"
      keys     = [var.ssh_public_key]
    }
  }
}

resource "proxmox_virtual_environment_vm" "app_server" {
  name      = "tf-vm2-app"
  node_name = "pve"
  tags      = ["app", "ml-project", "terraform"]

  clone {
    vm_id = 9001
    full  = false
  }

  cpu {
    cores = 2
  }

  memory {
    dedicated = 4096
  }

  network_device {
    bridge = "vmbr0"
  }

  initialization {
    ip_config {
      ipv4 {
        address = "172.23.44.112/20"
        gateway = "172.23.44.1"
      }
    }

    user_account {
      username = "medvedeva"
      keys     = [var.ssh_public_key]
    }
  }
}

output "db_ip" {
  value = "172.23.44.111"
}

output "app_ip" {
  value = "172.23.44.112"
}
