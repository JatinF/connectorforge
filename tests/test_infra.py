"""Cluster and cloud files are sketches. Nothing here was applied."""

from pathlib import Path


def test_kubernetes_and_terraform_are_unapplied():
    kubernetes = Path("infra/kubernetes/marketplace.yaml").read_text(encoding="utf-8")
    terraform = Path("infra/terraform/main.tf").read_text(encoding="utf-8")
    assert "applied: false" in kubernetes
    assert "applied: false" in terraform
    assert "applied: true" not in kubernetes
    assert "applied: true" not in terraform
    assert "not-run" in kubernetes
    assert "not-run" in terraform
