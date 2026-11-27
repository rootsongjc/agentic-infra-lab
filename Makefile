# Agentic Infra Lab - command interface (early scaffold).
# `help` and `virtual-test` work. Every other target is a stub: it reports that it
# is not implemented and exits non-zero. Nothing here deploys anything yet.

PROFILE ?= minimal
PROFILES := external-api minimal full local
# Container runtime of sandbox pods. Empty means the profile's default (the first entry of
# `sandbox_runtimes` in its profile.yaml: gvisor). kata is an opt-in and needs KVM. See docs/sandbox-options.md.
SANDBOX_RUNTIME ?=
SANDBOX_RUNTIMES := gvisor kata runc
STUB_TARGETS := provision bootstrap deploy verify demo benchmark destroy

.DEFAULT_GOAL := help
.PHONY: help virtual-test $(STUB_TARGETS)

help:
	@echo "Agentic Infra Lab (early scaffold: only virtual-test is implemented)"
	@echo ""
	@echo "Usage: make <target> [PROFILE=<profile>] [SANDBOX_RUNTIME=<runtime>]"
	@echo ""
	@echo "Targets:"
	@echo "  help         Show this help (default)"
	@echo "  virtual-test Offline compatibility check of versions.yaml: fetch charts, render,"
	@echo "               validate schemas, CRD versions and image tags. No cluster, no"
	@echo "               credentials. Proves nothing about GPU, KVM or runtime behaviour."
	@echo "               Options: VIRTUAL_TEST_ARGS='--profile minimal --skip-images'"
	@echo "  provision    Create the Vultr servers (local: the VM)      [not implemented]"
	@echo "  bootstrap    Install Kubernetes, the sandbox runtime and HAMi [not implemented]"
	@echo "  deploy       Deploy the components of the profile         [not implemented]"
	@echo "  verify       Check that every layer is healthy            [not implemented]"
	@echo "  demo         Run the live photo-editing demo              [not implemented]"
	@echo "  benchmark    Run the experiments and collect metrics      [not implemented]"
	@echo "  destroy      Tear everything down                         [not implemented]"
	@echo ""
	@echo "Profiles: $(PROFILES)"
	@echo "Sandbox runtimes: $(SANDBOX_RUNTIMES) (default: gvisor)"
	@echo "Current PROFILE: $(PROFILE)"

# Runs for every profile and every sandbox runtime unless VIRTUAL_TEST_ARGS narrows the
# profiles. PROFILE and SANDBOX_RUNTIME are not used.
virtual-test:
	@./hack/virtual-test.sh $(VIRTUAL_TEST_ARGS)

$(STUB_TARGETS):
	@case " $(PROFILES) " in \
	  *" $(PROFILE) "*) ;; \
	  *) echo "error: unknown PROFILE '$(PROFILE)' (expected one of: $(PROFILES))" >&2; exit 2 ;; \
	esac
	@case " $(SANDBOX_RUNTIMES) " in \
	  *" $(SANDBOX_RUNTIME) "*) ;; \
	  *) [ -z "$(SANDBOX_RUNTIME)" ] || { echo "error: unknown SANDBOX_RUNTIME '$(SANDBOX_RUNTIME)' (expected one of: $(SANDBOX_RUNTIMES))" >&2; exit 2; } ;; \
	esac
	@echo "error: 'make $@' (PROFILE=$(PROFILE)) is not implemented yet; nothing was done." >&2
	@exit 1
