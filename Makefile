# Agentic Infra Lab - command interface.
# `help` and `virtual-test` work for everything. With PROFILE=local, `provision`,
# `bootstrap`, `deploy`, `verify` and `destroy` are implemented (hack/local/): one K3s node
# in an OrbStack machine on a Mac. For the other profiles those targets are stubs that
# report "not implemented" and exit non-zero, except `deploy-kagent`, the last step of
# `deploy` for the full profile.

PROFILE ?= minimal
PROFILES := external-api minimal full local
# Container runtime of sandbox pods. Empty means the profile's default (the first entry of
# `sandbox_runtimes` in its profile.yaml: gvisor). kata is an opt-in and needs KVM. See docs/sandbox-options.md.
SANDBOX_RUNTIME ?=
SANDBOX_RUNTIMES := gvisor kata runc
# Distributed tracing (Jaeger). Empty means the profile's default: on in the Cloud profiles,
# off in the local profile (owner decision 2026-11-27: memory is tight on the Mac Mini;
# TRACING=on switches it on there). TRACING=off is accepted for PROFILE=local only.
# See docs/deployment-options.md.
TRACING ?=
TRACING_MODES := on off
STUB_TARGETS := provision bootstrap deploy verify demo benchmark destroy
# With PROFILE=local a target runs hack/local/<target>.sh when that script exists.

.DEFAULT_GOAL := help
.PHONY: help virtual-test deploy-kagent $(STUB_TARGETS)

help:
	@echo "Agentic Infra Lab (implemented: virtual-test; PROFILE=local provision to destroy; deploy-kagent)"
	@echo ""
	@echo "Usage: make <target> [PROFILE=<profile>] [SANDBOX_RUNTIME=<runtime>] [TRACING=on|off]"
	@echo ""
	@echo "Targets:"
	@echo "  help         Show this help (default)"
	@echo "  virtual-test Offline compatibility check of versions.yaml: fetch charts, render,"
	@echo "               validate schemas, CRD versions and image tags. No cluster, no"
	@echo "               credentials. Proves nothing about GPU, KVM or runtime behaviour."
	@echo "               Options: VIRTUAL_TEST_ARGS='--profile minimal --skip-images'"
	@echo "  provision    Create the Vultr servers (local: the OrbStack machine) [local only]"
	@echo "  bootstrap    Install Kubernetes, the sandbox runtime and HAMi (local: K3s, gVisor, the model server) [local only]"
	@echo "  deploy       Deploy the components of the profile         [local only]"
	@echo "  deploy-kagent  The last step of deploy for PROFILE=full: install Agent Substrate and"
	@echo "               kagent with the kagent CLI, against the current kubeconfig context."
	@echo "               CHANGES THE CLUSTER. Run once in a local probe; unvalidated on the"
	@echo "               cloud target. See hack/deploy-kagent.sh."
	@echo "  verify       Check that every layer is healthy            [local only]"
	@echo "  demo         Check the stack and open the demo's entry on this machine [local only]"
	@echo "  benchmark    Run the experiments and collect metrics      [not implemented]"
	@echo "  destroy      Tear everything down                         [local only]"
	@echo ""
	@echo "Profiles: $(PROFILES)"
	@echo "Sandbox runtimes: $(SANDBOX_RUNTIMES) (default: gvisor)"
	@echo "Tracing: $(TRACING_MODES) (default: on, except PROFILE=local: off; off is accepted for local only)"
	@echo "Current PROFILE: $(PROFILE)"

# Runs for every profile and every sandbox runtime, and for the local profile with tracing
# off, unless VIRTUAL_TEST_ARGS narrows the profiles. PROFILE, SANDBOX_RUNTIME and TRACING
# are not used.
virtual-test:
	@./hack/virtual-test.sh $(VIRTUAL_TEST_ARGS)

# The only implemented part of `deploy`: its last step for the full profile. It installs
# into whatever cluster the current kubeconfig context points at.
deploy-kagent:
	@if [ "$(PROFILE)" != "full" ]; then \
	  echo "error: deploy-kagent belongs to PROFILE=full (kagent and Agent Substrate are in no other profile)" >&2; exit 2; fi
	@./hack/deploy-kagent.sh

$(STUB_TARGETS):
	@case " $(PROFILES) " in \
	  *" $(PROFILE) "*) ;; \
	  *) echo "error: unknown PROFILE '$(PROFILE)' (expected one of: $(PROFILES))" >&2; exit 2 ;; \
	esac
	@case " $(SANDBOX_RUNTIMES) " in \
	  *" $(SANDBOX_RUNTIME) "*) ;; \
	  *) [ -z "$(SANDBOX_RUNTIME)" ] || { echo "error: unknown SANDBOX_RUNTIME '$(SANDBOX_RUNTIME)' (expected one of: $(SANDBOX_RUNTIMES))" >&2; exit 2; } ;; \
	esac
	@case " $(TRACING_MODES) " in \
	  *" $(TRACING) "*) ;; \
	  *) [ -z "$(TRACING)" ] || { echo "error: unknown TRACING '$(TRACING)' (expected one of: $(TRACING_MODES))" >&2; exit 2; } ;; \
	esac
	@if [ "$(TRACING)" = "off" ] && [ "$(PROFILE)" != "local" ]; then \
	  echo "error: TRACING=off is only available with PROFILE=local" >&2; exit 2; fi
	@if [ "$(PROFILE)" = "local" ] && [ -x "hack/local/$@.sh" ]; then \
	  SANDBOX_RUNTIME="$(SANDBOX_RUNTIME)" TRACING="$(TRACING)" ./hack/local/$@.sh; \
	else \
	  echo "error: 'make $@' (PROFILE=$(PROFILE)) is not implemented yet; nothing was done." >&2; exit 1; \
	fi
