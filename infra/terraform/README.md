# infra/terraform

Terraform configuration that creates and destroys the two Vultr servers (one with a
GPU) and their networking. Used by `make provision` and `make destroy`.

Vultr VKE is not used because it cannot take bare-metal workers.

Status: planned. There is no Terraform code yet. State files and `*.tfvars` are
git-ignored; credentials must never be committed.
